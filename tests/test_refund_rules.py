"""Rule engine: first match wins, deadlines computed from the configured basis."""
from datetime import date

import pandas as pd

from analytics.refund_triage import (
    BUCKET_ORDER,
    CLASS_RULE,
    action_list,
    assign_path,
    deadline_bucket,
    load_rules,
    what_moved,
)

RULES = load_rules()
BEFORE_ORDER = load_rules(disable=(CLASS_RULE,))  # the rules as they stood before the 2026-12-18 class order


def entry(**kw):
    base = {"entry_date": date(2025, 9, 1), "liquidation_status": "LIQUIDATED", "liquidation_date": None,
            "days_since_liquidation": None, "protest_filed": False, "cit_action_filed": False}
    base.update(kw)
    return base


def liq(days_ago, **kw):
    as_of = date.fromisoformat(RULES["as_of_date"])
    return entry(liquidation_date=date.fromordinal(as_of.toordinal() - days_ago), days_since_liquidation=days_ago,
                 **kw)


def test_unliquidated_goes_to_cape():
    r, dl = assign_path(entry(liquidation_status="UNLIQUIDATED", entry_date=date(2026, 2, 1)), RULES)
    assert r["id"] == "CAPE_PHASE_1" and dl is None


def test_recent_liquidation_cape_deadline():
    r, dl = assign_path(liq(30), RULES)
    assert r["id"] == "CAPE_PHASE_1_RECENT_LIQ"
    assert (dl - date.fromisoformat(RULES["as_of_date"])).days == 50


def test_class_member_past_80_days():
    """Since the 2026-12-18 order a class member liquidated more than 80 days ago waits for CAPE, with no deadline."""
    for e in (liq(81), liq(120), liq(200), liq(120, protest_filed=True)):
        r, dl = assign_path(e, RULES)
        assert r["id"] == CLASS_RULE and dl is None
    assert assign_path(liq(80), RULES)[0]["id"] == "CAPE_PHASE_1_RECENT_LIQ"          # still inside CAPE Phase 1
    assert assign_path(liq(120, cit_action_filed=True), RULES)[0]["id"] == "CAPE_PHASE_3_CIT_PLAINTIFF"  # not a class member


def test_protest_then_litigation_is_the_fallback():
    """With the class rule switched off the routing is what it was before the order."""
    assert CLASS_RULE not in [r["id"] for r in BEFORE_ORDER["recovery_paths"]]
    assert assign_path(liq(120), BEFORE_ORDER)[0]["id"] == "PROTEST"
    r, dl = assign_path(liq(200), BEFORE_ORDER)
    assert r["id"] == "CIT_LITIGATION" and dl == date(2027, 9, 1)
    assert assign_path(liq(120, protest_filed=True), BEFORE_ORDER)[0]["id"] == "CIT_LITIGATION"


def test_what_moved_keeps_every_entry_and_dollar():
    before = pd.DataFrame({"entry_number": ["a", "b", "c"], "route": ["File protest", "File at CIT", "Claim in CAPE"],
                           "ieepa_duty": [10.0, 20.0, 5.0]})
    after = pd.DataFrame({"entry_number": ["a", "b", "c"],
                          "route": ["Wait for CAPE class phase", "Wait for CAPE class phase", "Claim in CAPE"]})
    w = what_moved(before, after)
    assert w.entries.sum() == 3 and w.ieepa_duty.sum() == 35.0
    moved = w[w.route_before != w.route_after]
    assert set(moved.route_before) == {"File protest", "File at CIT"} and moved.ieepa_duty.sum() == 30.0


def test_cit_plaintiff_phase3():
    assert assign_path(liq(300, cit_action_filed=True), RULES)[0]["id"] == "CAPE_PHASE_3_CIT_PLAINTIFF"


def test_outside_window_is_review():
    r, _ = assign_path(liq(300, entry_date=date(2025, 1, 15)), RULES)
    assert r["id"] == "REVIEW_OUTSIDE_WINDOW"


def test_deadline_bucket_boundaries():
    expect = {0: "1", 1: "1", 7: "1", 8: "2", 30: "2", 31: "3", 90: "3", 91: "4", 400: "4", None: "5", -1: "6"}
    for days, prefix in expect.items():
        assert deadline_bucket(days).startswith(prefix + ":"), days
    assert deadline_bucket(pd.NA).startswith("5:")
    assert sorted(BUCKET_ORDER) == BUCKET_ORDER  # string order is priority order


def test_rank_bucket_before_amount():
    """A small refund due tomorrow outranks a large one due in 15 days; inside a bucket, larger duty first."""
    t = pd.DataFrame({"entry_number": ["big15", "small1", "mid3", "none", "passed"],
                      "ieepa_duty": [900_000.0, 1_000.0, 50_000.0, 5_000_000.0, 10.0],
                      "days_remaining": pd.array([15, 1, 3, None, -5], dtype="Int64")})
    t["deadline_bucket"] = t.days_remaining.map(deadline_bucket)
    assert list(action_list(t).entry_number) == ["mid3", "small1", "big15", "none", "passed"]
