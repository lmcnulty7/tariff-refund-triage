"""A universal statement is proven or softened (DECISIONS.md D106, improvement 4).

Every sentence on a site page or in the README that says every, all, none, never, only or always must be in the
register below, paired with one of:

    a check     a function here that proves it from the outputs, the rule files or the code
    a source    a file of fetched sources or rules, and the words in it that state the rule
    a label     the word is a name or a table value, not a claim; the reason is written down

A new universal sentence fails this test until it is registered, so it is either proven or reworded. A check
that stops holding fails here too, which is how a page claim is kept true of what the code does.
"""
import json
import re
from html.parser import HTMLParser

import duckdb
import pandas as pd
import yaml

from common.paths import CONFIG, OUTPUTS, ROOT, WAREHOUSE

SITE = ROOT / "site"
UNIVERSAL = re.compile(r"\b(every|all(?!-in)|none|never|only|always)\b", re.I)  # "all-in" is a rate structure
BLOCK = {"p", "li", "td", "th", "h1", "h2", "h3", "div", "dt", "dd", "footer", "section", "tr"}
BREAK = " "


class _Blocks(HTMLParser):
    """Visible text with a break at every block element; scripts, styles, drawings and the menu left out."""
    def __init__(self):
        super().__init__()
        self.out, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        self._skip += tag in ("script", "style", "svg", "nav")
        if tag in BLOCK:
            self.out.append(BREAK)

    def handle_endtag(self, tag):
        self._skip -= tag in ("script", "style", "svg", "nav")
        if tag in BLOCK:
            self.out.append(BREAK)

    def handle_data(self, data):
        if not self._skip:
            self.out.append(data)


def _sentences(text: str):
    for block in text.split(BREAK):
        block = " ".join(block.split())
        for sentence in re.split(r'(?<=[.?!])\s+(?=[A-Z0-9$"])', block):
            if UNIVERSAL.search(sentence):
                yield sentence


def universal_sentences() -> dict[str, list[str]]:
    """Every sentence with a universal word, and where it appears."""
    found: dict[str, list[str]] = {}
    for page in sorted(SITE.glob("*.html")):
        p = _Blocks()
        p.feed(page.read_text())
        for s in _sentences("".join(p.out)):
            found.setdefault(s, []).append(page.name)
    readme = re.sub(r"```.*?```", " ", (ROOT / "README.md").read_text(), flags=re.S)   # commands are not prose
    for s in _sentences(re.sub(r"[`*>|]", " ", readme).replace("\n\n", BREAK)):
        found.setdefault(" ".join(s.split()), []).append("README.md")
    return found


# ---------- the checks ----------

def _metrics() -> dict:
    return json.loads((OUTPUTS / "metrics.json").read_text())


def _csv(name: str) -> pd.DataFrame:
    return pd.read_csv(OUTPUTS / name)


def all_entry_data_is_synthetic():
    """Every raw entry table in the warehouse is loaded from the generator's folder and nowhere else."""
    build = (ROOT / "src" / "warehouse" / "build.py").read_text()
    raw = [ln for ln in build.splitlines() if "TABLE raw." in ln]
    assert raw and all("SYNTH" in ln for ln in raw), raw


def every_list_is_a_download():
    for page in SITE.glob("*.html"):
        html = page.read_text()
        assert "<code>outputs/" not in html, page.name                        # a list is linked, never only named
    for name in ("calendar.html", "corrections.html", "drawback.html", "section122.html", "ieepa.html", "tariffs-2026.html"):
        hrefs = re.findall(r'<a class="dl" href="([^"]+)" download>', (SITE / name).read_text())
        assert hrefs and all((SITE / h).is_file() for h in hrefs), name


def directions_are_never_added():
    for f in ("report.py", "metrics.py"):
        assert not re.search(r"\.abs\(\)\s*\.sum\(\)", (ROOT / "src" / "deliver" / f).read_text()), f
    cal = _csv("filing_calendar.csv")
    k = _metrics()["analytics"]["calendar"]["due_30d"]["amount"]
    w = cal[cal.days_left.between(0, 30)]
    assert all(abs(k[d] - w[w.direction == d].amount.sum()) < 0.05 for d in k)


