"""Section 122 refund-preservation calendar: dates worked by hand, the next-step table, reconciliation."""
import json
from datetime import date

import pandas as pd
import pytest
import yaml

from analytics import s122_calendar as sc
from common.paths import CONFIG, OUTPUTS

RULES = sc.load_rules()
AS_OF = date(2026, 12, 20)


def test_windows_come_from_the_files_that_source_them():
    assert RULES["windows"] == {"protest_days_after_liquidation": 180, "court_action_years": 2}
    assert RULES["surcharge_window"] == (date(2026, 2, 24), date(2026, 7, 23))


# ---------- states

@pytest.mark.parametrize("entry_date,status,liq,sched,as_of,want", [
    # liquidated 2026-06-23: day 180 is 2026-12-20, day 181 is 2026-12-21
    (date(2026, 3, 2), "LIQUIDATED", date(2026, 6, 23), date(2026, 6, 23), date(2026, 12, 20), sc.LIQUIDATED_PROTESTABLE),
    (date(2026, 3, 2), "LIQUIDATED", date(2026, 6, 23), date(2026, 6, 23), date(2026, 12, 21), sc.LIQUIDATED_FINAL),
    # scheduled 2027-01-15: the request can go in up to 2027-01-14; on the scheduled day it is too late
    (date(2026, 3, 2), "UNLIQUIDATED", None, date(2027, 1, 15), date(2027, 1, 14), sc.NOT_LIQUIDATED),
    (date(2026, 3, 2), "UNLIQUIDATED", None, date(2027, 1, 15), date(2027, 1, 15), sc.LIQUIDATION_DUE),
    (date(2026, 3, 2), "EXTENDED", None, date(2027, 12, 31), AS_OF, sc.EXTENDED),
    # the window is 2026-02-24 to 2026-07-23 inclusive
    (date(2026, 2, 23), "UNLIQUIDATED", None, date(2027, 1, 4), AS_OF, sc.OUTSIDE_WINDOW),
    (date(2026, 2, 24), "UNLIQUIDATED", None, date(2027, 1, 4), AS_OF, sc.NOT_LIQUIDATED),
    (date(2026, 7, 23), "UNLIQUIDATED", None, date(2027, 6, 2), AS_OF, sc.NOT_LIQUIDATED),
    (date(2026, 7, 24), "UNLIQUIDATED", None, date(2027, 6, 2), AS_OF, sc.OUTSIDE_WINDOW),
])
def test_entry_state(entry_date, status, liq, sched, as_of, want):
    assert sc.entry_state(entry_date, status, liq, sched, as_of, RULES) == want


def test_next_step_table_covers_every_state():
    assert RULES["next_step"] == {
        sc.NOT_LIQUIDATED: sc.EXTENSION, sc.EXTENDED: sc.EXTENSION, sc.LIQUIDATION_DUE: sc.PROTEST,
        sc.LIQUIDATED_PROTESTABLE: sc.PROTEST, sc.LIQUIDATED_FINAL: sc.COURT_ACTION,
        sc.OUTSIDE_WINDOW: sc.CORRECT_FILING}
    assert set(RULES["state_labels"]) == set(RULES["next_step"])
    assert set(RULES["next_step"].values()) <= set(RULES["options"])


# ---------- dates

def test_dates_for_an_unliquidated_entry():
    """Entered 2026-03-02, scheduled to liquidate 2027-01-15: ask for an extension by 2027-01-14; a protest would
    be due 180 days after liquidation, 2027-07-14 (projected); a court action by 2028-03-02."""
    d = sc.dates_for(date(2026, 3, 2), None, date(2027, 1, 15), RULES)
    assert d == {"extension_request_by": date(2027, 1, 14), "protest_deadline_date": date(2027, 7, 14),
                 "protest_deadline_is_projected": True, "court_action_deadline_date": date(2028, 3, 2)}


def test_dates_for_a_liquidated_entry():
    """Liquidated 2026-11-20: protest by 2027-05-19, a real date; no extension is possible."""
    d = sc.dates_for(date(2026, 3, 2), date(2026, 11, 20), date(2026, 11, 20), RULES)
    assert d["protest_deadline_date"] == date(2027, 5, 19) and d["protest_deadline_is_projected"] is False
    assert d["extension_request_by"] is None


