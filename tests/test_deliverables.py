"""Deliverables: rendered docs carry no unresolved placeholders, numbers match metrics, handoff JSON is valid."""
import json
import re
from html.parser import HTMLParser

from common.paths import OUTPUTS, ROOT

RENDERED = ["README.md", "deliverables/client_memo.md", "deliverables/one_pager.md",
            "handoff/powerbi_build_guide.md", "handoff/alteryx_build_guide.md", "handoff/power_automate_guide.md"]


def test_rendered_docs_have_no_placeholders():
    for f in RENDERED:
        text = (ROOT / f).read_text()
        assert "{{" not in text, f


def test_readme_numbers_match_metrics():
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    readme = (ROOT / "README.md").read_text()
    for key in ("ieepa_total", "route_cape_duty", "route_class_duty", "route_review_duty", "what_moved_sentence",
                "what_moved_table", "class_fallback_90d_duty", "corr_headline_sentence", "corr_by_tool_table",
                "corr_by_broker_table", "corr_closed_sentence", "dbk_headline_sentence", "dbk_bridge_table",
                "dbk_program_table", "dbk_gaps_sentence", "dbk_limits_note", "s122_headline_sentence",
                "s122_status_note", "s122_by_step_table", "s122_options_table", "s122_limits_note",
                "urgent_90d", "dq_flagged", "fta_overpaid", "macro_precision", "macro_recall",
                "pooled_recall", "entries", "lines", "headline_sentence", "rules_as_of_note", "drawback",
                "drawback_note", "drawback_bridge_sentence"):
        assert m[key] in readme, key


def test_readme_opening_order():
    """Headline first, then the synthetic-data note with the rules date, then the site line."""
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    blocks = [b.strip() for b in (ROOT / "README.md").read_text().split("\n\n")]
    assert blocks[0].startswith("# ")
    assert blocks[1] == f"**{m['headline_sentence']}**"
    assert blocks[2].startswith("> **All entry-level data is synthetic.**") and m["rules_as_of_note"] in blocks[2]
    assert blocks[3].startswith("**Live site:**")


def test_drawback_figure_is_the_claimable_total():
    """D090: the headline drawback figure is what the ledger marks claimable, and the bridge from the first
    published estimate is shown."""
    j = json.loads((OUTPUTS / "metrics.json").read_text())
    h, d, m = j["analytics"]["headline"], j["analytics"]["drawback"], j["text"]
    assert h["drawback_estimate"] == d["claimable"] > 0 and d["needs_records"] > 0
    assert d["claimable"] < d["claimable"] + d["needs_records"] and 0 < d["exports_usmca"] < d["exports_total"]
    _, summary = _parse("ieepa_refund_triage_report.html")
    assert m["drawback"] in summary and m["dbk_headline_sentence"] in summary
    _, full = _parse("full_report.html")
    assert m["drawback_note"] in full and m["drawback_bridge_sentence"] in full


