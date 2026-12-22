"""The filing calendar: every dated filing of the four lists, once, with nothing worked out a second time."""
import json
import re

import pandas as pd

from analytics.filing_calendar import COLUMNS, IN_DISPUTE, LISTS, NO_DUTY, OWED, TO_RECOVER, importer_file
from common.paths import OUTPUTS


def _cal() -> pd.DataFrame:
    return pd.read_csv(OUTPUTS / "filing_calendar.csv", keep_default_na=False, na_values=[""])


def _sources():
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    s = pd.read_csv(OUTPUTS / "s122_calendar.csv")
    d = pd.read_csv(OUTPUTS / "drawback_matches.csv")
    return t, c, s, d


def test_shape_and_order():
    cal = _cal()
    assert list(cal.columns) == COLUMNS and len(cal) > 0
    assert cal.file_by.is_monotonic_increasing and (cal.days_left >= 0).all()      # date order, nothing past
    assert set(cal["list"]) == set(LISTS) and set(cal.direction) <= {TO_RECOVER, OWED, IN_DISPUTE, NO_DUTY}
    assert cal.importer_name.notna().all() and cal.broker_name.notna().all() and (cal.amount >= 0).all()
    assert ((cal.direction == NO_DUTY) == (cal.amount == 0)).all()


def test_reconciles_to_the_four_lists():
    """Rows and dollars per list equal the list they came from: the calendar adds nothing and drops nothing dated."""
    cal = _cal()
    t, c, s, d = _sources()
    by = {name: g for name, g in cal.groupby("list")}

    c = c[(c.tool != "CLOSED") & c.days_remaining.notna() & (c.days_remaining >= 0)]
    corr = by["Corrections"]
    assert len(corr) == len(c)
    assert abs(corr[corr.direction == TO_RECOVER].amount.sum() - c.duty_impact.clip(lower=0).sum()) < 0.05
    assert abs(corr[corr.direction == OWED].amount.sum() + c.duty_impact.clip(upper=0).sum()) < 0.05

    t_open = t[t.days_remaining.notna() & (t.days_remaining >= 0)]
    ieepa = by["IEEPA refunds"]
    assert len(ieepa) == len(t_open) and set(ieepa.entry_number) == set(t_open.entry_number)
    assert abs(ieepa.amount.sum() - t_open.ieepa_duty.sum()) < 0.05 and set(ieepa.direction) == {TO_RECOVER}

    s = s[s.in_dispute]
    sec = by["Section 122"]
    assert len(sec) == len(s) and abs(sec.amount.sum() - s.s122_duty.sum()) < 0.05
    assert set(sec.direction) == {IN_DISPUTE}                                        # never called a refund

    d = d[d.claim_status == "CLAIMABLE"]
    dbk = by["Drawback"]
    assert len(dbk) == d.entry_number.nunique()
    assert abs(dbk.amount.sum() - d.estimated_drawback.sum()) < 0.005 * len(dbk)     # each row is rounded to the cent


def test_sequence_points_at_a_filing_that_exists():
    """before/after notes use the flags the router and the ledger already hold, and each one resolves."""
    cal = _cal()
    t, c, _, d = _sources()
    m = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]
    seq = cal[cal.sequence.notna()]
    before = seq[seq.sequence.str.startswith("before")]
    assert set(before["list"]) == {"Corrections"} and len(before) == m["corrections"]["psc_before_cape_lines"]
    assert set(before.entry_number) <= set(t.entry_number)
    ieepa_day = cal[cal["list"] == "IEEPA refunds"].set_index("entry_number").file_by
    corr_days = cal[cal["list"] == "Corrections"].groupby("entry_number").file_by.apply(set)
    after = seq[seq.sequence.str.startswith("after")]
    assert set(after["list"]) <= {"Drawback", "IEEPA refunds"} and len(after) > 0
    flagged = d[(d.claim_status == "CLAIMABLE") & (d.cape_first | d.open_correction)]
    assert set(after[after["list"] == "Drawback"].entry_number) == set(flagged.entry_number)
    for r in after.itertuples():
        for part in r.sequence.split("; "):
            day = re.search(r"\(by (\d{4}-\d\d-\d\d)\)", part)
            if "IEEPA refund claim" in part:
                assert r.entry_number in set(t.entry_number)
                assert (ieepa_day.get(r.entry_number) == day.group(1)) if day else (r.entry_number not in ieepa_day)
            else:
                assert "correction" in part
                if day:
                    assert day.group(1) in corr_days.get(r.entry_number, set()), (r.entry_number, part)


def test_one_file_per_importer_and_together_they_are_the_whole():
    cal = _cal()
    parts = [pd.read_csv(OUTPUTS / importer_file(i), keep_default_na=False, na_values=[""]) for i in sorted(cal.importer_id.unique())]
    assert all(p.importer_id.nunique() == 1 for p in parts) and sum(len(p) for p in parts) == len(cal)
    # the question the calendar exists for: one broker, one importer, by a date, is one filter
    one = cal[(cal.importer_id == cal.importer_id.iloc[0]) & (cal.broker_name == cal.broker_name.iloc[0]) & (cal.days_left <= 30)]
    assert len(one) > 0 and one.file_by.is_monotonic_increasing


def test_downloads_are_whole_lists():
    """A file offered on a page is the list, not its first rows."""
    t, c, _, _ = _sources()
    assert len(pd.read_csv(OUTPUTS / "refund_action_list.csv")) == len(t)
    a = pd.read_csv(OUTPUTS / "correction_action_list.csv")
    open_ = c[c.tool != "CLOSED"]
    assert len(a) == len(open_)
    key = ["entry_number", "line_number", "check_id"]
    stack = open_[open_.check_id.str.contains("V1[1-4]_")]
    assert len(stack.merge(a[key], on=key)) == len(stack) > 0      # every stacking-check line is on the list
    due90 = t[t.days_remaining.between(0, 90)]
    assert set(due90.entry_number) <= set(pd.read_csv(OUTPUTS / "refund_action_list.csv").entry_number)


def test_metrics_keep_directions_apart():
    cal = _cal()
    k = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]["calendar"]
    w = cal[cal.days_left.between(0, 30)]
    assert k["due_30d"]["filings"] == len(w) and k["rows"] == len(cal)
    assert k["due_30d"]["by_list"] == {lst: int((w["list"] == lst).sum()) for lst in LISTS}
    for direction in (TO_RECOVER, OWED, IN_DISPUTE):
        assert abs(k["due_30d"]["amount"][direction] - w[w.direction == direction].amount.sum()) < 0.05
    g = pd.DataFrame(k["by_importer_broker_30d"])
    assert g.filings.sum() == len(w) and abs(g[TO_RECOVER].sum() - k["due_30d"]["amount"][TO_RECOVER]) < 0.05
