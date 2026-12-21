"""Streamlit app smoke tests (AppTest, no browser): both pages render, the filters work, labels are plain."""
import re

import pytest
from streamlit.testing.v1 import AppTest

from common.paths import ROOT

PAGES = ["action_list", "supporting"]
RAW_ID = re.compile(r"IMP-[ABC]|CAPE_|\bV\d\d_")


def run_page(page: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / "app" / "app_pages" / f"{page}.py"), default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(con, page):
    at = run_page(page)
    assert at.title, "page should render a title"


def test_navigation_has_two_pages(con):
    at = AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert at.title[0].value == "IEEPA refund triage"  # the action list is the default page
    assert sorted(p.stem for p in (ROOT / "app" / "app_pages").glob("*.py")) == sorted(PAGES)


def test_action_list_headline_and_filters(con):
    at = run_page("action_list")
    assert len(at.metric) >= 3 and at.metric[0].label == "Recoverable IEEPA duty"
    df = at.dataframe[0].value
    assert list(df["rank"][:3]) == [1, 2, 3]
    assert not any(RAW_ID.search(str(v)) for col in ("importer_name", "route", "issue") for v in df[col])
    at.pills(key="f_route").set_value(["Wait for CAPE class phase"]).run()
    assert not at.exception
    df = at.dataframe[0].value
    assert len(df) > 0 and set(df.route) == {"Wait for CAPE class phase"}
    assert df["rank"].is_monotonic_increasing  # filtering keeps the global ranking order


def test_supporting_tabs(con):
    at = run_page("supporting")
    assert [t.label for t in at.tabs] == ["Corrections", "Data quality", "Drawback", "Section 122", "USMCA", "Scenario model"]
    at.pills(key="c_tool").set_value(["Post summary correction"]).run()
    assert not at.exception
    df = at.dataframe[0].value
    assert len(df) > 0 and set(df.tool_label) == {"Post summary correction"} and df["rank"].is_monotonic_increasing
