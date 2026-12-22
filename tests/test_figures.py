"""Every dollar a page shows carries its state, its direction and its unit (DECISIONS.md D106, improvement 2).

State: a total called a refund or a claim is split into ready to file, needs a step first, waiting on CBP or a
court, and closed, and the parts add to the total. Direction: duty to recover and duty owed are never added
together. Unit: a count is named for what it counts.
"""
import json
import re
from html.parser import HTMLParser

import pandas as pd

from common.labels import STATE_CLOSED, STATE_ORDER, STATE_READY, STATE_STEP, STATE_WAITING
from common.paths import OUTPUTS, ROOT
from deliver.metrics import usd, usd_down, usd_up


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        self._skip += tag in ("script", "style")

    def handle_endtag(self, tag):
        self._skip -= tag in ("script", "style")

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


def _page(name: str) -> str:
    p = _Text()
    p.feed((ROOT / "site" / name).read_text())
    return " ".join(" ".join(p.text).split())


def _metrics() -> dict:
    return json.loads((OUTPUTS / "metrics.json").read_text())


PAGES = sorted(p.name for p in (ROOT / "site").glob("*.html"))


def test_ieepa_total_is_split_by_state_and_the_parts_add_up():
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    assert set(t.state) <= set(STATE_ORDER) and t.state.notna().all()
    by = t.groupby("state").ieepa_duty.sum()
    assert abs(by.sum() - t.ieepa_duty.sum()) < 0.01                               # every entry is in one state
    # the definitions, from fields the triage already has
    assert (t[t.state == STATE_CLOSED].days_remaining < 0).all()
    assert (t[t.state == STATE_WAITING].route == "Wait for CAPE class phase").all()
    step = t[t.state == STATE_STEP]
    assert ((step.route == "Review filing first") | step.dq_review_flags.notna()).all()
    ready = t[t.state == STATE_READY]
    assert ready.dq_review_flags.isna().all() and not (ready.days_remaining < 0).any()
    m = _metrics()["text"]
    for key, state in (("ready", STATE_READY), ("step", STATE_STEP), ("waiting", STATE_WAITING), ("closed", STATE_CLOSED)):
        assert m[f"ieepa_{key}"] == usd(by[state])
        assert m[f"ieepa_{key}"] in m["headline_sentence"]                         # the headline carries the split
    text = _page("ieepa.html")
    assert m["headline_sentence"] in text and f"{m['ieepa_ready']} ready to claim" in text


def test_drawback_total_is_split_by_state_and_the_parts_add_up():
    d = pd.read_csv(OUTPUTS / "drawback_matches.csv")
    c = d[d.claim_status == "CLAIMABLE"]
    ready, after = c[c.state == STATE_READY], c[c.state == STATE_STEP]
    assert len(ready) + len(after) == len(c) and not (ready.cape_first | ready.open_correction).any()
    assert (after.cape_first | after.open_correction).all()
    assert (d[d.claim_status != "CLAIMABLE"].state == STATE_STEP).all()            # needs records: a step first
    m = _metrics()["text"]
    assert (m["dbk_ready"], m["dbk_after"]) == (usd(ready.estimated_drawback.sum(), 2), usd(after.estimated_drawback.sum()))
    assert m["dbk_total"] == usd(c.estimated_drawback.sum(), 2)
    for key in ("dbk_total", "dbk_ready", "dbk_after"):
        assert m[key] in m["dbk_headline_short"] and m[key] in _page("drawback.html")


def test_no_bare_recoverable_or_claimable_now():
    """The two words that promised more than the number held. "Recoverable per unit" is the ledger's per-unit
    amount and stays; nothing else may call a total recoverable or claimable now."""
    allowed = ("recoverable per unit", "recoverable duty")  # the ledger's per-unit amount, a defined term
    for name in PAGES:
        text = _page(name).lower()
        assert "claimable now" not in text, name
        for a in allowed:
            text = text.replace(a, "")
        assert "recoverable" not in text, (name, re.findall(r".{40}recoverable.{20}", text)[:2])
    readme = (ROOT / "README.md").read_text().lower()
    assert "claimable now" not in readme and "recoverable on paper" not in readme
    assert "is recoverable" not in readme and "is claimable on re-exported" not in readme


def test_money_to_recover_and_money_owed_are_never_added():
    """In the page code no absolute value of duty is summed, and each figure that used to mix directions is two."""
    for f in ("report.py", "metrics.py"):
        code = (ROOT / "src" / "deliver" / f).read_text()
        assert not re.search(r"\.abs\(\)\s*\.sum\(\)", code), f
    j = _metrics()
    c, m = j["analytics"]["corrections"], j["text"]
    assert "due_30d_duty" not in c and "corr_due30_duty" not in m
    cand = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    due = cand[(cand.tool != "CLOSED") & cand.days_remaining.between(0, 30)]
    assert m["corr_due30_recover"] == usd_down(due.duty_impact.clip(lower=0).sum())
    assert m["corr_due30_owed"] == usd_up(-due.duty_impact.clip(upper=0).sum())
    assert f"{m['corr_due30_recover']} to recover; {m['corr_due30_owed']} owed" in _page("corrections.html")
    # the stacking errors: each check runs one way, and the two totals are stated apart
    stack = cand[cand.check_id.str.contains("V1[1-4]_")]
    for row in j["analytics"]["stack_checks"]:
        impact = stack[stack.check_id == row["check_id"]].duty_impact
        assert row["direction"] == ("not owed" if (impact >= 0).all() else "owed") and ((impact >= 0).all() or (impact <= 0).all())
    assert m["stack_not_owed"] == usd_down(stack.duty_impact.clip(lower=0).sum())
    assert m["stack_owed"] == usd_up(-stack.duty_impact.clip(upper=0).sum())
    text = _page("tariffs-2026.html")
    assert m["stack_not_owed"] in text and m["stack_owed"] in text
    for name in PAGES:
        assert "not owed or not filed" not in _page(name), name


def test_counts_are_named_for_what_they_count():
    """A correction is one error on one line; a line with two errors is two corrections. The pages say corrections."""
    cand = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    open_ = cand[cand.tool != "CLOSED"]
    dollars = open_[open_.duty_impact != 0]
    j = _metrics()
    c, m = j["analytics"]["corrections"], j["text"]
    assert c["dollar_open_lines"] == len(dollars) > c["dollar_open_distinct_lines"]   # more corrections than lines
    assert f"across {m['corr_dollar_lines']} corrections" in m["corr_headline_short"]
    text = _page("corrections.html")
    assert not re.search(r"[\d,]+ (entry )?lines", text.replace("Per 1,000 lines filed", "")), re.findall(r"[\d,]+ (?:entry )?lines.{20}", text)
    assert "corrections due within 30 days" in text and "corrections due within 30 days" in _page("index.html")
    stack = sum(int(r["exceptions"]) for r in j["analytics"]["stack_checks"])
    assert f"{stack:,} filing errors" in m["stack_headline_short"] and "entry lines carry" not in m["stack_headline_short"]
