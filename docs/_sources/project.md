# Sources: project data pulls and generator settings

| fact | url | accessed |
|---|---|---|
| HTSUS 10-digit lines, general and special rates for the 28 headings used by the synthetic importers (USITC HTS REST API, exportList) | https://hts.usitc.gov/reststop/exportList?from=8708&to=8709&format=JSON&styles=false | 2026-11-22 |
| Live check that every Chapter 99 heading in the reference table and the synthetic schedule exists (9903.01 to 9903.03) | https://hts.usitc.gov/reststop/exportList?from=9903.01&to=9903.03&format=JSON&styles=false | 2026-11-22 |
| Census international trade API redirects keyless calls to missing_key.html (fallback trigger) | https://api.census.gov/data/timeseries/intltrade/imports/hs | 2026-11-22 |
| US-reported imports by HS chapter and partner, 2024 and 2025 (UN Comtrade public preview API, reporter 842) | https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2025&partnerCode=156&cmdCode=AG2&flowCode=M | 2026-11-22 |
| Informal entry limit 2,500 USD (19 CFR 143.21), used for synthetic type 11 entries | https://www.ecfr.gov/current/title-19/section-143.21 | 2026-11-22 |
