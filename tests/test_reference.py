"""Reference data and config integrity: no invented headings, every rule sourced."""
import pandas as pd
import yaml

from common.paths import CONFIG, REFERENCE

REF_COLS = ["heading", "program", "country_scope", "description", "effective_date", "end_date", "rate_pct",
            "rate_type", "applies_to", "source_url", "access_date", "confidence", "notes"]


def load_ref():
    return pd.read_csv(REFERENCE / "ieepa_ch99.csv", dtype=str, keep_default_na=False)


def test_ieepa_reference_columns_and_values():
    d = load_ref()
    assert list(d.columns) == REF_COLS
    assert d.heading.str.fullmatch(r"9903\.0[12]\.\d{2}").all()
    assert d.confidence.isin(["high", "medium", "low"]).all()
    assert d.source_url.str.startswith("http").all()
    eff, end = pd.to_datetime(d.effective_date), pd.to_datetime(d.end_date)
    assert (eff <= end).all()


def test_schedule_headings_exist_in_reference():
    ref = set(load_ref().heading)
    s = pd.read_csv(CONFIG / "ieepa_synth_schedule.csv", dtype=str, keep_default_na=False)
    used = set(s.heading) | (set(s.heading_if_base_at_or_above) - {""})
    assert used <= ref, used - ref


def test_schedule_inside_collection_window():
    rules = yaml.safe_load((CONFIG / "refund_rules.yaml").read_text())
    w = rules["ieepa_collection_window"]
    s = pd.read_csv(CONFIG / "ieepa_synth_schedule.csv", dtype=str)
    assert (s.effective_date >= w["start"]).all() and (s.end_date <= w["end"]).all()


def test_all_headings_verified_live():
    v = pd.read_csv(REFERENCE / "ieepa_ch99_verification.csv")
    assert v.in_live_hts.all()


def test_refund_rules_sourced_and_ordered():
    rules = yaml.safe_load((CONFIG / "refund_rules.yaml").read_text())
    for r in rules["recovery_paths"]:
        assert r["source_url"].startswith("http") and r["confidence"] in ("high", "medium", "low"), r["id"]
    assert rules["recovery_paths"][-1]["conditions"] in ({}, None), "last rule must be a catch-all"
    for k, v in rules["timelines"].items():
        assert v["source_url"].startswith("http"), k
    later = rules["later_developments"]
    assert "{as_of}" in later["reader_note"]
    for item in later["items"]:
        assert item["source_url"].startswith("http") and item["confidence"] in ("high", "medium", "low"), item["date"]
    assert max(i["date"] for i in later["items"]) > rules["as_of_date"], "nothing listed is later than the analysis date"


def test_hts_reference_codes_are_10_digit():
    h = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str)
    assert h.hts10.str.fullmatch(r"\d{10}").all()
    assert h.hts10.is_unique
