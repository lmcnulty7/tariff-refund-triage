"""Reader-facing labels: one place that turns data codes into plain language.

The data keeps its codes (importer_id, path_id, check_id) so joins, filters and tests stay exact. Anything a
reader sees (report, app, memo, one-pager, README) goes through these maps instead, so the same entry carries
the same words everywhere.
"""
from __future__ import annotations

IMPORTER_NAMES = {"IMP-A": "Northbridge Auto Components", "IMP-B": "Harborline Home Goods",
                  "IMP-C": "Cedar Ridge Outfitters"}

# The detailed recovery paths collapse to the routes a client acts on (DECISIONS.md D040). The class route was
# added for the 2026-12-18 class relief order (D081): the claim exists, but CBP has not opened the filing yet.
ROUTE_CAPE, ROUTE_CLASS, ROUTE_PROTEST, ROUTE_CIT, ROUTE_REVIEW = (
    "Claim in CAPE", "Wait for CAPE class phase", "File protest", "File at CIT", "Review filing first")
ROUTE_ORDER = [ROUTE_CAPE, ROUTE_CLASS, ROUTE_PROTEST, ROUTE_CIT, ROUTE_REVIEW]

# Where a dollar stands. Every amount a page calls a refund or a claim carries one of these four states, and a
# total is shown with its split by state, so no word promises more than the number holds (DECISIONS.md D106).
#   ready to file              nothing has to happen before the filing
#   needs a step first         another filing, a correction or a record comes first
#   waiting on CBP or a court  no filing can be made until they act
#   closed                     the last day has passed
STATE_READY, STATE_STEP, STATE_WAITING, STATE_CLOSED = (
    "ready to file", "needs a step first", "waiting on CBP or a court", "closed")
STATE_ORDER = [STATE_READY, STATE_STEP, STATE_WAITING, STATE_CLOSED]
ROUTE_OF_PATH = {
    "CLASS_MEMBER_CAPE_PHASE_3": ROUTE_CLASS,
    "CAPE_PHASE_1": ROUTE_CAPE,
    "CAPE_PHASE_1_RECENT_LIQ": ROUTE_CAPE,
    "CAPE_AFTER_PROTEST_WITHDRAWAL": ROUTE_CAPE,
    "CAPE_PHASE_3_CIT_PLAINTIFF": ROUTE_CAPE,
    "PROTEST": ROUTE_PROTEST,
    "CIT_LITIGATION": ROUTE_CIT,
    "REVIEW_OUTSIDE_WINDOW": ROUTE_REVIEW,
    "NOT_ELIGIBLE": ROUTE_REVIEW,  # catch-all rule: an entry no rule explains needs a person to look at it
}

# Validation checks as short phrases (the check ids stay in the data and in the SQL file names).
CHECK_PHRASES = {
    "V01_MULTI_HTS_PART": "part filed under several HTS codes",
    "V02_MISSING_MID": "manufacturer ID missing",
    "V03_ORIGIN_MISMATCH": "origin differs from part master",
    "V04_DUPLICATE_LINE": "duplicate line",
    "V05_VALUE_MISMATCH": "value does not match invoice",
    "V06_CH99_MISSING": "IEEPA duty line missing",
    "V07_CH99_OUT_OF_WINDOW": "IEEPA duty outside its dates",
    "V08_USMCA_NO_SPI": "USMCA claim not made",
    "V09_HEADER_LINE_RECON": "header and lines do not reconcile",
    "V10_NEAR_DUP_PART": "near-duplicate part numbers",
    "V11_S232_S301FL_STACKED": "Section 232 goods also charged Section 301",
    "V12_S122_OUT_OF_WINDOW": "Section 122 duty outside its dates",
    "V13_S301FL_CAP_IGNORED": "Section 301 cap not applied",
    "V14_S301FL_MISSING": "Section 301 duty line missing",
}

# IEEPA programs (the ieepa_program codes in data/reference/ieepa_ch99.csv)
PROGRAM_LABELS = {
    "FENTANYL_CN": "Fentanyl order: China", "FENTANYL_MX": "Fentanyl order: Mexico",
    "FENTANYL_CA": "Fentanyl order: Canada", "RECIPROCAL_BASELINE": "Reciprocal: 10% baseline",
    "RECIPROCAL_COUNTRY": "Reciprocal: country rates", "RECIPROCAL_CN": "Reciprocal: China",
    "INDIA_RUSSIA_OIL": "India: Russian oil order", "BRAZIL": "Brazil order",
    "EXEMPTION": "Exemption heading (0%)", "OTHER": "Other IEEPA heading",
}


DRAWBACK_METHODS = {"DIRECT_IDENTIFICATION": "Direct identification", "SUBSTITUTION": "Substitution"}
DRAWBACK_STATUS = {"CLAIMABLE": "Claimable", "NEEDS_RECORDS": "Needs inventory records"}


def importer_name(importer_id: str) -> str:
    return IMPORTER_NAMES.get(importer_id, importer_id)


def route(path_id: str) -> str:
    return ROUTE_OF_PATH.get(path_id, ROUTE_REVIEW)


def issue_text(flags) -> str:
    """'V04_DUPLICATE_LINE;V09_HEADER_LINE_RECON' -> 'duplicate line; header and lines do not reconcile'."""
    if not isinstance(flags, str) or not flags.strip():
        return ""
    return "; ".join(CHECK_PHRASES.get(f, f) for f in flags.split(";") if f)


def count_word(n: int) -> str:
    words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
    return words[n] if 0 <= n < len(words) else f"{n:,}"
