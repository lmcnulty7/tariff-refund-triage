"""2026 tariff stack reference: the rules file is sourced, and its headings and rates match the cached CBP documents."""
import re

import pandas as pd
import yaml

from common.paths import CONFIG, RAW, REFERENCE
from refdata import stack_headings, stack_scope

CFG = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
PROGRAMS = {p["id"]: p for p in CFG["programs"]}
NEW = ("SECTION_122", "SECTION_301_BR", "SECTION_301_FL", "SECTION_232_AUTO_PARTS", "SECTION_232_METALS")


def _sourced(rule: dict, name: str) -> None:
    assert str(rule.get("source_url", "")).startswith("https://"), name
    assert rule.get("confidence") in ("high", "medium", "low"), name


def test_every_program_is_sourced():
    for pid, p in PROGRAMS.items():
        _sourced(p, pid)
        assert isinstance(p["drawback_eligible"], bool), pid
    for block in ("auto_parts", "metals"):
        _sourced(CFG["section_232"][block], block)
        assert CFG["section_232"][block]["drawback_eligible"] is False


def test_windows():
    assert PROGRAMS["SECTION_122"]["window"] == {"start": "2026-02-24", "end": "2026-07-23"}
    assert PROGRAMS["SECTION_301_FL"]["window"]["start"] == "2026-07-24"   # the day after Section 122 ends
    assert PROGRAMS["SECTION_301_BR"]["window"]["start"] == "2026-07-22"
    assert PROGRAMS["IEEPA"]["window"]["end"] == "2026-02-23"              # the day before Section 122 starts
    assert CFG["section_232"]["metals"]["effective_date"] == "2026-04-06"


def test_forced_labor_covers_sixty_economies_once():
    fl = PROGRAMS["SECTION_301_FL"]
    flat = [c for t in fl["tiers"].values() for c in t["headings"]]
    capped = [c for cap in fl["all_in_caps"] for c in (["EU"] if cap["countries"] == "EU" else cap["countries"])]
    assert len(flat) == len(set(flat)) == 55 and len(capped) == 5 and not set(flat) & set(capped)
    assert len(fl["tiers"]["flat_10"]["headings"]) == 17 and len(fl["tiers"]["flat_12_5"]["headings"]) == 38
    assert not set(flat) & set(CFG["eu_member_states"]) and len(CFG["eu_member_states"]) == 27
    headings = [h for t in fl["tiers"].values() for h in t["headings"].values()]
    headings += [cap[k] for cap in fl["all_in_caps"] for k in ("heading_below", "heading_at_or_above")]
    assert sorted(headings) == [f"9903.05.{n}" for n in range(20, 85)]      # 65 consecutive headings, none twice


def test_forced_labor_rates_match_the_cbp_message():
    """Parse CSMS 69326983 itself: each economy heading's rate there equals the rate in the rules file."""
    text = stack_headings._clean((RAW / "tariff_stack" / "csms_69326983_s301fl.html").read_text(errors="replace"))
    text = re.sub(r"\s+", " ", text)
    parts = re.split(r"(9903\.05\.\d\d) ?:", text)
    body = {}
    for h, b in zip(parts[1::2], parts[2::2], strict=False):
        body.setdefault(h, b[:700])
    fl = PROGRAMS["SECTION_301_FL"]
    for tier in fl["tiers"].values():
        for iso, h in tier["headings"].items():
            m = re.search(r"additional ad valorem rate of duty of (\d+(?:\.\d+)?) ?%|(\d+(?:\.\d+)?) ?% additional", body[h])
            rate = re.search(r"(\d+(?:\.\d+)?) ?%", body[h]).group(1) if not m else (m.group(1) or m.group(2))
            assert float(rate) == tier["rate_pct"], (iso, h, rate)
    for cap in fl["all_in_caps"]:
        assert "will not be assessed" in body[cap["heading_at_or_above"]], cap["heading_at_or_above"]
        low = body[cap["heading_below"]]
        assert "combined" in low and "less than" in low, cap["heading_below"]
        # CBP's HTML splits one figure ("1 2.5%"); compare digits only
        cap_digits = str(cap["cap_pct"]).replace(".0", "")
        assert cap_digits.replace(".", "") in re.sub(r"[ .]", "", low.split("combined")[1][:80]), cap["heading_below"]


def test_headings_table_is_current_and_every_new_heading_is_in_a_cached_source():
    committed = pd.read_csv(REFERENCE / "stack_ch99.csv", dtype=str, keep_default_na=False)
    rebuilt = pd.DataFrame(stack_headings.rows_from_config(CFG))
    assert set(committed.heading) == set(rebuilt.heading)
    new = committed[committed.program.isin(NEW)]
    assert len(new) == 87 and (new.found_in != "").all(), new[new.found_in == ""].heading.tolist()
    assert (committed.in_live_hts == "not_checked").all()                   # D074: the HTS API refused requests
    assert committed.source_url.str.startswith("https://").all()


def test_scope_table_is_current_and_explains_itself():
    committed = pd.read_csv(REFERENCE / "stack_scope.csv", dtype=str, keep_default_na=False)
    hts = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str, keep_default_na=False)
    assert sorted(committed.hts10) == sorted(hts.hts10)
    lists = stack_scope.load_lists()
    auto = committed[committed.s232_group == "AUTO_PARTS"]
    vehicle = set(CFG["section_232"]["auto_parts"]["vehicle_part_headings"])
    assert len(auto) and auto.heading.isin(vehicle).all() and (auto.matched_auto_parts != "").all()
    assert all(code.startswith(entry) and entry in lists["auto_parts"]
               for code, entry in zip(auto.hts10, auto.matched_auto_parts, strict=True))
    metals = committed[committed.s232_group.isin(["METALS_50", "METALS_25"])]
    assert set(metals.s232_from) == {"2026-04-06", "2026-06-08"} and (metals.matched_metals != "").all()
    # fasteners are Chapter 73 articles at 50 percent; laptops are on all three annex exemption lists
    assert set(committed[committed.heading == "7318"].s232_group) == {"METALS_50"}
    laptops = committed[committed.heading == "8471"]
    assert (laptops[["exempt_s122", "exempt_s301_fl", "exempt_s301_br"]] == "True").all().all()
    assert (laptops.s232_group == "").all()                                 # listed provision, not a vehicle part


def test_section_232_headings_named_by_the_exemptions():
    """The auto parts and metals duty headings must be in the lists that switch Section 122 and Section 301 off."""
    fl_list = stack_headings._clean((RAW / "tariff_stack" / "text" / "fl_hts_list.txt").read_text())
    s122 = stack_headings._clean((RAW / "tariff_stack" / "text" / "s122_annex1.txt").read_text())
    a, m = CFG["section_232"]["auto_parts"], CFG["section_232"]["metals"]
    auto = [a["duty"]["heading"], a["usmca"]["heading"]] + [c[k] for c in a["all_in_caps"]
                                                             for k in ("heading_below", "heading_at_or_above")]
    for h in auto:
        assert h in fl_list and h in s122, h
    # metals are named as "9903.82.02 and 9903.82.04-9903.82.26"; Section 122 names the older headings (not modeled)
    assert re.search(r"9903\.82\.02 and 9903\.82\.04.9903\.82\.26", fl_list)
    for g in m["groups"].values():
        n = int(g["heading"].rsplit(".", 1)[1])
        assert g["heading"].startswith("9903.82.") and (n == 2 or 4 <= n <= 26), g["heading"]
