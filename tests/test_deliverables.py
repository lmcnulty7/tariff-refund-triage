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
    for key in ("ieepa_total", "ieepa_ready", "ieepa_step", "ieepa_waiting", "ieepa_closed", "urgent_90d",
                "cal_due30", "cal_due30_money", "corr_overpaid", "corr_underpaid", "corr_dollar_lines",
                "corr_due30_lines", "dbk_total", "dbk_ready", "dbk_after", "dbk_needs_records", "stack_2026_total",
                "stack_exceptions", "stack_not_owed", "stack_owed", "s122_in_dispute", "s122_in_dispute_entries",
                "s122_liq30_entries", "checks", "pooled_recall", "pooled_precision", "planted_defects", "entries",
                "lines", "entered_value", "total_duty", "dbk_limits_note", "s122_limits_note", "drawback_note"):
        assert m[key] in readme, key


def test_readme_opening_order():
    """The site's title and sentence, the synthetic-data note, the site line, the questions, then how to run."""
    from deliver.report import SITE_SENTENCE, SITE_TITLE, TOPICS
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    readme = (ROOT / "README.md").read_text()
    blocks = [b.strip() for b in readme.split("\n\n")]
    assert blocks[0] == f"# {SITE_TITLE}" and blocks[1] == f"**{SITE_SENTENCE}**"
    assert blocks[2].startswith("> **All entry-level data is synthetic.**") and m["as_of"] in blocks[2]
    assert blocks[3].startswith("**Live site:**")
    lines = readme.splitlines()
    assert len(lines) <= 120, len(lines)                                         # about half its earlier length
    assert lines.index("## What it answers") < lines.index("## How to run") <= 40
    for t in TOPICS:                                                             # the same questions as the cards
        assert f"| {t['question']} |" in readme, t["key"]


