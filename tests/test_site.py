"""Static site (site/): the report pages with web links and list downloads, ready for Cloudflare Pages."""
import json
import re
from html.parser import HTMLParser

import pytest

from common.paths import OUTPUTS, ROOT
from deliver.report import MENU_ITEM, NAV, QUESTIONS, SITE_SENTENCE, SITE_TITLE, STEPS, TOPICS
from deliver.site import DATA_DIR, PAGES, downloads, load_site, template_values, to_site

SITE = ROOT / "site"
# page -> (key of its question, key of its headline sentence, ids that follow the headline in order)
TOPIC_PAGES = {"corrections.html": ("corrections", "corr_headline_short", ["kpis", "headline-detail", "actions"]),
               "drawback.html": ("drawback", "dbk_headline_sentence", ["kpis", "ledger"]),
               "section122.html": ("s122", "s122_headline_sentence", ["status-short", "kpis", "actions"]),
               "ieepa.html": ("ieepa", "headline_sentence", ["kpis", "actions"]),
               "tariffs-2026.html": ("tariffs", "stack_headline_short",
                                     ["programs", "headline-detail", "program-table", "filing-errors"])}


class _Text(HTMLParser):
    """Visible text, element ids in document order, and the menu links."""
    def __init__(self):
        super().__init__()
        self.text, self.ids, self.nav, self._skip, self._in_nav = [], [], [], 0, False

    def handle_starttag(self, tag, attrs):
        self._skip += tag in ("script", "style")
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "nav":
            self._in_nav = True
        elif tag == "a" and self._in_nav:
            self.nav.append([a.get("href"), "", a.get("aria-current")])

    def handle_endtag(self, tag):
        self._skip -= tag in ("script", "style")
        if tag == "nav":
            self._in_nav = False

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)
            if self._in_nav and self.nav:
                self.nav[-1][1] += data


def parse(name: str) -> _Text:
    p = _Text()
    p.feed((SITE / name).read_text())
    return p


def visible(name: str) -> str:
    return " ".join(" ".join(parse(name).text).split())


def metrics() -> dict:
    return json.loads((OUTPUTS / "metrics.json").read_text())["text"]


@pytest.mark.parametrize("name", sorted(PAGES.values()))
def test_site_page(name):
    html = (SITE / name).read_text()
    text = visible(name)
    m = metrics()
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html  # phone layout
    assert "All entry-level data is synthetic" in text
    # numbers come from the outputs: each page carries its own headline sentence
    if name == "index.html":
        assert SITE_TITLE in text and SITE_SENTENCE in text
    elif name == "corrections.html":
        assert m["corr_headline_short"] in text and m["corr_headline_detail"] in text and m["corr_overpaid"] in text
    elif name == "drawback.html":
        assert m["dbk_headline_sentence"] in text and m["dbk_needs_records"] in text
    elif name == "section122.html":
        assert m["s122_headline_sentence"] in text and m["s122_status_note"] in text
    elif name == "tariffs-2026.html":
        assert m["stack_headline_short"] in text and m["stack_breakdown_sentence"] in text
    else:
        assert m["headline_sentence"] in text and m["rules_as_of_note"] in text
    assert "../" not in html, "a repo-relative link would be broken on the web host"
    repo = load_site()["repo_url"]
    if repo:
        assert f'href="{repo}"' in html, "every page links back to the code"
    for href in re.findall(r'href="([^"#]+)"', html):
        assert href.startswith("https://") or (SITE / href).is_file(), href


@pytest.mark.parametrize("name", sorted(PAGES.values()))
def test_same_menu_on_every_page_with_the_current_page_marked(name):
    repo = load_site()["repo_url"]
    site_name = {**PAGES, "../": repo}
    want = [[site_name[href], label] for label, href in NAV if site_name[href]]
    nav = parse(name).nav
    assert [[href, label] for href, label, _ in nav] == want
    assert [label for label in ("Home", "Corrections", "Drawback", "2026 tariffs", "IEEPA refunds", "Full report")
            if label not in [n[1] for n in nav]] == []
    # the Section 122 calendar sits under 2026 tariffs, so that item is the one marked while it is open
    src = next(s for s, dest in PAGES.items() if dest == name)
    assert [href for href, _, current in nav if current == "page"] == [PAGES[MENU_ITEM.get(src, src)]]
    assert "Section 122" not in [n[1] for n in nav]


