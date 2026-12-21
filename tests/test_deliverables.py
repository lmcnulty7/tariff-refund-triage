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
    for key in ("ieepa_total", "route_cape_duty", "route_protest_duty", "route_cit_duty", "route_review_duty",
                "urgent_90d", "dq_flagged", "fta_overpaid", "macro_precision", "macro_recall",
                "pooled_recall", "entries", "lines", "headline_sentence", "rules_as_of_note", "drawback_caveat"):
        assert m[key] in readme, key


def test_readme_opening_order():
    """Headline first, then the synthetic-data note with the rules date, then the site line."""
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    blocks = [b.strip() for b in (ROOT / "README.md").read_text().split("\n\n")]
    assert blocks[0].startswith("# ")
    assert blocks[1] == f"**{m['headline_sentence']}**"
    assert blocks[2].startswith("> **All entry-level data is synthetic.**") and m["rules_as_of_note"] in blocks[2]
    assert blocks[3].startswith("**Live site:**")


def test_drawback_estimate_not_in_headline_places():
    """D069: the overstated estimate stays out of the README results table and the one-screen summary."""
    readme = (ROOT / "README.md").read_text()
    assert "drawback estimate" not in readme.split("## How to run")[0].lower()
    _, text = _parse("ieepa_refund_triage_report.html")
    assert "drawback" not in text.lower()
    _, full = _parse("full_report.html")
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    assert m["drawback_caveat"] in full


def test_handoff_json_valid():
    files = sorted((ROOT / "handoff" / "adf_fabric").rglob("*.json"))
    assert {f.parent.name for f in files} >= {"linkedService", "dataset", "dataflow", "pipeline"}
    for f in files:
        d = json.loads(f.read_text())
        assert {"name", "properties"} <= d.keys(), f.name
        text = f.read_text().lower()
        assert "not deployed" not in text and "reference-only" not in text, f"{f.name} is deployed now"
        # managed identity everywhere: no keys, passwords or connection strings in the definitions
        for secret in ("password", "accountkey", "connectionstring", "sas"):
            assert f'"{secret}' not in text, f"{f.name} carries a {secret}"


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
    order = ["report-header", "headline", "kpis", "deadlines", "no-deadline", "actions", "trust", "also-found",
             "report-footer"]
    assert [i for i in p.ids if i in order] == order
    assert not RAW_ID.search(text), RAW_ID.findall(text)
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("headline_sentence", "trust_sentence", "also_found_sentence", "dq_flagged", "no_deadline",
                "rules_as_of_note"):
        assert m[key] in text, key
    assert "All entry-level data is synthetic" in text and "will be lost" not in text
    html = (ROOT / "reports" / "ieepa_refund_triage_report.html").read_text()
    assert 'href="full_report.html"' in html and "../README.md" in html and "../SOURCES.md" in html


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
