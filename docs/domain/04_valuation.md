# Customs valuation, MPF and HMF

## Key facts

- **Method hierarchy.** Goods are appraised by the first method that works: (1) transaction value; (2) transaction value of identical merchandise; (3) of similar merchandise; (4) deductive value; (5) computed value; (6) a fallback derived from the above. The importer may ask for computed value before deductive value [1].
- **Transaction value** is the price actually paid or payable when sold for exportation to the United States, plus five additions if not already in the price: packing costs borne by the buyer; selling commissions borne by the buyer; assists (apportioned); royalties or license fees the buyer must pay as a condition of sale; and resale proceeds accruing to the seller [1]. If an addition cannot be quantified on sufficient information, transaction value cannot be used [1].
- **Exclusions.** "Price actually paid or payable" excludes international freight, insurance and related services from the country of exportation to the U.S. [1]. Post-importation assembly, maintenance or transport, and U.S. duties and taxes, are excluded if separately identified [1]. The 7501 reports these international charges separately with a "C" prefix [2]. If the price includes freight and insurance (CIF), estimates of those charges may not be deducted, but known actual charges must be [3].
- **Related parties** include family members, officers or directors, partners, employer and employee, anyone holding 5% or more of voting stock, and entities under common control [1]. A related-party price is acceptable if the relationship did not influence the price, or if it closely approximates a test value [1]. The 7501 carries a Y/N relationship flag per line [2].
- **First sale.** Importers must declare at entry when transaction value is based on a sale earlier than the last sale before importation [4].
- **Rounding.** Entered value is reported in whole dollars per line [2].
- **Merchandise Processing Fee (MPF).** 0.3464% ad valorem on formal entries, based on 1401a value [5], subject to a per-entry minimum and maximum adjusted each fiscal year:

| Fiscal year | Effective | MPF minimum | MPF maximum | Source |
|---|---|---|---|---|
| FY2026 | 2025-10-01 | $33.58 | $651.50 | [6] |
| FY2027 | 2026-10-01 | $34.58 | $670.86 | [7] |

  Both notices state the 0.3464% rate is unchanged [6][7]. MPF is class code 499 on the 7501 [2]. A USMCA claim includes exemption from the MPF [8].
- **Harbor Maintenance Fee (HMF).** 0.125% of value for cargo loaded or unloaded at a covered port [9]; class code 501 on the 7501 [2].

## How it shows up in the data

- `entry_line.entered_value` (whole USD, Chapter 1 to 97 row), `invoices.invoice_value`, `invoices.incoterm` (all synthetic invoices are FOB; freight and related-party flags are not modeled).
- Fees: MPF per entry = clamp(0.3464% x sum of non-exempt line values, min, max) using the fiscal year of the entry date (US fiscal year starts 1 October). HMF = 0.125% x value for vessel shipments.
- Every ad valorem duty, including Chapter 99 IEEPA duties, uses this entered value as its base, so a valuation error flows straight into the refund estimate.

## Common data quality issues

- **Entered value differs from invoice** beyond a tolerance (currency conversion, missing assist or royalty, freight left in).
- Freight or insurance included in entered value when the invoice shows them separately [1][3].
- MPF outside the min/max for the entry's fiscal year, or the prior year's caps used after 1 October [6][7].
- MPF charged on USMCA (S/S+) lines [8].
- Related-party flag missing or inconsistent across lines of the same supplier [2].
- Zero or negative entered values; values in foreign currency with no conversion record.

## Sources

1. 19 U.S.C. 1401a, https://www.law.cornell.edu/uscode/text/19/1401a
2. CBP Form 7501 Instructions (rev. 11/26), Column 36, Block 38 class codes, https://www.cbp.gov/sites/default/files/2026-11/cbp_form_7501.pdf
3. USITC, HTSUS General Notes, General Statistical Notes, https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes
4. CBP, First Sale Declaration, https://www.cbp.gov/trade/programs-administration/entry-summary/first-sale-declaration
5. 19 CFR 24.23, https://www.ecfr.gov/current/title-19/section-24.23
6. CBP Dec. 25-10, Customs User Fees to Be Adjusted for Inflation in Fiscal Year 2026, 90 FR (2025-07-23), https://www.govinfo.gov/content/pkg/FR-2025-07-23/html/2025-13869.htm
7. CBP Dec. 26-14, Customs User Fees to Be Adjusted for Inflation in Fiscal Year 2027, FR Doc. 2026-15530, https://public-inspection.federalregister.gov/2026-15530.pdf
8. 19 CFR 182.11, https://www.ecfr.gov/current/title-19/section-182.11
9. 19 CFR 24.24, https://www.ecfr.gov/current/title-19/section-24.24