def every_sql_file_is_transpiled():
    duck = {p.relative_to(ROOT / "sql" / "duckdb").as_posix() for p in (ROOT / "sql" / "duckdb").rglob("*.sql")}
    tsql = {p.relative_to(ROOT / "sql" / "tsql").as_posix() for p in (ROOT / "sql" / "tsql").rglob("*.sql")}
    assert duck and duck == tsql, duck ^ tsql


def section_232_starts_where_the_page_says():
    cfg = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())["section_232"]
    assert cfg["modeled_from"] == "2026-02-24" and cfg["metals"]["effective_date"] == "2026-04-06"
    by = _csv("duty_by_program_month.csv")
    assert by[(by.duty_program == "SECTION_232_AUTO_PARTS") & (by.duty > 0)].entry_month.min() >= "2026-02"
    assert by[(by.duty_program == "SECTION_232_METALS") & (by.duty > 0)].entry_month.min() >= "2026-04"


def every_rule_names_its_source():
    def nodes(node):
        if isinstance(node, dict):
            yield node
            for v in node.values():
                yield from nodes(v)
        elif isinstance(node, list):
            for v in node:
                yield from nodes(v)
    for name in ("refund_rules", "tariff_stack", "correction_rules", "drawback_rules", "s122_rules"):
        rules = [n for n in nodes(yaml.safe_load((CONFIG / f"{name}.yaml").read_text())) if "confidence" in n]
        assert len(rules) >= 5, name
        for n in rules:
            assert any(k.endswith("source_url") and str(n[k]).startswith("https://") for k in n), (name, n)


def every_entry_is_routed_and_ranked():
    t, a = _csv("refund_triage_entries.csv"), _csv("refund_action_list.csv")
    assert t.route.notna().all() and t.state.notna().all()
    assert set(a.entry_number) == set(t.entry_number) and list(a["rank"]) == list(range(1, len(a) + 1))


def inputs_are_read_where_the_flow_says():
    run = (ROOT / "src" / "analytics" / "run.py").read_text()

    def readers(name: str) -> set[str]:
        lines = [ln for ln in run.splitlines() if re.search(rf"[(,] *{name}\b", ln)]
        return {m for ln in lines for m in re.findall(r"\b(\w+)\.\w+\(", ln)} & {
            "refund_triage", "corrections", "drawback", "s122_calendar", "fta", "scenario"}
    assert readers("exports") == {"drawback"}                                 # export records: drawback only
    assert readers("entries") >= {"refund_triage", "corrections", "s122_calendar"} and "drawback" in readers("lines")
    for module in ("refund_triage", "corrections", "drawback", "s122_calendar"):      # published rules: every page
        assert "CONFIG" in (ROOT / "src" / "analytics" / f"{module}.py").read_text(), module


def errors_are_flagged_never_fixed():
    """Nothing after the warehouse build changes a filed value: no UPDATE or DELETE, and analytics only add tables."""
    for folder in ("30_validation", "35_triage", "40_analytics"):
        for f in (ROOT / "sql" / "duckdb" / folder).glob("*.sql"):
            assert not re.search(r"\b(UPDATE|DELETE)\b", f.read_text(), flags=re.I), f.name
    run = (ROOT / "src" / "analytics" / "run.py").read_text()
    saved = re.findall(r'_save\(con, [^"]+"(\w+)"', run)
    assert saved and not [t for t in saved if t.startswith(("fct_", "dim_", "stg_"))]
    assert not re.search(r"\b(UPDATE|DELETE FROM)\b", run)


def none_of_the_disputed_duty_has_liquidated():
    assert _metrics()["analytics"]["s122"]["liquidated_in_dispute_entries"] == 0


def duty_outside_the_dates_is_on_the_corrections_list():
    s, c = _csv("s122_calendar.csv"), _csv("correction_candidates.csv")
    outside = set(s[~s.in_dispute].entry_number)
    assert outside and outside <= set(c[c.check_id.str.startswith("V12_")].entry_number)


