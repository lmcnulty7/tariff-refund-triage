"""FTA utilization: USMCA-eligible Canadian and Mexican origin lines filed without the SPI "S" claim.

Overpaid duty has two parts:
  base duty: recoverable through a post-importation USMCA claim if the window from config/analytics.yaml
             is still open on the analysis date;
  IEEPA fentanyl duty: USMCA goods were exempt, but this duty is already counted in the IEEPA refund triage,
             so it is reported here for context and not added to the FTA total.
  2026 stack duty: goods entered free under USMCA are exempt from Section 122 and the forced-labor Section 301
             duty, and USMCA-eligible auto parts from the Section 232 auto parts tariff. The line is re-priced
             with the claim (common.tariff_stack) and the difference is reported as context. Whether a
             post-importation claim also refunds these duties is not confirmed, so it is not added either.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

STACK_COLS = ["s122_duty", "s301fl_duty", "s232_duty"]


def stack_duty_avoidable(missed: pd.DataFrame, stack, hts: pd.DataFrame) -> pd.Series:
    """Section 122, forced-labor Section 301 and Section 232 duty filed on a line, less what the stack charges
    for the same line with the USMCA claim made."""
    ref = hts.set_index("hts10")
    out = []
    for r in missed.itertuples():
        general = float(ref.at[r.hts10, "general_rate_pct"])
        with_claim = stack.layers_for(r.hts10, r.country_of_origin, r.entry_date, general, usmca_claimed=True,
                                      usmca_duty_free=bool(ref.at[r.hts10, "usmca_free"]))
        rate = sum(x.rate_pct for x in with_claim
                   if x.program in ("SECTION_122", "SECTION_301_FL", "SECTION_232_AUTO_PARTS", "SECTION_232_METALS"))
        filed = float(r.s122_duty) + float(r.s301fl_duty) + float(r.s232_duty)
        out.append(max(0.0, round(filed - float(r.entered_value) * rate / 100, 2)))
    return pd.Series(out, index=missed.index, dtype=float)


def utilization(lines: pd.DataFrame, parts: pd.DataFrame, cfg: dict, as_of: date, stack=None,
                hts: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = parts[["importer_id", "part_number", "origin_country", "usmca_eligible"]]
    x = lines.merge(p, on=["importer_id", "part_number"], how="left")
    usm = x[x.country_of_origin.isin(["CA", "MX"]) & x.country_of_origin.eq(x.origin_country)
            & x.usmca_eligible.fillna(False).astype(bool)].copy()
    usm["claimed"] = usm.spi_code.eq("S")
    missed = usm[~usm.claimed].copy()
    window = timedelta(days=int(365.25 * cfg["post_importation_claim_years"]))
    missed["claim_deadline"] = pd.to_datetime(missed.entry_date).dt.date + window
    missed["claim_window_open"] = missed.claim_deadline >= as_of
    missed["base_duty_recoverable"] = missed.base_duty.where(missed.claim_window_open, 0.0)
    missed["entry_date"] = pd.to_datetime(missed.entry_date).dt.date
    missed["stack_duty_avoidable"] = stack_duty_avoidable(missed, stack, hts) if stack is not None else 0.0
    s = (usm.groupby("importer_id")
            .agg(eligible_lines=("line_number", "size"), claimed_lines=("claimed", "sum"),
                 eligible_value=("entered_value", "sum"))
            .join(missed.groupby("importer_id").agg(
                missed_lines=("line_number", "size"), missed_value=("entered_value", "sum"),
                base_duty_overpaid=("base_duty", "sum"), base_duty_recoverable=("base_duty_recoverable", "sum"),
                ieepa_duty_on_missed=("ieepa_duty", "sum"),
                stack_duty_avoidable=("stack_duty_avoidable", "sum")))
            .fillna(0).reset_index())
    s["utilization_rate"] = s.claimed_lines / s.eligible_lines
    return missed, s
