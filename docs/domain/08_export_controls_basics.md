# Export controls basics: EAR, ITAR, EEI

## Key facts

- **Two regimes.** The International Traffic in Arms Regulations (ITAR, 22 CFR subchapter M) implement the Arms Export Control Act (22 U.S.C. 2778), which controls the export of **defense articles and defense services**; the State Department's Deputy Assistant Secretary for Defense Trade Controls administers them [1]. The Export Administration Regulations (EAR, 15 CFR subchapter C) cover everything else "subject to the EAR", built around the Commerce Control List in part 774 [2].
- **Items subject to the EAR** are those on the Commerce Control List (CCL) and all other items meeting the definition; items subject to the EAR but not on the CCL are designated **EAR99** [2].
- **CCL structure.** 10 categories (0 nuclear and miscellaneous, 1 materials and chemicals, 2 materials processing, 3 electronics, 4 computers, 5 telecom and information security, 6 lasers and sensors, 7 navigation and avionics, 8 marine, 9 aerospace and propulsion), each with five groups A to E (A systems and equipment, B test and production equipment, C materials, D software, E technology) [3]. An Export Control Classification Number (ECCN) such as 3A001 encodes category, group and entry [3].
- **License determination.** Once an item has an ECCN, its "License Requirements" section is read against the Commerce Country Chart to decide whether a license is needed for the destination [4].
- **Electronic Export Information (EEI)** is filed in the Automated Export System (AES). It includes the parties, the ECCN when required, the Schedule B or HTS number, description, quantity, value and license authority [5]. EEI is required regardless of value for licensed exports and for destinations in Country Groups E:1 and E:2 [5].
- **$2,500 threshold.** EEI is not required when the value per Schedule B or HTS number, from one exporter to one consignee on one conveyance, is **$2,500 or less**; the test is per commodity code, not per shipment [6].
- **Identifiers.** Schedule B numbers are 10-digit Census export classifications [7]. The **Internal Transaction Number (ITN)** is the AES confirmation that an EEI filing was accepted [7].
- **Recordkeeping.** Parties keep export documents for **5 years** from the date of export [8].

## Why a trade analytics team cares

- **Drawback proof of export.** Drawback claims must show date of export, exporter, description, quantity and unit, Schedule B or HTS number, and destination; AES records are acceptable evidence [9]. The `exports` table is therefore a drawback input, not just a compliance log (see `06_drawback.md`).
- **Classification reuse.** EEI accepts either a Schedule B number or an HTSUSA code [6], and both are national extensions of the Harmonized System, which is harmonized at 6 digits [7][10]. Joining exports to imports at 6 or 8 digits is how drawback matching starts.
- **Screening.** ECCN and destination together drive the license decision [4]; a classification field that is blank or stale makes that decision impossible to audit.

## How it shows up in the data

`exports`: export date, exporter, Schedule B or HTS (10-digit), description, quantity, unit, value, destination country, ITN, ECCN or "EAR99", license code. None of these appear on the CBP Form 7501; they come from the client's ERP and AES records.

## Common data quality issues

- Lines over $2,500 per Schedule B with no ITN [6].
- Schedule B that does not match the item's import HTS at 6 digits.
- ECCN blank on licensed shipments, or "EAR99" on items with a CCL entry [2][5].
- Units of measure that differ from the import record, which breaks drawback matching.
- Export records older than 5 years purged before a drawback claim is filed [8].

## Sources

1. 22 CFR 120.1, https://www.ecfr.gov/current/title-22/section-120.1
2. 15 CFR 734.3, https://www.ecfr.gov/current/title-15/section-734.3
3. 15 CFR 738.2, https://www.ecfr.gov/current/title-15/section-738.2
4. 15 CFR 738.4, https://www.ecfr.gov/current/title-15/section-738.4
5. 15 CFR 758.1, https://www.ecfr.gov/current/title-15/section-758.1
6. 15 CFR 30.37, https://www.ecfr.gov/current/title-15/section-30.37
7. 15 CFR 30.1, https://www.ecfr.gov/current/title-15/section-30.1
8. 15 CFR 30.10, https://www.ecfr.gov/current/title-15/section-30.10
9. 19 CFR 190.72, https://www.ecfr.gov/current/title-19/section-190.72
10. CBP, Tariff Classification ICP (May 2004), https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/icp017r2_3_0.pdf
