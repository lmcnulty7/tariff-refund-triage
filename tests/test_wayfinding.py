"""Naming, wayfinding and scannable tables, checked on every page of the site (DECISIONS.md D107).

Naming: one name per page in the menu, the home card, the heading, the browser title, the trail, the links and
the README; one spelling of the site name; sentence case in every other heading.
Wayfinding: every link resolves, anchor included; the menu marks one item on every page; a page outside the
menu shows the way back; no page is reachable only through the menu; a wrong address gets its own page; the
addresses already published keep working.
Tables: a number column never sits against the text column after it, and a divider appears only between named
groups of columns.

SITE_DIR points the tests at another copy of the site, which is how they were shown to fail on the site as it
stood before the audit.
"""
import os
import re
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import pytest
import yaml

from common.paths import CONFIG, OUTPUTS, ROOT
from deliver.metrics import usd
from deliver.report import MENU, PAGE_NAMES, PARENT, SITE_TITLE, TITLES, TOPICS
from deliver.site import NOT_FOUND, PAGES, PUBLISHED, load_site

SITE = Path(os.environ.get("SITE_DIR", ROOT / "site"))
SOURCE = {dest: src for src, dest in PAGES.items()}           # site file -> report file
ALL = sorted(PAGES.values())
DOWNLOADS = ["V11_S232_S301FL_STACKED.csv", "V12_S122_OUT_OF_WINDOW.csv", "V13_S301FL_CAP_IGNORED.csv",
             "V14_S301FL_MISSING.csv", "correction_action_list.csv", "drawback_matches.csv",
             "drawback_proof_gaps.csv", "filing_calendar.csv", "filing_calendar_imp_a.csv",
             "filing_calendar_imp_b.csv", "filing_calendar_imp_c.csv", "psc_requests_by_broker.csv",
             "refund_action_list.csv", "s122_action_list.csv", "s122_liquidating_30d.csv"]


def _html(name: str) -> str:
    return (SITE / name).read_text()


