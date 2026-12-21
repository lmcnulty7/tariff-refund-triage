"""Static site (site/): the two report pages with web links, ready for Cloudflare Pages."""
import json
import re
from html.parser import HTMLParser

import pytest

from common.paths import OUTPUTS, ROOT
from deliver.site import PAGES, load_site, template_values, to_site

SITE = ROOT / "site"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        self._skip += tag in ("script", "style")

    def handle_endtag(self, tag):
        self._skip -= tag in ("script", "style")

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


def visible(name: str) -> str:
    p = _Text()
    p.feed((SITE / name).read_text())
    return " ".join(" ".join(p.text).split())


@pytest.mark.parametrize("name", sorted(PAGES.values()))
def test_site_page(name):
    html = (SITE / name).read_text()
    text = visible(name)
    m = json.loads((OUTPUTS / "metrics.json").read_text())["text"]
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html  # phone layout
    assert "All entry-level data is synthetic" in text
    # numbers come from the outputs: each page carries its own headline sentence
    if name == "corrections.html":
        assert m["corr_headline_sentence"] in text and m["corr_overpaid"] in text
    elif name == "drawback.html":
        assert m["dbk_headline_sentence"] in text and m["dbk_needs_records"] in text
    elif name == "section122.html":
        assert m["s122_headline_sentence"] in text and m["s122_status_note"] in text
    else:
        assert m["headline_sentence"] in text and m["rules_as_of_note"] in text
    assert "../" not in html, "a repo-relative link would be broken on the web host"
    repo = load_site()["repo_url"]
    if repo:
        assert f'href="{repo}"' in html, "every page links back to the code"
    for href in re.findall(r'href="([^"#]+)"', html):
        assert href.startswith("https://") or (SITE / href).exists(), href


def test_pages_link_to_each_other():
    index = (SITE / "index.html").read_text()
    assert 'href="corrections.html"' in index and 'href="full_report.html"' in index
    corr = (SITE / "corrections.html").read_text()
    assert 'href="index.html"' in corr and 'href="full_report.html"' in corr
    dbk = (SITE / "drawback.html").read_text()
    assert 'href="drawback.html"' in index and 'href="drawback.html"' in corr
    assert 'href="index.html"' in dbk and 'href="corrections.html"' in dbk and 'href="full_report.html"' in dbk
    s122 = (SITE / "section122.html").read_text()
    assert 'href="section122.html"' in index
    assert 'href="index.html"' in s122 and 'href="corrections.html"' in s122 and 'href="drawback.html"' in s122
    for name in ("corrections_report.html", "drawback_report.html", "s122_report.html"):  # report names do not leak
        assert name not in index + corr + dbk + s122


def test_site_matches_reports_except_links():
    """The site is the generated report, not a second copy that could drift."""
    for src, dest in PAGES.items():
        assert (SITE / dest).read_text() == to_site((ROOT / "reports" / src).read_text(), load_site())


def test_headers_file_and_links_without_a_repo():
    assert (SITE / "_headers").read_text().startswith("/*\n  ")
    page = ('<p class="eyebrow">Portfolio project</p><a href="../README.md">README</a> '
            '<a href="ieepa_refund_triage_report.html">back</a>')
    bare = to_site(page, {"repo_url": "", "branch": "main"})
    assert 'README <a href="index.html">back</a>' in bare  # README link becomes plain text; the summary is the index
    linked = to_site(page, {"repo_url": "https://example.org/r", "branch": "main"})
    assert 'href="https://example.org/r/blob/main/README.md"' in linked and "Code on GitHub" in linked


def test_readme_site_line():
    line = template_values()["site_line"]
    assert line.startswith("**Live site:**") and line in (ROOT / "README.md").read_text()