def test_court_deadline_from_a_leap_day():
    assert sc.dates_for(date(2024, 2, 29), None, date(2025, 1, 8), RULES)["court_action_deadline_date"] == date(2026, 2, 28)


# ---------- build, on a hand-made set

def _entries(rows):
    base = {"importer_id": "IMP-A", "broker_id": "BRK-A1", "s122_duty": 1000.0, "liquidation_status": "UNLIQUIDATED",
            "liquidation_date": None, "scheduled_liquidation_date": date(2027, 1, 15), "entry_date": date(2026, 3, 2)}
    return pd.DataFrame([{**base, **r} for r in rows])


BROKERS = pd.DataFrame({"broker_id": ["BRK-A1"], "broker_name": ["Test Broker"]})
NO_FIX = pd.DataFrame(columns=["entry_number", "line_number", "check_id", "tool_label", "deadline_date"])
NO_LEDGER = pd.DataFrame(columns=["entry_number", "claim_status", "drawback_s122_duty"])


def test_build_picks_the_next_step_and_date():
    e = _entries([
        {"entry_number": "E1"},                                                           # ask for an extension
        {"entry_number": "E2", "liquidation_status": "LIQUIDATED", "liquidation_date": date(2026, 11, 20),
         "scheduled_liquidation_date": date(2026, 11, 20)},                               # protest
        {"entry_number": "E3", "liquidation_status": "LIQUIDATED", "liquidation_date": date(2026, 6, 1),
         "scheduled_liquidation_date": date(2026, 6, 1)},                                 # past 180 days: court
        {"entry_number": "E4", "s122_duty": 0.0},                                         # no surcharge: not listed
        {"entry_number": "E5", "entry_date": date(2026, 2, 10)},                          # outside the window
    ])
    fix = pd.DataFrame({"entry_number": ["E5", "E5"], "line_number": [1, 2], "check_id": [sc.OUT_OF_WINDOW_CHECK] * 2,
                        "tool_label": ["Protest", "Post summary correction"], "deadline_date": ["2027-02-01", "2026-12-23"]})
    ledger = pd.DataFrame({"entry_number": ["E1", "E1", "E2"], "claim_status": ["CLAIMABLE", "NEEDS_RECORDS", "CLAIMABLE"],
                           "drawback_s122_duty": [99.0, 50.0, 10.0]})
    cal = sc.build(e, fix, ledger, {"E1", "E2"}, BROKERS, AS_OF, RULES).set_index("entry_number")
    assert list(cal.index) == ["E1", "E2", "E3", "E5"]
    assert (cal.loc["E1", "next_step"], cal.loc["E1", "next_date"], cal.loc["E1", "days_remaining"]) == (sc.EXTENSION, date(2027, 1, 14), 25)
    assert (cal.loc["E2", "next_step"], cal.loc["E2", "next_date"]) == (sc.PROTEST, date(2027, 5, 19))
    assert (cal.loc["E3", "next_step"], cal.loc["E3", "next_date"]) == (sc.COURT_ACTION, date(2028, 3, 2))
    # the filing error takes the router's soonest correction, and is not duty in dispute
    assert (cal.loc["E5", "next_step"], cal.loc["E5", "next_date"]) == (sc.CORRECT_FILING, date(2026, 12, 23))
    assert "Post summary correction" in cal.loc["E5", "note"] and not cal.loc["E5", "in_dispute"]
    assert cal.loc[["E1", "E2", "E3"], "in_dispute"].all()
    # drawback alternative: claimable rows only
    assert cal.loc["E1", "drawback_s122_refund"] == 99.0 and cal.loc["E3", "drawback_s122_refund"] == 0.0
    # the CAPE note goes on unliquidated entries only
    assert "CAPE" in cal.loc["E1", "note"] and cal.loc["E2", "note"] == ""
    assert cal.loc["E1", "broker_name"] == "Test Broker" and cal.loc["E1", "confidence"] == "medium"
    assert cal.loc["E2", "confidence"] == "low"
    # an entry whose IEEPA line is itself a filing error gets the "review that filing first" note, not "pending"
    rev = sc.build(e, fix, ledger, {"E1", "E2"}, BROKERS, AS_OF, RULES, ieepa_review={"E1"}).set_index("entry_number")
    assert cal.loc["E1", "note"] == sc.NOTE_IEEPA_PENDING and rev.loc["E1", "note"] == sc.NOTE_IEEPA_REVIEW
    assert "review that filing first" in rev.loc["E1", "note"] and rev.loc["E1", "ieepa_refund_pending"]


