"""Static site (site/): the report pages with web links and list downloads, ready for Cloudflare Pages."""
import json
import re
from html import escape
from html.parser import HTMLParser

import pytest

from common.paths import OUTPUTS, ROOT
from deliver.report import (
    DESCRIPTIONS,
    FLOW_ALT,
    FLOW_INPUTS,
    FLOW_LINK,
    FLOW_STEPS,
    NAV,
    PAGE_JOBS,
    PARENT,
    QUESTIONS,
    SITE_SENTENCE,
    SITE_TITLE,
    TITLES,
    TOPICS,
)
from deliver.site import DATA_DIR, PAGES, downloads, load_site, template_values, to_site

SITE = ROOT / "site"
# page -> (key of its question, key of its headline sentence, ids that follow the headline in order)
TOPIC_PAGES = {"corrections.html": ("corrections", "corr_headline_short", ["kpis", "headline-detail", "actions"]),
               "drawback.html": ("drawback", "dbk_headline_short", ["kpis", "ledger"]),
               "section122.html": ("s122", "s122_headline_sentence", ["status-short", "kpis", "actions"]),
               "ieepa.html": ("ieepa", "headline_sentence", ["kpis", "actions"]),
               "calendar.html": ("calendar", "cal_headline_sentence", ["kpis", "by-importer"]),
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
        assert m["dbk_headline_short"] in text and m["dbk_needs_records"] in text
    elif name == "section122.html":
        assert m["s122_headline_sentence"] in text and m["s122_status_note"] in text
    elif name == "tariffs-2026.html":
        assert m["stack_headline_short"] in text and m["stack_breakdown_sentence"] in text
    elif name == "full_report.html":
        assert m["exceptions_total"] in text and m["pooled_recall"] in text and m["what_moved_sentence"] in text
    elif name == "calendar.html":
        assert m["cal_headline_sentence"] in text and m["cal_due30"] in text and m["cal_not_listed_sentence"] in text
    else:
        assert m["headline_sentence"] in text and m["rules_as_of_note"] in text
    assert "../" not in html, "a repo-relative link would be broken on the web host"
    repo = load_site()["repo_url"]
    if repo:
        assert f'href="{repo}"' in html, "every page links back to the code"
    email = load_site()["author_email"]
    for href in re.findall(r'href="([^"#]+)(?:#[^"]*)?"', html):  # a link with an anchor is checked by its page
        if href.startswith("mailto:"):  # the one address the owner chose, on the home page only
            assert email and href == f"mailto:{email}" and name == "index.html", href
        else:
            assert href.startswith("https://") or (SITE / href).is_file(), href


@pytest.mark.parametrize("src", sorted(PAGES))
def test_every_page_has_a_title_an_icon_and_a_link_preview(src):
    """A clear title, a description, the icon, and the tags a link preview reads; nothing in them is a figure."""
    from html import escape

    from deliver.report import FAVICON, ICON_PNG
    name, site = PAGES[src], load_site()
    html = (SITE / name).read_text()
    title, desc = TITLES[src], DESCRIPTIONS[src]
    assert f"<title>{escape(title)}</title>" in html and html.count("<title>") == 1
    assert title == SITE_TITLE if name == "index.html" else title.endswith(f": {SITE_TITLE}")
    assert len(set(TITLES.values())) == len(TITLES) == len(PAGES)
    assert f'<meta name="description" content="{escape(desc)}">' in html and 60 <= len(desc) <= 200
    assert f'<meta property="og:title" content="{escape(title)}">' in html
    assert f'<meta property="og:description" content="{escape(desc)}">' in html
    assert not re.search(r"\$\d|\d{3}", desc.replace("2026", "").replace("122", "")), desc
    assert f'<link rel="icon" href="{FAVICON}" type="image/svg+xml">' in html
    assert (SITE / FAVICON).read_text().startswith("<svg ") and (SITE / ICON_PNG).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert (SITE / ICON_PNG).read_bytes() == (ROOT / "reports" / ICON_PNG).read_bytes()
    if site["site_url"]:
        here = f"{site['site_url']}/" if name == "index.html" else f"{site['site_url']}/{name}"
        assert f'<meta property="og:url" content="{here}">' in html
        assert f'<meta property="og:image" content="{site["site_url"]}/{ICON_PNG}">' in html


@pytest.mark.parametrize("name", sorted(PAGES.values()))
def test_same_menu_on_every_page_with_the_current_page_marked(name):
    repo = load_site()["repo_url"]
    site_name = {**PAGES, "../": repo}
    want = [[site_name[href], label] for label, href in NAV if site_name[href]]
    nav = parse(name).nav
    assert [[href, label] for href, label, _ in nav] == want
    assert [n[1] for n in nav][:6] == ["Home", "Filing calendar", "Corrections", "Drawback", "2026 tariffs",
                                       "IEEPA refunds"]
    assert "Full report" not in [n[1] for n in nav]  # the evidence page is reached from the home footer
    # the Section 122 calendar sits under 2026 tariffs, so that item is the one marked while it is open
    src = next(s for s, dest in PAGES.items() if dest == name)
    marked = [href for href, _, current in nav if current == "page"]
    assert marked == [PAGES[PARENT.get(src, src)]]             # a page outside the menu marks its parent
    assert "Section 122" not in [n[1] for n in nav]


def test_home_page_is_one_screen_of_four_cards():
    p, text, m = parse("index.html"), visible("index.html"), metrics()
    assert p.ids[:1] == ["report-header"]
    order = ["report-header", "byline", "linkedin", "lede", "synthetic", "cards", "card-corrections",
             "card-drawback", "card-tariffs", "card-ieepa", "how", "report-footer"]
    if not load_site()["author_linkedin"]:
        order.remove("linkedin")
    assert [i for i in p.ids if i in order] == order
    author = load_site_author()
    assert (author in text) if author else ("byline" not in p.ids)
    html = (SITE / "index.html").read_text()
    for t in TOPICS:  # each card: a link to its page, the question, one number from the outputs, one line
        assert f'id="card-{t["key"]}" href="{PAGES[t["file"]]}"' in html
        for part in (t["title"], t["question"], m[t["value"]], t["label"], t["inside"]):
            assert part in text, part
    assert "How it works" in text
    site = load_site()
    if site["author_linkedin"]:
        assert f'<a id="linkedin" href="{site["author_linkedin"]}">LinkedIn</a>' in html
    assert (f'<a id="email" href="mailto:{site["author_email"]}">Email</a>' in html) == bool(site["author_email"])
    assert site["author_email"] not in text or not site["author_email"]  # the address is in the link, not the text
    assert [m[t["value"]] for t in TOPICS] == [m["corr_due30_lines"], m["drawback"], m["stack_2026_total"],
                                                m["ieepa_total"]]
    # no other figures: the four card numbers are the only ones; the other digits are the year in "2026 tariffs",
    # the "30 days" and "Section 122" of the card text, and the step numbers 1 and 2 of "How it works"
    rest = text
    for t in TOPICS:
        assert rest.count(m[t["value"]]) == 1, t["key"]
        rest = rest.replace(m[t["value"]], "")
    assert "$" not in rest and set(re.findall(r"\d[\d.,]*", rest)) == {"2026", "30", "122", "1", "2"}


def test_how_it_works_is_a_flow_of_four_boxes():
    """What goes in, two steps, what comes out: in that order, as real text, with nothing that repeats the cards."""
    p, text, html = parse("index.html"), visible("index.html"), (SITE / "index.html").read_text()
    order = ["cards", "how", "flow-in", "flow-check", "flow-rules", "flow-out", "report-footer"]
    assert [i for i in p.ids if i in order] == order
    flow = html[html.index('<section id="how">'):html.index("</section>", html.index('<section id="how">'))]
    assert flow.count('<li class="fbox"') == 4 and flow.count("<ol") == 1       # an ordered list of four boxes
    assert f'aria-label="{escape(FLOW_ALT)}"' in flow
    assert flow.count('<svg class="farrow" aria-hidden="true"') == 3              # arrows are decoration only
    heads = ["What goes in", "Check the filings", "Apply the rules", "What comes out"]
    assert re.findall(r"<h3>(?:<span[^>]*>\d</span>)?([^<]+)</h3>", flow) == heads
    assert re.findall(r"<dt>([^<]+)</dt><dd>([^<]+)</dd>", flow) == FLOW_INPUTS
    for _, _, head, sentence in FLOW_STEPS:
        assert head in text and sentence in text
    # one link only, on the words that name the filing calendar: the four cards are not linked a second time
    assert re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', flow) == [("calendar.html", FLOW_LINK)]
    assert f'one <a href="calendar.html">{FLOW_LINK}</a> across them' in flow
    for t in TOPICS:
        assert t["title"] not in flow, t["title"]                                # the card names are not repeated
    assert "One entry, start to finish" not in text and "CR5-0102680-0" not in text   # the example is gone
    assert "\u2014" not in flow and "\u2013" not in flow
    css = html[html.index("<style>"):html.index("</style>")]
    assert "animation" not in css and "transition" not in css


def test_how_it_works_says_only_what_the_code_does():
    """The claims in the flow that can be checked: which steps read which inputs, and that every rule is sourced."""
    import yaml
    run = (ROOT / "src" / "analytics" / "run.py").read_text()

    def readers(name: str) -> set[str]:  # analytics modules called on a line that hands them this input
        lines = [ln for ln in run.splitlines() if re.search(rf"[(,] *{name}\b", ln)]
        return {m for ln in lines for m in re.findall(r"\b(\w+)\.\w+\(", ln)} & {
            "refund_triage", "corrections", "drawback", "s122_calendar", "fta", "scenario"}

    assert readers("exports") == {"drawback"}                                    # export records: drawback only
    assert readers("parts") <= {"corrections", "fta"} and readers("invoices") == {"corrections"}
    checks = "".join(f.read_text() for f in sorted((ROOT / "sql" / "duckdb" / "30_validation").glob("*.sql")))
    assert "dim_part" in checks and "stg_invoices" in checks and "stg_exports" not in checks  # to check the filings

    def nodes(node):
        if isinstance(node, dict):
            yield node
            for v in node.values():
                yield from nodes(v)
        elif isinstance(node, list):
            for v in node:
                yield from nodes(v)

    for name in ("refund_rules", "tariff_stack", "correction_rules", "drawback_rules", "s122_rules"):
        rules = [n for n in nodes(yaml.safe_load((ROOT / "config" / f"{name}.yaml").read_text())) if "confidence" in n]
        assert len(rules) >= 5, name
        for n in rules:                                                          # every rule names its source
            assert any(k.endswith("source_url") and str(n[k]).startswith("https://") for k in n), (name, n)


def test_home_page_has_no_dashes_and_links_out():
    text, html = visible("index.html"), (SITE / "index.html").read_text()
    assert "\u2014" not in text and "\u2013" not in text
    assert 'href="full_report.html"' in html and "/blob/main/SOURCES.md" in html or not load_site()["repo_url"]


def test_home_page_ends_with_three_links_and_the_disclaimer_on_its_own_line():
    """Nothing the menu already offers is repeated at the bottom of the home page."""
    html = (SITE / "index.html").read_text()
    row = re.search(r'<div class="links" id="more-links">(.*?)</div>', html, re.S).group(1)
    labels = [" ".join(t.split()) for t in re.findall(r"<a [^>]*>(.*?)</a>", row, re.S)]
    wanted = ["Section 122 refund deadlines", "Full report", "Sources"]
    assert labels == (wanted if load_site()["repo_url"] else wanted[:2])        # in this order, and nothing else
    assert "Not legal advice" not in row                                         # the disclaimer is not in the row
    after = html[html.index(row) + len(row):]
    assert re.match(r'</div>\s*<p class="fine" id="disclaimer">Not legal advice\. Not affiliated with any firm\.</p>',
                    after)                                                       # its own line, right under the row
    css = html[html.index("<style>"):html.index("</style>")]
    assert re.search(r"\.fine \{ font-size: 11px; color: var\(--ink3\)", css)   # smaller than the links, and gray
    menu = [label for _, label, _ in parse("index.html").nav]
    assert "Filing calendar" in menu and "Code" in menu


def load_site_author() -> str:
    import yaml
    return str((yaml.safe_load((ROOT / "config" / "site.yaml").read_text()) or {}).get("author_name") or "").strip()


@pytest.mark.parametrize("name", sorted(TOPIC_PAGES))
def test_topic_page_opens_with_its_question_then_headline_then_its_list(name):
    p, text = parse(name), visible(name)
    key, headline, after = TOPIC_PAGES[name]
    top = ["report-header", "question", "headline", *after]
    main_ids = [i for i in p.ids if not i.endswith("-chart-1") and i != "trail"]   # the trail sits above the heading
    assert main_ids[:len(top)] == top, main_ids[:len(top) + 1]
    head = text[:text.index(metrics()[headline])]
    assert head.rstrip().endswith(QUESTIONS[key])  # the question is the last thing before the headline


def test_headlines_are_one_sentence_of_two_lines_at_most():
    """Corrections and 2026 tariffs: the headline is one sentence short enough for two lines at full width, and the
    detail it used to carry is still on the page."""
    m = metrics()
    for key in ("corr_headline_short", "stack_headline_short", "headline_sentence", "dbk_headline_short"):
        s = m[key]
        assert s.endswith(".") and ". " not in s and len(s) <= 170, (key, len(s))
    assert m["corr_headline_sentence"] == f"{m['corr_headline_short']} {m['corr_headline_detail']}"
    for part in ("s122_total", "s301fl_total", "s301br_total", "s232_auto_total", "s232_metals_total",
                 "stack_2026_total"):
        assert m[part] in m["stack_breakdown_sentence"], part
    for part in ("stack_2026_total", "stack_exceptions", "stack_not_owed", "stack_owed"):
        assert m[part] in m["stack_headline_short"], part
    # Section 232 was in force before IEEPA ended, so nothing on the site says the 2026 tariffs "replaced" IEEPA
    for page in PAGES.values():
        assert "replaced IEEPA" not in visible(page), page
    assert "replaced IEEPA" not in (ROOT / "README.md").read_text()


def _words(html: str) -> int:
    html = re.sub(r"<(script|style|svg|nav)\b.*?</\1>", " ", html, flags=re.S)
    return len(re.sub(r"<[^>]+>", " ", html).split())


@pytest.mark.parametrize("src", sorted(PAGES))
def test_each_page_does_its_one_job_within_its_budget(src):
    """PAGE_JOBS says who a page is for, what they know after 30 seconds and what they do next. The page must
    put that next action early, say little before its first list, and stay inside its length."""
    job, name = PAGE_JOBS[src], PAGES[src]
    assert set(job) == {"reader", "knows", "does", "next", "lead_words", "words"} and all(job.values())
    html = (SITE / name).read_text()
    body = html[html.index("</nav>"):]
    assert body.count('id="headline"') == (0 if name in ("index.html", "full_report.html") else 1)
    if name != "index.html":
        assert body.count('id="question"') == 1                                  # every page opens with its question
    first = min(i for i in (body.find("<table"), body.find('class="cards"')) if i >= 0)
    assert _words(body[:first]) <= job["lead_words"], (name, _words(body[:first]))
    assert _words(body) <= job["words"], (name, _words(body))
    # the next action is a link or a download before the page's second section, or in the menu
    nxt = job["next"]
    for report, site_name in PAGES.items():                                     # a link to a page, by its site name
        nxt = nxt.replace(f'href="{report}"', f'href="{site_name}"')
    sections = [m.start() for m in re.finditer(r"<section", body)]
    early = body[:sections[2]] if len(sections) > 2 else body
    assert nxt in early or nxt in html[:html.index("</nav>")], (name, nxt)


def test_a_headline_is_rendered_on_its_own_page_only():
    """The sentence that leads one page is not repeated on another: each page keeps to its own job."""
    m = metrics()
    own = {"ieepa.html": "headline_sentence", "corrections.html": "corr_headline_short",
           "drawback.html": "dbk_headline_short", "section122.html": "s122_headline_sentence",
           "tariffs-2026.html": "stack_headline_short", "calendar.html": "cal_headline_sentence"}
    for page, key in own.items():
        assert m[key] in visible(page), page
        for other in PAGES.values():
            if other != page:
                assert m[key] not in visible(other), (key, other)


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
    for key in ("trust_sentence", "no_deadline", "ieepa_step", "ieepa_ready"):
        assert m[key] in text, key


def test_every_list_is_a_working_download():
    files = downloads()
    names = list(files)
    assert sorted(f.name for f in (SITE / DATA_DIR).iterdir()) == names and len(names) >= 15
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


def test_pages_say_how_many_rows_a_download_holds():
    """No "first N" lists: each list page names the whole row count of the file it offers."""
    import pandas as pd
    refund = len(pd.read_csv(OUTPUTS / "refund_action_list.csv"))
    assert f"one row per entry ({refund:,} rows)" in visible("ieepa.html")
    corr = len(pd.read_csv(OUTPUTS / "correction_action_list.csv"))
    assert f"({corr:,} rows)" in visible("corrections.html")
    cal = len(pd.read_csv(OUTPUTS / "filing_calendar.csv"))
    assert f"({cal:,} rows" in visible("calendar.html")
    for page in PAGES.values():
        assert not re.search(r"the first [\d,]+ (of|corrections|entries)", visible(page)), page


def test_site_holds_only_the_pages():
    assert sorted(f.name for f in SITE.glob("*.html")) == sorted([*PAGES.values(), "404.html"])
    pages = "".join((SITE / n).read_text() for n in PAGES.values())
    for name in ("corrections_report.html", "drawback_report.html", "s122_report.html", "tariffs_2026_report.html",
                 "calendar_report.html",
                 "ieepa_refund_triage_report.html"):  # report file names do not leak
        assert name not in pages


def test_site_matches_reports_except_links():
    """The site is the generated report, not a second copy that could drift."""
    for src, dest in PAGES.items():
        assert (SITE / dest).read_text() == to_site((ROOT / "reports" / src).read_text(), load_site(), dest)


def test_headers_file_and_links_without_a_repo():
    assert (SITE / "_headers").read_text().startswith("/*\n  ")
    page = ('<meta property="og:type" content="website">'
            '<nav class="nav" aria-label="Pages"><a href="index.html">Home</a><a href="../">Code</a></nav>'
            '<a href="../README.md">README</a> <a href="ieepa_refund_triage_report.html">IEEPA</a> '
            '<a class="dl" href="../outputs/refund_action_list.csv" download>List (CSV)</a>')
    bare = to_site(page, {"repo_url": "", "branch": "main"})
    assert '<a href="index.html">Home</a></nav>README <a href="ieepa.html">IEEPA</a>' in bare  # no repo: no code link
    assert 'href="data/refund_action_list.csv" download' in bare
    linked = to_site(page, {"repo_url": "https://example.org/r", "branch": "main"})
    assert 'href="https://example.org/r/blob/main/README.md"' in linked
    assert '<a href="https://example.org/r">Code</a>' in linked and "og:url" not in linked + bare
    hosted = to_site(page, {"repo_url": "", "branch": "main", "site_url": "https://example.org"}, "ieepa.html")
    assert '<meta property="og:url" content="https://example.org/ieepa.html">' in hosted
    assert '<meta property="og:image" content="https://example.org/icon.png">' in hosted


def test_readme_site_line():
    line = template_values()["site_line"]
    assert line.startswith("**Live site:**") and line in (ROOT / "README.md").read_text()