def _strip(fragment: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", fragment).replace("&gt;", ">").replace("&amp;", "&").split())


def _nav(html: str) -> str:
    return re.search(r"<nav.*?</nav>", html, re.S).group(0)


def _body(html: str) -> str:
    return html[html.index("</nav>"):]


def _links(fragment: str) -> list[tuple[str, str]]:
    """(href, visible text) of every link to a page of the site in a piece of HTML."""
    out = []
    for href, text in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', fragment, re.S):
        if not href.startswith(("http", "mailto:", "data/", "#")):
            out.append((href, _strip(text)))
    return out


def name_of(site_file: str) -> str:
    return PAGE_NAMES[SOURCE[site_file]]


# ---------- naming ----------

@pytest.mark.parametrize("page", ALL)
def test_one_name_per_page(page):
    """The heading, the browser title, the menu item, the home card and the trail all use the page's one name."""
    html, src, name = _html(page), SOURCE[page], name_of(page)
    heading = _strip(re.search(r"<h1>(.*?)</h1>", html, re.S).group(1))
    assert heading == (SITE_TITLE if page == "index.html" else name)
    assert re.search(r"<title>(.*?)</title>", html).group(1) == TITLES[src]
    assert TITLES[src] == (SITE_TITLE if page == "index.html" else f"{name}: {SITE_TITLE}")
    labels = dict(re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', _nav(html)))
    assert (labels.get(page) == name) if src in MENU else (page not in labels)
    card = next((t for t in TOPICS if t["file"] == src), None)
    if card:
        home = _html("index.html")
        assert re.search(rf'<a class="qcard" id="card-{card["key"]}" href="{page}">\s*<h2>{re.escape(name)}</h2>', home)


@pytest.mark.parametrize("page", ALL)
def test_a_link_to_a_page_carries_its_name(page):
    """Wherever a page links to another, the words of the link include that page's name."""
    for href, text in _links(_body(_html(page))):
        target = href.split("#")[0]
        assert target in SOURCE, (page, href)
        wanted = name_of(target)
        assert wanted.lower() in text.lower(), f"{page}: the link '{text}' goes to {target} ({wanted})"


def test_the_site_name_is_written_one_way():
    assert SITE_TITLE == "Trade Duty Recovery Workbench"
    readme = (ROOT / "README.md").read_text()
    assert readme.splitlines()[0] == f"# {SITE_TITLE}"
    for text in [readme, *(_html(p) for p in [*ALL, NOT_FOUND])]:
        assert SITE_TITLE.lower() not in text.replace(SITE_TITLE, "").lower()     # no second spelling
    for page in [*ALL, NOT_FOUND]:
        html = _html(page)
        assert re.search(r"<title>(.*?)</title>", html).group(1).endswith(SITE_TITLE)
        assert f'<meta property="og:site_name" content="{SITE_TITLE}">' in html


def test_the_readme_uses_the_page_names():
    readme = (ROOT / "README.md").read_text()
    site = load_site()
    for src, dest in PAGES.items():
        if dest == "index.html":
            continue
        where = f"{site['site_url']}/{dest}" if site["site_url"] else f"reports/{src}"
        assert f"[{PAGE_NAMES[src]}]({where})" in readme, PAGE_NAMES[src]
    for old in ("corrections due", "Section 122 calendar", "Section 122 refund calendar", "Duty drawback",
                "IEEPA tariff refund triage"):
        assert old.lower() not in readme.lower(), old


# proper names and abbreviations that keep their capital inside a heading in sentence case
PROPER = {"IEEPA", "CAPE", "CBP", "USMCA", "PSC", "PSCs", "CSV", "HTS", "Section", "China", "Brazil", "Canada",
          "Mexico", "Harborline", "Home", "Goods", "Northbridge", "Auto", "Components", "Cedar", "Ridge",
          "Outfitters", "Fentanyl", "January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December", "Rules"}


class _Heads(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self._tag, self._buf = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "th"):
            self._tag, self._buf = tag, []

    def handle_endtag(self, tag):
        if tag == self._tag:
            self.found.append((tag, " ".join("".join(self._buf).split())))
            self._tag = None

    def handle_data(self, data):
        if self._tag:
            self._buf.append(data)


@pytest.mark.parametrize("page", [*ALL, NOT_FOUND])
def test_headings_are_in_sentence_case(page):
    """Only the site name is in title case. Every other heading and column header starts with a capital (or a
    figure) and capitalises nothing else but proper names, abbreviations and the word after a colon or a quote."""
    p = _Heads()
    p.feed(_body(_html(page)))
    for tag, text in p.found:
        if not text or text == SITE_TITLE:
            continue
        words = text.split()
        assert not words[0][:1].islower(), (page, text)
        for prev, word in zip(words, words[1:], strict=False):
            bare = word.strip('".,:;()?')
            if not bare[:1].isupper() or bare in PROPER or bare.isupper() or re.search(r"\d", bare):
                continue
            assert prev.endswith((":", ";", ".", "?")) or word.startswith('"'), f"{page} <{tag}>: '{word}' in '{text}'"


# ---------- wayfinding ----------

@pytest.mark.parametrize("page", [*ALL, NOT_FOUND])
def test_every_link_lands_on_something(page):
    """Each link on each page resolves to a file of the site, and each anchor to an id on that file."""
    html = _html(page)
    for href in re.findall(r'(?:href|src)="([^"]+)"', html):
        if href.startswith(("http", "mailto:", "data:")):
            continue
        target, _, anchor = href.partition("#")
        target = target.lstrip("/") or ("index.html" if href.startswith("/") else page)
        assert (SITE / target).is_file(), (page, href)
        if anchor:
            assert f'id="{anchor}"' in _html(target), (page, href)


@pytest.mark.parametrize("page", ALL)
def test_the_menu_shows_where_i_am(page):
    """Exactly one menu item is marked: the page itself, or its parent when the page is not in the menu."""
    src = SOURCE[page]
    marked = re.findall(r'<a href="([^"]+)" aria-current="page">', _nav(_html(page)))
    assert marked == [PAGES[PARENT.get(src, src)]], (page, marked)
    assert (src in MENU) != (src in PARENT)                     # every page is in the menu or under one that is


@pytest.mark.parametrize("page", ALL)
def test_a_page_outside_the_menu_shows_the_way_back(page):
    src, body = SOURCE[page], _body(_html(page))
    if src not in PARENT:
        assert 'class="trail"' not in body
        return
    parent = PAGES[PARENT[src]]
    trail = (f'<p class="trail" id="trail"><a href="{parent}">{name_of(parent)}</a> &gt; '
             f'<span aria-current="page">{name_of(page)}</span></p>')
    assert trail in body
    assert body.index(trail) < body.index("<h1>")              # it is the first thing on the page
    assert any(href.split("#")[0] == page for href, _ in _links(_body(_html(parent))))   # and the parent links down


def test_no_page_is_reachable_only_through_the_menu():
    inbound = {p: set() for p in ALL}
    for page in ALL:
        for href, _ in _links(_body(_html(page))):
            if href.split("#")[0] != page:
                inbound[href.split("#")[0]].add(page)
    assert not [p for p in ALL if p != "index.html" and not inbound[p]]
    home = {href.split("#")[0] for href, _ in _links(_body(_html("index.html")))}
    assert home == set(ALL) - {"index.html"}                    # the home page links to every other page
    calendar = {href.split("#")[0] for href, _ in _links(_body(_html("calendar.html")))}
    assert {"section122.html", "corrections.html", "ieepa.html", "drawback.html"} <= calendar


def test_a_wrong_address_gets_its_own_page():
    html = _html(NOT_FOUND)
    assert "<h1>Page not found</h1>" in html and '<meta name="robots" content="noindex">' in html
    labels = [label for _, label in re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', _nav(html))]
    assert labels[:len(MENU)] == [PAGE_NAMES[f] for f in MENU] and 'aria-current="page"' not in _nav(html)
    # it is served at any wrong address, at any depth, so nothing in it is relative to a folder
    for href in re.findall(r'(?:href|src)="([^"]+)"', html):
        assert href.startswith(("/", "https://")), href
    assert {href.lstrip("/") for href, _ in _links(_body(html))} == set(ALL)


def test_published_addresses_keep_working():
    """A page may change its name on screen, never its address."""
    assert set(PUBLISHED) <= set(PAGES.values())
    for name in PUBLISHED:
        assert (SITE / name).is_file(), name
    for name in DOWNLOADS:
        assert (SITE / "data" / name).is_file(), name
    assert (SITE / "favicon.svg").is_file() and (SITE / "icon.png").is_file()


# ---------- tables ----------

def _tables(html: str):
    for table in re.findall(r"<table.*?</table>", html, re.S):
        head = re.search(r"<thead>(.*?)</thead>", table, re.S).group(1)
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", head, re.S)
        cols = re.findall(r'<th class="([^"]*)"[^>]*>(.*?)</th>', rows[-1], re.S)
        groups = re.findall(r'<th class="(grp[^"]*)"[^>]*>(.*?)</th>', rows[0], re.S) if len(rows) > 1 else []
        yield [(c.split(), _strip(t)) for c, t in cols], [(c.split(), _strip(t)) for c, t in groups], table


@pytest.mark.parametrize("page", [*ALL, NOT_FOUND])
def test_columns_are_easy_to_tell_apart(page):
    """Spacing first: a text column that follows a right-aligned number carries the spacing mark. A divider sits
    only where a named group of columns starts after another one, never between ordinary columns."""
    for cols, groups, table in _tables(_html(page)):
        for (before, _), (after, label) in zip(cols, cols[1:], strict=False):
            if "num" in before and "num" not in after:
                assert "sp" in after, f"{page}: '{label}' sits against the number before it"
        divided = [label for cls, label in cols if "g" in cls]
        assert len(divided) == max(0, len(groups) - 1), (page, divided)        # one divider between two groups
        assert len(divided) < max(1, len(cols) - 1)
        first_row = re.search(r"<tbody>\s*<tr[^>]*>(.*?)</tr>", table, re.S)
        if first_row:                                                           # cells carry their column's marks
            cells = re.findall(r'<td[^>]*?class="([^"]*)"', first_row.group(1))
            if len(cells) == len(cols):
                assert [c.split() for c in cells] == [c for c, _ in cols], page


def test_the_filing_calendar_groups_its_columns():
    cols, groups, _ = next(_tables(_html("calendar.html")))
    assert [label for _, label in groups] == ["Filings", "Dollars"]
    assert [label for cls, label in cols if "g" in cls] == ["To recover"]
    assert [label for _, label in cols][2:8] == ["Corrections", "IEEPA refund claims", "Section 122 requests",
                                               "To recover", "Owed", "In dispute"]


# ---------- a statement that must match the rules ----------

def test_no_page_gives_ieepa_another_end_date():
    """IEEPA collection ended on the date in the rules file. Duty on later entries is a planted filing error and
    the page says so; no page reads it as a later end."""
    stack = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    ended = next(p for p in stack["programs"] if p["id"] == "IEEPA")["window"]["end"]
    allowed = {ended, str(date.fromisoformat(ended) + timedelta(days=1))}
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    for page in ALL:
        html = re.sub(r"<(script|style)\b.*?</\1>", " ", _html(page), flags=re.S)
        blocks = re.split(r"</?(?:p|li|td|th|h1|h2|h3|div|tr|section|footer)\b[^>]*>", html)   # one block at a time
        for sentence in (s for block in blocks for s in re.split(r"(?<=[.?!])\s+", _strip(block))):
            if re.search(r"IEEPA", sentence) and re.search(r"\bended\b", sentence):
                assert set(re.findall(r"\d{4}-\d\d-\d\d", sentence)) <= allowed, (page, sentence)
                assert not re.search(rf"ended (with|in|on) (entries of )?({months})", sentence), (page, sentence)
    full = _strip(_html("full_report.html"))
    assert f"collection ended on {ended}" in full
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    late = t[t.entry_date > ended]
    assert len(late) and set(late.route) == {"Review filing first"}
    assert f"The {usd(late.ieepa_duty.sum())} on {len(late):,} entries dated after {ended}" in full
    assert "planted filing errors" in full
