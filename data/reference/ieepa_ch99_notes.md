# IEEPA Chapter 99 headings: stacking, timeline, gaps

## Key facts

- IEEPA duties ran from 2025-02-04 (China) to entries made before 12:00 a.m. ET on 2026-02-24. CBP stopped collecting them for goods entered or withdrawn from warehouse on or after that time (CSMS 67834313, issued under EO 14389 of 2026-02-20). The last entry date with IEEPA duty is 2026-02-23.
- `ieepa_ch99.csv` has 171 rows covering 166 headings: every 9903.01.xx and 9903.02.xx heading in the USITC HTS (2026 Rev 23). Four headings have several rows: one row per rate period for 9903.01.10 (2 rows), 9903.01.24 (2) and 9903.01.63 (3), and one row per scope for 9903.01.25 (2).
- Date convention: dates are entry dates (entered for consumption or withdrawn from warehouse), and each row covers the half-open interval `[effective_date, end_date)`. `end_date` is the first entry date on which the heading no longer applied.
- Every IEEPA heading adds to the duty on the chapter 1 to 97 line. Exemption headings carry 0% and are declared in place of the duty heading to show why no IEEPA duty is owed.
- The HTS still prints the IEEPA headings with their last rates. Their end dates come from CBP and the executive orders, not from the HTS.

## Stacking (which headings appear together on one entry line)

| Origin | Headings reported with the base HTS line | Combined IEEPA rate |
|---|---|---|
| China, Hong Kong | 9903.01.24 (fentanyl, 20%, then 10% from 2025-11-10) + 9903.01.25 (reciprocal 10% from 2025-05-14) | 30%, then 20% from 2025-11-10. During 2025-04-10 to 2025-05-13: 20% + 125% under 9903.01.63 |
| Canada | 9903.01.10 (25%, then 35% from 2025-08-01), or 9903.01.13 (energy, 10%), 9903.01.15 (potash, 10%), 9903.01.14 (USMCA, 0%); plus 9903.01.26 (reciprocal excluded) | single fentanyl rate; no reciprocal |
| Mexico | 9903.01.01 (25%), or 9903.01.05 (potash, 10%), 9903.01.04 (USMCA, 0%); plus 9903.01.27 | single rate; no reciprocal |
| Brazil | 9903.01.77 (40%) + 9903.02.09 (reciprocal 10%) | 50% |
| India | 9903.01.84 (25%, 2025-08-27 to 2026-02-06) + 9903.02.26 (25%) | 50%, then 25% |
| EU, Japan, Korea, Switzerland, Liechtenstein | the 0% heading if the column 1 rate is 15% or more, otherwise the top-up heading (`TOPUP_TO_15_TOTAL`: additional duty = 15% minus the column 1 rate) | 15% all-in floor |
| Other Annex I countries | one 9903.02.02-71 heading from 2025-08-07; 9903.01.25 (10%) before then | country rate |

Rules from the fetched sources:
1. The reciprocal headings stack on other subchapter III duties, including fentanyl and Section 301 (HTS note 2(v)(i)). They do not apply to Section 232 goods (9903.01.33), Annex II goods (9903.01.32, 9903.02.78), donations or informational materials (9903.01.30/.31), or the U.S.-content share when it is at least 20% (9903.01.34).
2. Non-stacking under EO 14289 (retroactive to 2025-03-04): a good subject to the 232 auto duty is not charged the Canada or Mexico IEEPA duty. A good charged the Canada or Mexico IEEPA duty is not charged the 232 steel or aluminum duty. The China fentanyl duty still stacks.
3. The transshipment rate (9903.02.01, and 9903.01.16 for Canada) is 40% and replaces the country rate; it is not added to it.
4. In-transit headings (9903.01.23, .28, .78, .85) take a 0% rate when goods were loaded before a rate took effect, and expire on the closing dates in their text.

## Timeline

2025-02-04 China 10% (9903.01.20). 2025-03-04: Canada and Mexico 25% start, Canada energy 10%, China raised to 20% (9903.01.24). 2025-03-07: USMCA and potash carve-outs. 2025-04-05: reciprocal baseline 10% (9903.01.25). 2025-04-09: country rates (9903.01.43-76) and China 84%. 2025-04-10: country rates suspended (10% baseline instead), China 125%. 2025-05-14: China reciprocal 10%. 2025-08-01: Canada 35%. 2025-08-06: Brazil 40%. 2025-08-07: country rates under 9903.02.xx; 9903.01.43-76 terminated; Japan headings (retroactive). 2025-08-27: India +25%. 2025-09-01: EU exemption headings. 2025-11-10: China fentanyl 10%. 2025-11-13: agricultural exemptions. 2025-11-14: Korea and Swiss/Liechtenstein headings. 2026-02-07: India Russian-oil duty ends. 2026-02-24: all IEEPA collection ends.

The Section 122 surcharge (9903.03.01, 10% from 2026-02-24) replaced IEEPA. It is not IEEPA, is not refundable through this project, and is not in the CSV.

## Not confirmed, or simplified

- **9903.01.25 scope:** stored as one baseline row plus one China row. Which countries paid it changed over time (Annex I countries only during 2025-04-10 to 2025-08-06, China excluded 2025-04-10 to 2025-05-13). The `notes` field records these windows; code must apply them.
- **9903.02.30 (Japan 15% additive):** terminated retroactively to 2025-08-07. The end_date of 2025-09-16 is the Commerce notice date. Confidence: medium.
- **9903.01.28:** the heading text gives no closing entry date, so end_date is set to the IEEPA end. Confidence: medium.
- **9903.01.35 and 9903.01.39:** named in note 2(v), but the HTS compiler's note says they "may not be valid headings". They have no table entry and are excluded.
- **Venezuelan-oil (EO 14245), Cuba (EO 14380) and Iran (EO 14382) duties:** EO 14389 terminated them, but no HTS heading for them exists in any revision checked. They are probably never imposed and are not in the CSV.
- **Product lists:** Annex II, Brazil Annex I and the EU, Korea and Swiss lists were checked at heading level only. The HTS codes inside each list were not loaded.
- **FTZ goods:** the treatment of privileged-foreign-status goods admitted before 2026-02-24 was not confirmed in a primary source.