def test_drawback_figure_is_the_claimable_total():
    """D090: the headline drawback figure is what the ledger marks claimable, and the bridge from the first
    published estimate is shown."""
    j = json.loads((OUTPUTS / "metrics.json").read_text())
    h, d, m = j["analytics"]["headline"], j["analytics"]["drawback"], j["text"]
    assert h["drawback_estimate"] == d["claimable"] > 0 and d["needs_records"] > 0
    assert d["claimable"] < d["claimable"] + d["needs_records"] and 0 < d["exports_usmca"] < d["exports_total"]
    _, page = _parse("drawback_report.html")
    assert m["dbk_total"] in page and m["dbk_headline_short"] in page
    assert "From the first estimate" not in page       # the project's own history is not the reader's problem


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
    from deliver.metrics import usd, usd_down, usd_up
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
        assert f'href="../outputs/exceptions/{k["check_id"]}.csv" download' in html
        shown = (usd_down if k["direction"] == "not owed" else usd_up)(k["duty_at_stake"])
        assert f"{shown} {k['direction']}" in " ".join(text.split()), k["check_id"]
        assert k["check_id"] not in text
    assert m["stack_headline_short"] in text and m["stack_breakdown_sentence"] in text
    assert m["s122_status_short"] in text and f"{m['s122_in_dispute']} is in dispute" in " ".join(text.split())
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
    order = ["report-header", "question", "headline", "kpis", "ledger", "waterfall", "by-program", "sequence",
             "gaps", "calendar", "method", "choices", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("dbk_headline_short", "dbk_total", "dbk_ready", "dbk_after", "dbk_needs_records", "dbk_held_back",
                "dbk_cape_first",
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
             "rules-note", "trust", "report-footer"]
    for gone in ("also-found", "stack-2026", "more-pages", "corrections-link"):   # leftovers of the old home page
        assert gone not in p.ids, gone
    assert [i for i in p.ids if i in order] == order
    assert not RAW_ID.search(text), RAW_ID.findall(text)
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    for key in ("headline_sentence", "trust_sentence", "ieepa_ready", "ieepa_step", "no_deadline",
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


def test_corrections_chart_is_two_series_around_zero_from_every_candidate():
    """Diverging columns: duty to recover above zero, duty owed below, two colors, every bar labeled; drawn from
    the full candidates file, not the capped action list."""
    import pandas as pd

    from deliver.metrics import usd_down, usd_up
    from deliver.report import (
        CORRECTIONS_CHART_DAYS,
        OWED_COLOR,
        RECOVER_COLOR,
        chart_corrections,
        corrections_by_month,
    )
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    g = corrections_by_month(c)
    d = c[(c.tool != "CLOSED") & c.days_remaining.between(0, CORRECTIONS_CHART_DAYS)]
    assert abs(g.recover.sum() - d.duty_impact.clip(lower=0).sum()) < 0.01
    assert abs(g.owed.sum() + d.duty_impact.clip(upper=0).sum()) < 0.01
    assert (g.recover >= 0).all() and (g.owed >= 0).all() and len(g) <= 13
    capped = corrections_by_month(pd.read_csv(OUTPUTS / "correction_action_list.csv"))
    assert g.recover.sum() >= capped.recover.sum() and len(d) > 1000      # the capped list would leave rows out
    fig = chart_corrections(g)
    assert [t.type for t in fig.data] == ["bar", "bar"] and fig.layout.barmode == "relative"
    assert [t.marker.color for t in fig.data] == [RECOVER_COLOR, OWED_COLOR] and RECOVER_COLOR != OWED_COLOR
    assert min(fig.data[0].y) >= 0 and max(fig.data[1].y) <= 0             # recover above zero, owed below
    lo, hi = fig.layout.yaxis.range
    assert lo < 0 < hi
    for t, col in zip(fig.data, ("recover", "owed"), strict=True):         # a label on every bar that has a value
        assert [bool(x) for x in t.text] == [v > 0 for v in g[col]]
    _, text = _parse("corrections_report.html")
    assert f"{usd_down(g.recover.sum(), 2)} to recover and {usd_up(g.owed.sum(), 2)} owed fall due" in text
    assert "The split by tool is in the table below." in text and "Which tool applies" in text


def test_drawback_waterfall_reconciles_to_the_outputs():
    """Potential drawback, less the lesser-of limit, less shipments needing records, is the claimable figure."""
    import pandas as pd

    from deliver.metrics import usd
    from deliver.report import chart_drawback_waterfall, drawback_steps
    j = json.loads((OUTPUTS / "metrics.json").read_text())
    d, m = j["analytics"]["drawback"], j["text"]
    led = pd.read_csv(OUTPUTS / "drawback_matches.csv")
    v = drawback_steps(led)
    assert abs(v["potential"] - v["held"] - v["needs"] - v["claimable"]) < 0.005
    assert abs(v["held"] - d["held_back_by_limit"]) < 0.01 and abs(v["needs"] - d["needs_records"]) < 0.01
    assert abs(v["claimable"] - d["claimable"]) < 0.01
    assert abs(v["potential"] - 0.99 * led.designated_duty.sum()) < 0.01   # 99% of the duty on designated imports
    assert (usd(v["held"]), usd(v["needs"])) == (m["dbk_held_back"], m["dbk_needs_records"])
    bar = chart_drawback_waterfall(v).data[0]
    ends = [b + x for b, x in zip(bar.base, bar.x, strict=True)]
    assert bar.base[0] == 0 and bar.base[3] == 0 and min(bar.base) == 0     # both totals start at zero
    assert abs(ends[1] - ends[0]) < 0.005 and abs(bar.base[1] - ends[2]) < 0.005 and abs(bar.base[2] - ends[3]) < 0.005
    assert all(bar.text) and bar.text[3] == usd(v["claimable"], 2) == m["dbk_total"]
    p, text = _parse("drawback_report.html")
    assert bar.text[0] in text and "meets the drawback rules: the lesser-of limit holds back" in text
    assert p.ids.index("ledger") < p.ids.index("waterfall") < p.ids.index("by-program")
    assert m["dbk_held_back"] in text and m["dbk_limit_binds_share"] in text  # both stay beside the waterfall


def test_ieepa_deadline_chart_drops_empty_months_and_notes_the_small_route():
    import pandas as pd

    from deliver.charts import deadline_frame
    from deliver.metrics import usd
    from deliver.report import NOTE_ROUTE, chart_summary_deadlines, summary_deadlines
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    main, noted = summary_deadlines(t)
    full = deadline_frame(t)
    assert NOTE_ROUTE not in main.columns and main.sum(axis=1).iloc[-1] > 0   # no empty month at the end
    assert abs(main.to_numpy().sum() + noted.sum() - full.to_numpy().sum()) < 0.01  # nothing dropped, only moved
    fig = chart_summary_deadlines(main)
    assert fig.layout.yaxis.range[0] == 0 and fig.layout.showlegend is (len(main.columns) > 1)
    labels = next(tr for tr in fig.data if tr.showlegend is False and not any(tr.y))
    assert list(labels.text) == [usd(v) for v in main.sum(axis=1)]            # every column is labeled
    _, text = _parse("ieepa_refund_triage_report.html")
    assert f"{usd(main.to_numpy().sum())} of" in text and "is the heaviest month" in text
    if len(noted):
        assert f"Not drawn: {usd(noted.sum())} on" in text and f"on the {NOTE_ROUTE} route" in text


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