def test_action_list_and_sheet():
    e = _entries([{"entry_number": "E1"}, {"entry_number": "E2", "s122_duty": 5000.0},
                  {"entry_number": "E3", "scheduled_liquidation_date": date(2027, 3, 1), "s122_duty": 9000.0}])
    cal = sc.build(e, NO_FIX, NO_LEDGER, set(), BROKERS, AS_OF, RULES)
    a = sc.action_list(cal)
    assert list(a.entry_number) == ["E2", "E1", "E3"] and list(a["rank"]) == [1, 2, 3]     # bucket first, then duty
    soon = sc.liquidating_soon(cal, AS_OF, 30)
    assert list(soon.entry_number) == ["E2", "E1"] and list(soon.days_to_liquidation) == [26, 26]
    assert sc.by_month(cal).s122_duty.sum() == pytest.approx(15000.0)


# ---------- the rules file

def test_every_option_and_status_item_has_a_source_and_confidence():
    raw = yaml.safe_load((CONFIG / "s122_rules.yaml").read_text())
    for key, o in raw["options"].items():
        assert o["source_url"].startswith("https://") and o["confidence"] in ("high", "medium", "low"), key
        assert o["caveat"], key
    for it in raw["status"]["items"]:
        assert it["source_url"].startswith("https://") and it["confidence"] in ("high", "medium", "low"), it["date"]
        if "secondary" in it["source"] or "news" in it["source"]:
            assert it["confidence"] == "low", it["date"]                 # nothing from a news report above low
        if it["confidence"] == "high":                                   # high only when read from an official site
            host = it["source_url"].split("/")[2]
            assert host.endswith((".uscourts.gov", "law.cornell.edu", "federalregister.gov", ".cbp.gov")), it["date"]
    assert raw["options"]["PROTEST"]["confidence"] == "low"              # the date is firm, the effect is not
    assert [i["date"] for i in raw["status"]["items"]] == sorted(i["date"] for i in raw["status"]["items"])


# ---------- the generated calendar

@pytest.fixture(scope="module")
def cal():
    return pd.read_csv(OUTPUTS / "s122_calendar.csv")


def test_calendar_is_exactly_the_entries_with_surcharge(cal, con):
    w = con.execute("SELECT entry_number, s122_duty FROM marts.fct_entry WHERE s122_duty > 0").df()
    assert cal.entry_number.is_unique and set(cal.entry_number) == set(w.entry_number)
    assert cal.s122_duty.sum() == pytest.approx(float(w.s122_duty.sum()))
    j = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]
    assert cal.s122_duty.sum() == pytest.approx(j["duty_by_program"]["SECTION_122"], abs=0.01)


def test_calendar_split_matches_the_router(cal):
    """Surcharge outside the window is the router's out-of-window check, entry for entry and dollar for dollar."""
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    v12 = c[c.check_id == sc.OUT_OF_WINDOW_CHECK].groupby("entry_number").duty_impact.sum()
    out = cal[~cal.in_dispute].set_index("entry_number").s122_duty
    assert set(out.index) == set(v12.index) and (out - v12.reindex(out.index)).abs().max() < 0.01
    assert cal[cal.in_dispute].next_step.isin([sc.EXTENSION, sc.PROTEST, sc.COURT_ACTION]).all()
    assert (cal[~cal.in_dispute].next_step == sc.CORRECT_FILING).all()