def test_home_page_is_one_screen_of_four_cards():
    p, text, m = parse("index.html"), visible("index.html"), metrics()
    assert p.ids[:1] == ["report-header"]
    order = ["report-header", "lede", "synthetic", "cards", "card-corrections", "card-drawback", "card-tariffs",
             "card-ieepa", "how", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    author = load_site_author()
    assert (author in text) if author else ("byline" not in p.ids)
    html = (SITE / "index.html").read_text()
    for t in TOPICS:  # each card: a link to its page, the question, one number from the outputs, one line
        assert f'id="card-{t["key"]}" href="{PAGES[t["file"]]}"' in html
        for part in (t["title"], t["question"], m[t["value"]], t["label"], t["inside"]):
            assert part in text, part
    for head, line in STEPS:
        assert head in text and line in text
    assert [m[t["value"]] for t in TOPICS] == [m["corr_due30_lines"], m["drawback"], m["stack_2026_total"],
                                                m["ieepa_total"]]
    # no other figures: the four card numbers are the only ones; the other digits are the year in "2026 tariffs"
    # and the "30 days" and "Section 122" of the card text
    rest = text
    for t in TOPICS:
        assert rest.count(m[t["value"]]) == 1, t["key"]
        rest = rest.replace(m[t["value"]], "")
    assert "$" not in rest and set(re.findall(r"\d[\d.,]*", rest)) == {"2026", "30", "122"}
    assert "\u2014" not in text and "\u2013" not in text
    assert 'href="full_report.html"' in html and "/blob/main/SOURCES.md" in html or not load_site()["repo_url"]


def load_site_author() -> str:
    import yaml
    return str((yaml.safe_load((ROOT / "config" / "site.yaml").read_text()) or {}).get("author_name") or "").strip()


@pytest.mark.parametrize("name", sorted(TOPIC_PAGES))
def test_topic_page_opens_with_its_question_then_headline_then_its_list(name):
    p, text = parse(name), visible(name)
    key, headline, after = TOPIC_PAGES[name]
    top = ["report-header", "question", "headline", *after]
    main_ids = [i for i in p.ids if not i.endswith("-chart-1")]
    assert main_ids[:len(top)] == top, main_ids[:len(top) + 1]
    head = text[:text.index(metrics()[headline])]
    assert head.rstrip().endswith(QUESTIONS[key])  # the question is the last thing before the headline


def test_headlines_are_one_sentence_of_two_lines_at_most():
    """Corrections and 2026 tariffs: the headline is one sentence short enough for two lines at full width, and the
    detail it used to carry is still on the page."""
    m = metrics()
    for key in ("corr_headline_short", "stack_headline_short"):
        s = m[key]
        assert s.endswith(".") and ". " not in s and len(s) <= 170, (key, len(s))
    assert m["corr_headline_sentence"] == f"{m['corr_headline_short']} {m['corr_headline_detail']}"
    for part in ("s122_total", "s301fl_total", "s301br_total", "s232_auto_total", "s232_metals_total",
                 "stack_2026_total"):
        assert m[part] in m["stack_breakdown_sentence"], part
    for part in ("stack_2026_total", "stack_exceptions", "stack_duty_not_owed"):
        assert m[part] in m["stack_headline_short"], part
    # Section 232 was in force before IEEPA ended, so nothing on the site says the 2026 tariffs "replaced" IEEPA
    for page in PAGES.values():
        assert "replaced IEEPA" not in visible(page), page
    assert "replaced IEEPA" not in (ROOT / "README.md").read_text()


def test_section_122_page_says_where_the_ruling_stands_under_its_headline():
    text, m = visible("section122.html"), metrics()
    assert f"{m['s122_headline_sentence']} {m['s122_status_short']}" in text
    assert "appeal" in m["s122_status_short"] and "no refund process" in m["s122_status_short"]
    html = (SITE / "section122.html").read_text()
    assert '<a href="tariffs-2026.html">2026 tariffs</a>' in html  # the way back to its parent page
    assert 'id="s122-link" href="section122.html"' in (SITE / "tariffs-2026.html").read_text()


def test_ieepa_page_keeps_the_court_order_under_rules_as_of():
    p, text, m = parse("ieepa.html"), visible("ieepa.html"), metrics()
    assert p.ids.index("kpis") < p.ids.index("rules-as-of") < p.ids.index("rules-note")
    assert f"Rules as of {m['as_of']} {m['rules_as_of_note']}" in text
    for key in ("trust_sentence", "also_found_sentence", "stack_sentence", "corr_headline_sentence",
                "dbk_headline_sentence", "s122_headline_sentence", "no_deadline", "dq_flagged"):
        assert m[key] in text, key  # the old home page's content is kept


def test_every_list_is_a_working_download():
    files = downloads()
    names = list(files)
    assert sorted(f.name for f in (SITE / DATA_DIR).iterdir()) == names and len(names) >= 11
    for name, rel in files.items():
        assert (SITE / DATA_DIR / name).read_bytes() == (OUTPUTS / rel).read_bytes(), name
    linked = set()
    for page in PAGES.values():
        html = (SITE / page).read_text()
        assert "<code>outputs/" not in html, f"{page} names a list without linking it"
        for href, label in re.findall(r'<a class="dl" href="([^"]+)" download>([^<]+)</a>', html):
            assert href.startswith(f"{DATA_DIR}/") and (SITE / href).is_file() and label.endswith("(CSV)")
            linked.add(href.removeprefix(f"{DATA_DIR}/"))
    assert sorted(linked) == names
    for page in TOPIC_PAGES:  # every topic page offers its list
        assert 'class="dl"' in (SITE / page).read_text(), page


def test_capped_lists_say_so():
    """Two action lists hold the first rows by rank, not every row; the link text beside them says how many."""
    import pandas as pd
    m = metrics()
    refund = len(pd.read_csv(OUTPUTS / "refund_action_list.csv"))
    assert f"the first {refund:,} of {m['ieepa_entries']} entries" in visible("ieepa.html")
    corr = len(pd.read_csv(OUTPUTS / "correction_action_list.csv"))
    assert f"the first {corr:,} corrections" in visible("corrections.html")


def test_site_holds_only_the_pages():
    assert sorted(f.name for f in SITE.glob("*.html")) == sorted(PAGES.values())
    pages = "".join((SITE / n).read_text() for n in PAGES.values())
    for name in ("corrections_report.html", "drawback_report.html", "s122_report.html", "tariffs_2026_report.html",
                 "ieepa_refund_triage_report.html"):  # report file names do not leak
        assert name not in pages


def test_site_matches_reports_except_links():
    """The site is the generated report, not a second copy that could drift."""
    for src, dest in PAGES.items():
        assert (SITE / dest).read_text() == to_site((ROOT / "reports" / src).read_text(), load_site())


def test_headers_file_and_links_without_a_repo():
    assert (SITE / "_headers").read_text().startswith("/*\n  ")
    page = ('<nav class="nav" aria-label="Pages"><a href="index.html">Home</a><a href="../">Code</a></nav>'
            '<a href="../README.md">README</a> <a href="ieepa_refund_triage_report.html">IEEPA</a> '
            '<a class="dl" href="../outputs/refund_action_list.csv" download>List (CSV)</a>')
    bare = to_site(page, {"repo_url": "", "branch": "main"})
    assert '<a href="index.html">Home</a></nav>README <a href="ieepa.html">IEEPA</a>' in bare  # no repo: no code link
    assert 'href="data/refund_action_list.csv" download' in bare
    linked = to_site(page, {"repo_url": "https://example.org/r", "branch": "main"})
    assert 'href="https://example.org/r/blob/main/README.md"' in linked
    assert '<a href="https://example.org/r">Code</a>' in linked


def test_readme_site_line():
    line = template_values()["site_line"]
    assert line.startswith("**Live site:**") and line in (ROOT / "README.md").read_text()