def test_s122_report_says_what_it_is():
    """The page is a calendar, not a refund estimate, and says where the litigation stands."""
    p, text = _parse("s122_report.html")
    order = ["report-header", "question", "headline", "status-short", "kpis", "actions", "by-month", "alternatives",
             "status", "status-note", "by-step", "options", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("s122_status_note", "s122_headline_sentence", "s122_in_dispute", "s122_liq30_entries",
                "s122_outside_sentence", "s122_drawback_alt", "s122_limits_note", "s122_drawback_split_sentence",
                "s122_ieepa_sentence"):
        assert m[key] in text, key
    assert "Review filing first" in m["s122_ieepa_sentence"] and "IEEPA refund pending" not in text
    # the same sentence explains the Section 122 drawback figure on the drawback page
    assert m["s122_drawback_split_sentence"] in _parse("drawback_report.html")[1]
    assert "All entry-level data is synthetic" in text and "not a refund estimate" in text
    assert "Slip Op. 26-47" in text and "three importers only" in m["s122_status_note"]
    for raw in ("NOT_LIQUIDATED", "OUTSIDE_WINDOW", "CORRECT_FILING", "COURT_ACTION", "$-"):
        assert raw not in text, raw


def test_tariffs_2026_report_table_total_and_status():
    """The 2026 tariffs page: the program table adds up to the 2026 total without the China duties, every legal
    status names its source, and what could not be confirmed for the forced-labor cases is said on the page."""
    import yaml

    from common.paths import CONFIG
    from deliver.metrics import usd
    from deliver.report import stack_programs
    p, text = _parse("tariffs_2026_report.html")
    order = ["report-header", "question", "headline", "programs", "headline-detail", "program-table",
             "filing-errors", "checks-table",
             "s122-calendar", "s122-link", "by-month", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    j = json.loads((OUTPUTS / "metrics.json").read_text())
    m, dp = j["text"], j["analytics"]["duty_by_program"]
    programs, cfg = stack_programs()
    assert [q["id"] for q in programs] == ["SECTION_122", "SECTION_301_CN", "SECTION_301_FL", "SECTION_301_BR",
                                           "SECTION_232_AUTO_PARTS", "SECTION_232_METALS"]
    in_total = [q for q in programs if not q["reader"].get("predates_2026")]
    assert [q["id"] for q in programs if q["reader"].get("predates_2026")] == ["SECTION_301_CN"]
    assert usd(sum(dp[q["id"]] for q in in_total)) == m["stack_2026_total"]          # China is not in the total
    assert f"2026 total {m['stack_2026_total']}" in " ".join(text.split())
    assert "In force before 2026; not in the 2026 total" in text and usd(dp["SECTION_301"]) in text
    html = (ROOT / "reports" / "tariffs_2026_report.html").read_text()
    for q in programs:
        r = q["reader"]
        for part in (r["name"], r["rate"], r["covered"], " ".join(r["legal_status"].split())):
            assert part in " ".join(text.split()), (q["id"], part)
        assert r["legal_status_confidence"] in ("high", "medium", "low") and r["legal_status_sources"]
        for s in r["legal_status_sources"]:
            assert s["url"].startswith("https://") and f'href="{s["url"]}"' in html, s
        assert isinstance(q["drawback_eligible"], bool)
    assert f"Legal status as read on {cfg['legal_status_read_date']}" in " ".join(text.split())
    # the forced-labor cases: confirmed from the court's own list, and the unconfirmed part is labeled
    fl = next(q for q in programs if q["id"] == "SECTION_301_FL")["reader"]
    assert "no decision as of" in " ".join(fl["legal_status"].split())
    assert "not confirmed from a court document" in " ".join(fl["legal_status_unconfirmed"].split())
    assert " ".join(fl["legal_status_unconfirmed"].split()) in " ".join(text.split())
    assert fl["legal_status_confidence"] != "high"
    assert any(s["url"].startswith("https://www.cit.uscourts.gov/") for s in fl["legal_status_sources"])
    srules = yaml.safe_load((CONFIG / "s122_rules.yaml").read_text())
    assert " ".join(srules["status"]["reader_short"].split()) == m["s122_status_short"] and m["s122_status_short"] in text
    # the four stacking checks, each with its lines as a download, and the totals of the headline
    sk = j["analytics"]["stack_checks"]
    assert len(sk) == 4 and f"{sum(k['exceptions'] for k in sk):,}" == m["stack_exceptions"]
    for k in sk:
        assert f'href="../outputs/exceptions/{k["check_id"]}.csv" download' in html and usd(k["duty_at_stake"]) in text
        assert k["check_id"] not in text
    assert m["stack_headline_short"] in text and m["stack_breakdown_sentence"] in text
    assert m["s122_headline_sentence"] in text
    assert "All entry-level data is synthetic" in text and not RAW_ID.search(text), RAW_ID.findall(text)


def test_reader_rates_are_the_rates_in_the_rules():
    """Every percentage in a program's plain-language rate is a rate or a cap of that program in the rules file."""
    from deliver.report import stack_programs

    def numbers(node) -> set[float]:
        if isinstance(node, dict):
            own = {float(v) for k, v in node.items() if k in ("rate_pct", "cap_pct") and v is not None}
            return own.union(*(numbers(v) for v in node.values()))
        if isinstance(node, list):
            return set().union(*(numbers(v) for v in node)) if node else set()
        return set()

    for q in stack_programs()[0]:
        rules = numbers({k: v for k, v in q.items() if k != "reader"})
        said = {float(x) for x in re.findall(r"(\d+(?:\.\d+)?)%", q["reader"]["rate"])}
        assert said and said <= rules, (q["id"], said, rules)


def test_drawback_report_order_and_plain_labels():
    p, text = _parse("drawback_report.html")
    order = ["report-header", "question", "headline", "kpis", "ledger", "by-program", "sequence", "gaps",
             "calendar", "method", "choices", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("dbk_headline_sentence", "drawback", "dbk_needs_records", "dbk_held_back", "dbk_cape_first",
                "dbk_calendar_sentence", "dbk_limits_note"):
        assert m[key] in text, key
    assert "All entry-level data is synthetic" in text
    for raw in ("DIRECT_IDENTIFICATION", "NEEDS_RECORDS", "CLAIMABLE", "LOT_REFERENCE_MISSING", "$-"):
        assert raw not in text, raw


class _Visible(HTMLParser):
    """Collects visible text and the ids of top-level sections, skipping <script> and <style>."""
    def __init__(self):
        super().__init__()
        self.text, self.ids, self._skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        a = dict(attrs)
        if a.get("id") and not a["id"].startswith("summary-chart"):
            self.ids.append(a["id"])

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


RAW_ID = re.compile(r"IMP-[ABC]|CAPE_|\bV\d\d")


def _parse(name):
    p = _Visible()
    p.feed((ROOT / "reports" / name).read_text())
    return p, " ".join(p.text)


def test_summary_report_order_and_plain_labels():
    p, text = _parse("ieepa_refund_triage_report.html")
    order = ["report-header", "question", "headline", "kpis", "actions", "deadlines", "no-deadline", "rules-as-of",
             "rules-note", "trust", "also-found", "corrections-link", "drawback-link", "s122-link", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    assert not RAW_ID.search(text), RAW_ID.findall(text)
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("headline_sentence", "trust_sentence", "also_found_sentence", "dq_flagged", "no_deadline",
                "rules_as_of_note"):
        assert m[key] in text, key
    assert "All entry-level data is synthetic" in text and "will be lost" not in text
    html = (ROOT / "reports" / "ieepa_refund_triage_report.html").read_text()
    assert 'href="full_report.html"' in html and "../README.md" in html and "../SOURCES.md" in html


def test_corrections_report_order_and_plain_labels():
    p, text = _parse("corrections_report.html")
    order = ["report-header", "question", "headline", "kpis", "headline-detail", "actions", "deadlines",
             "no-deadline", "by-tool", "by-broker", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    assert not RAW_ID.search(text), RAW_ID.findall(text)
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("corr_headline_short", "corr_headline_detail", "corr_overpaid", "corr_underpaid", "corr_due30_lines", "corr_closed_overpaid"):
        assert m[key] in text, key
    # the headline counts only lines that carry dollars, and names the other two groups
    c = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]["corrections"]
    assert c["dollar_open_lines"] == c["overpaid_open_lines"] + c["underpaid_open_lines"]
    assert c["dollar_open_lines"] + c["no_duty_open_lines"] + c["fix_at_source_lines"] == c["open_lines"]
    for key in ("corr_dollar_lines", "corr_no_duty_lines", "corr_fix_at_source_lines"):
        assert m[key] in m["corr_headline_sentence"], key
    assert m["corr_open_lines"] not in m["corr_headline_sentence"]
    assert "All entry-level data is synthetic" in text and "fictional brokers" in text
    assert "$-0" not in text and "EXTENSION_THEN_PSC" not in text and "CLAIM_1520D" not in text


def test_correction_dollars_are_rounded_against_the_reader():
    """Money to recover is rounded down and money owed or lost is rounded up, at the precision shown."""
    from deliver.metrics import usd, usd_down, usd_up
    assert (usd_down(1_782_790.38, 2), usd_up(1_840_226.06, 2)) == ("$1.78M", "$1.85M")
    assert (usd_down(1_999_999, 1), usd_up(1_000_001, 1)) == ("$1.9M", "$1.1M")
    assert (usd_down(668_900), usd_up(668_100)) == ("$668K", "$669K")
    assert usd_down(1_500_000, 2) == usd_up(1_500_000, 2) == usd(1_500_000, 2) == "$1.50M"     # exact values stay
    assert usd_up(1_780_000, 2) == "$1.78M" and usd_down(1_100_000) == "$1.1M"                 # no binary-noise drift
    m = json.loads((OUTPUTS / "metrics.json").read_text())
    c, tx = m["analytics"]["corrections"], m["text"]
    assert tx["corr_overpaid"] == usd_down(c["overpaid_open"], 2) and tx["corr_underpaid"] == usd_up(c["underpaid_open"], 2)
    assert tx["corr_closed_overpaid"] == usd_up(c["closed_overpaid"], 2)


def test_full_report_built_with_plain_labels():
    _, text = _parse("full_report.html")
    assert "All entry-level data is synthetic" in text and "Tariff scenarios" in text
    assert not RAW_ID.search(text), RAW_ID.findall(text)
    html = (ROOT / "reports" / "full_report.html").read_text()
    assert "FENTANYL_CN" not in html and "Fentanyl order: China" in html  # program codes are labelled in charts


def test_powerbi_totals_reconcile():
    j = json.loads((ROOT / "exports" / "powerbi" / "expected_totals.json").read_text())
    assert abs(j["total_duty"] - j["tariff_duty"]) < 0.01
    assert abs(sum(j["refund_by_path"].values()) - j["ieepa_duty"]) < 1