def test_calendar_dates(cal):
    d = cal[cal.in_dispute].copy()
    for col in ("entry_date", "scheduled_liquidation_date", "extension_request_by", "protest_deadline_date",
                "court_action_deadline_date", "next_date"):
        d[col] = pd.to_datetime(d[col])
    open_ = d[d.liquidation_date.isna()]
    assert ((open_.scheduled_liquidation_date - open_.extension_request_by).dt.days == 1).all()
    assert ((open_.protest_deadline_date - open_.scheduled_liquidation_date).dt.days == 180).all()
    assert open_.protest_deadline_is_projected.all()
    assert (d.court_action_deadline_date.dt.year - d.entry_date.dt.year == 2).all()
    ext = d[d.next_step == sc.EXTENSION]
    assert (ext.next_date == ext.extension_request_by).all() and (ext.days_remaining >= 0).all()


def test_calendar_links_to_drawback_and_triage(cal):
    led = pd.read_csv(OUTPUTS / "drawback_matches.csv")
    want = led[led.claim_status == "CLAIMABLE"].groupby("entry_number").drawback_s122_duty.sum()
    got = cal.set_index("entry_number").drawback_s122_refund
    assert (got - want.reindex(got.index).fillna(0)).abs().max() < 1e-6
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    assert (cal.ieepa_refund_pending == cal.entry_number.isin(set(t.entry_number))).all()
    # IEEPA collection ended the day before the surcharge began, so an entry with surcharge in dispute and IEEPA
    # duty always has that IEEPA line outside its dates: every one is on the review route, and the note says so
    both = cal[cal.in_dispute & cal.ieepa_refund_pending]
    review = set(t.loc[t.path_id == "REVIEW_OUTSIDE_WINDOW", "entry_number"])
    assert len(both) > 0 and both.entry_number.isin(review).all()
    assert (both.loc[both.liquidation_date.isna(), "note"] == sc.NOTE_IEEPA_REVIEW).all()
    s = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]["s122"]
    assert s["ieepa_pending_review_entries"] == s["ieepa_pending_entries"] == int(both.liquidation_date.isna().sum())
    # the ledger's Section 122 total splits into duty in dispute and duty on the filing-error entries
    assert s["drawback_all"] == pytest.approx(want.sum())
    assert s["drawback_alternative"] + s["drawback_outside_window"] == pytest.approx(s["drawback_all"])
    assert s["drawback_outside_window"] == pytest.approx(cal.loc[~cal.in_dispute, "drawback_s122_refund"].sum())
    out = led[(led.claim_status == "CLAIMABLE") & (led.drawback_s122_duty > 0)
              & led.entry_number.isin(set(cal.loc[~cal.in_dispute, "entry_number"]))]
    assert out.open_correction.all()                                     # the page says these carry the flag


def test_outputs_reconcile(cal):
    s = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]["s122"]
    assert s["in_dispute_duty"] + s["outside_window_duty"] == pytest.approx(cal.s122_duty.sum())
    assert s["in_dispute_entries"] + s["outside_window_entries"] == len(cal) == s["entries"]
    a = pd.read_csv(OUTPUTS / "s122_action_list.csv")
    assert len(a) == len(cal) and list(a["rank"]) == list(range(1, len(a) + 1)) and a.deadline_bucket.is_monotonic_increasing
    soon = pd.read_csv(OUTPUTS / "s122_liquidating_30d.csv")
    assert len(soon) == s["liquidating_30d"]["entries"] and soon.s122_duty.sum() == pytest.approx(s["liquidating_30d"]["duty"])
    assert soon.days_to_liquidation.between(0, 30).all() and soon.scheduled_liquidation_date.is_monotonic_increasing
    summ = pd.read_csv(OUTPUTS / "s122_summary.csv")
    assert summ.s122_duty.sum() == pytest.approx(cal.s122_duty.sum()) and summ.entries.sum() == len(cal)
    assert sum(r["duty"] for r in s["by_step"]) == pytest.approx(cal.s122_duty.sum())
    assert s["liquidating_30d"]["duty"] <= s["liquidating_90d"]["duty"] <= s["in_dispute_duty"]