def ieepa_entries_in_dispute_are_all_on_review():
    s, t = _csv("s122_calendar.csv"), _csv("refund_triage_entries.csv")
    both = set(s[s.in_dispute & s.ieepa_refund_pending & s.liquidation_date.isna()].entry_number)
    assert both and set(t[t.entry_number.isin(both)].route) == {"Review filing first"}


def stacking_errors_are_all_on_the_corrections_list():
    c, a = _csv("correction_candidates.csv"), _csv("correction_action_list.csv")
    key = ["entry_number", "line_number", "check_id"]
    stack = c[c.check_id.str.contains("V1[1-4]_") & (c.tool != "CLOSED")]
    assert len(stack.merge(a[key], on=key)) == len(stack) > 0


def tariffs_cover_every_country():
    cfg = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    s122 = next(p for p in cfg["programs"] if p["id"] == "SECTION_122")
    assert s122["duty"]["countries"] == "ALL" and cfg["section_232"]["auto_parts"]["duty"]["countries"] == "ALL"
    assert all("countries" not in g for g in cfg["section_232"]["metals"]["groups"].values())  # no country limit


def no_line_under_both_methods_and_no_unit_twice():
    d = _csv("drawback_matches.csv")
    assert (d.groupby(["entry_number", "line_number"]).method.nunique() == 1).all()
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    lines = con.execute("SELECT entry_number, line_number, quantity FROM marts.fct_entry_line").df()
    exports = con.execute("SELECT export_id, quantity FROM staging.stg_exports").df()
    con.close()
    used = d.groupby(["entry_number", "line_number"], as_index=False).designated_qty.sum().merge(lines)
    assert (used.designated_qty <= used.quantity + 1e-6).all()
    shipped = d.groupby("export_id", as_index=False).designated_qty.sum().merge(exports)
    assert (shipped.designated_qty <= shipped.quantity + 1e-6).all()


def the_proof_gap_file_holds_every_gap():
    gaps = _csv("drawback_proof_gaps.csv")
    assert len(gaps) == sum(g["designations"] for g in _metrics()["analytics"]["drawback"]["gaps"])


def the_corrections_chart_draws_every_dated_correction():
    from deliver.report import CORRECTIONS_CHART_DAYS, corrections_by_month
    c = _csv("correction_candidates.csv")
    d = c[(c.tool != "CLOSED") & c.days_remaining.between(0, CORRECTIONS_CHART_DAYS)]
    g = corrections_by_month(c)
    assert abs(g.recover.sum() - d.duty_impact.clip(lower=0).sum()) < 0.01


def source(path: str, words: str):
    """The rule is stated in a file of fetched sources or rules; the test checks the words are still there."""
    def check():
        assert words.lower() in " ".join((ROOT / path).read_text().lower().split()), (path, words)
    check.__doc__ = f"{path}: {words!r}"
    return check


def label(reason: str):
    """The word is a name or a value, not a claim about the data."""
    assert reason
    return lambda: None


