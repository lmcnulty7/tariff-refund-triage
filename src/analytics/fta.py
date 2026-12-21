"""FTA utilization: USMCA-eligible Canadian and Mexican origin lines filed without the SPI "S" claim.

Overpaid duty has two parts:
  base duty: recoverable through a post-importation USMCA claim if the window from config/analytics.yaml
             is still open on the analysis date;
  IEEPA fentanyl duty: USMCA goods were exempt, but this duty is already counted in the IEEPA refund triage,
             so it is reported here for context and not added to the FTA total.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def utilization(lines: pd.DataFrame, parts: pd.DataFrame, cfg: dict, as_of: date) -> tuple[pd.DataFrame, pd.DataFrame]:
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
    s = (usm.groupby("importer_id")
            .agg(eligible_lines=("line_number", "size"), claimed_lines=("claimed", "sum"),
                 eligible_value=("entered_value", "sum"))
            .join(missed.groupby("importer_id").agg(
                missed_lines=("line_number", "size"), missed_value=("entered_value", "sum"),
                base_duty_overpaid=("base_duty", "sum"), base_duty_recoverable=("base_duty_recoverable", "sum"),
                ieepa_duty_on_missed=("ieepa_duty", "sum")))
            .fillna(0).reset_index())
    s["utilization_rate"] = s.claimed_lines / s.eligible_lines
    return missed, s