# ---------- the register ----------
# phrase (must hold the universal word) -> proof. Longer phrases are matched first.
CLAIMS = {
    "All entry-level data is synthetic": all_entry_data_is_synthetic,
    "Every list on a page is a CSV download": every_list_is_a_download,
    "Every list can be downloaded": every_list_is_a_download,
    "Download every proof gap": the_proof_gap_file_holds_every_gap,
    "never added together": directions_are_never_added,
    "Every SQL file is transpiled": every_sql_file_is_transpiled,
    "Section 232 is modeled only from": section_232_starts_where_the_page_says,
    "Section 232 is counted only from": section_232_starts_where_the_page_says,
    "Every rule names its source": every_rule_names_its_source,
    "sources for every rule": every_rule_names_its_source,
    "Every entry sorted into its refund route": every_entry_is_routed_and_ranked,
    "every page": inputs_are_read_where_the_flow_says,
    "drawback only": inputs_are_read_where_the_flow_says,
    "never silently fixed": errors_are_flagged_never_fixed,
    "none of it has liquidated yet": none_of_the_disputed_duty_has_liquidated,
    "never owed, and the correction router already lists it": duty_outside_the_dates_is_on_the_corrections_list,
    'All of them are on the "Review filing first" route': ieepa_entries_in_dispute_are_all_on_review,
    "Every one of them is on the corrections list": stacking_errors_are_all_on_the_corrections_list,
    "Products of every country": tariffs_cover_every_country,
    "from every country": tariffs_cover_every_country,
    "never used under both methods": no_line_under_both_methods_and_no_unit_twice,
    "for every correction that can still be filed": the_corrections_chart_draws_every_dated_correction,
    # rules, as the fetched sources state them
    "can be corrected only inside set windows": source("docs/_sources/corrections.md", "300 days"),
    "only helps before CBP opens a formal investigation": source("docs/_sources/corrections.md", "formal investigation"),
    "never a PSC": source("docs/_sources/corrections.md", "cannot be changed by PSC"),
    "(all receipts and withdrawals)": source("config/drawback_rules.yaml", "all receipts and withdrawals"),
    "works prospectively only": source("config/drawback_rules.yaml", "prospectively only"),
    "only once unless good cause": source("config/drawback_rules.yaml", "only once unless good cause"),
    "manufacturing claims only": source("config/tariff_stack.yaml", "manufacturing drawback only"),
    "three importers only": source("docs/_sources/s122.md", "no universal injunction"),
    "Basic Fun only": source("docs/_sources/s122.md", "no universal injunction"),
    "only to importers that sued": source("docs/_sources/s122.md", "no universal injunction"),
    "every other importer has no refund process yet": source("docs/_sources/s122.md", "Not found on 2026-12-21"),
    "none found": source("docs/_sources/s122.md", "Not found on 2026-12-21"),
    # words that are names or values, not claims
    "make all": label("the name of the build command"),
    "can explain every part": label("the author's statement about his own work, not about the data"),
    "every entry is treated as paid": label("a stated simplification of the model, in the limitations"),
    "over 90, none)": label("'none' names the group of corrections with no filing date"),
    "over 90, none yet)": label("'none yet' names the group of entries with no deadline"),
}
EXACT = {"none": label("a table cell: this tool has no deadline"),
         "none yet": label("a table cell: no deadline yet")}


def test_every_universal_statement_is_registered():
    """A sentence with a universal word needs a check, a source or a written reason; otherwise reword it."""
    phrases = sorted(CLAIMS, key=len, reverse=True)
    unregistered = []
    for sentence, where in universal_sentences().items():
        if sentence in EXACT:
            continue
        rest = sentence
        for phrase in phrases:
            rest = re.sub(re.escape(phrase), " ", rest, flags=re.I)
        if UNIVERSAL.search(rest):
            unregistered.append((sorted(set(where)), sentence))
    assert not unregistered, "\n".join(f"{w}: {s}" for w, s in unregistered)


def test_every_registered_claim_is_still_made_and_still_true():
    """Each proof runs. A register entry nobody says any more is removed, so the register stays the list of claims."""
    said = " ".join(universal_sentences())
    for phrase, proof in CLAIMS.items():
        assert phrase.lower() in said.lower(), f"no page says this any more: {phrase!r}"
        assert UNIVERSAL.search(phrase), phrase
        proof()
    for proof in EXACT.values():
        proof()


def test_the_test_bites():
    """An unregistered universal sentence is caught, and a softened one is not."""
    assert UNIVERSAL.search("Every rule lives in one file.") and not UNIVERSAL.search("The rules live in five files.")
    assert not UNIVERSAL.search("capped at 15% all-in for the EU")
    assert list(_sentences("One thing. Only this is flagged. Nothing here."))[0] == "Only this is flagged."
    # the two false statements this review found would both fail: the README sentence is not in the register,
    stale = "Every rule lives in config/refund_rules.yaml with its source."
    rest = stale
    for phrase in sorted(CLAIMS, key=len, reverse=True):
        rest = re.sub(re.escape(phrase), " ", rest, flags=re.I)
    assert UNIVERSAL.search(rest)
    # and "every one of them is on the corrections list" was false while the list held its first 1,000 rows
    c, a = _csv("correction_candidates.csv"), _csv("correction_action_list.csv").head(1000)
    key = ["entry_number", "line_number", "check_id"]
    stack = c[c.check_id.str.contains("V1[1-4]_") & (c.tool != "CLOSED")]
    assert len(stack.merge(a[key], on=key)) < len(stack)
