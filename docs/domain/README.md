# Domain primers

Short primers for a data analyst joining a trade and customs advisory team. Each one opens with key facts, maps the topic to ACE entry summary (CBP Form 7501) fields and to this project's tables, lists common data quality issues, and cites its sources inline. The full source list is in [`../_sources/domain.md`](../_sources/domain.md).

| Primer | What it covers |
|---|---|
| [01_entry_lifecycle.md](01_entry_lifecycle.md) | Entry types, 3461 vs 7501, 10-working-day summary, liquidation (1 year, 314-day cycle, extensions), protest (180 days), PSC (300 days), prior disclosure |
| [02_hts_structure_and_gri.md](02_hts_structure_and_gri.md) | HTSUS digit levels, General/Special/Column 2 rates, the six GRIs, binding rulings, reasonable care |
| [03_chapter99_stacking.md](03_chapter99_stacking.md) | Chapter 99 additional duties (301, 232, IEEPA), reporting order on the 7501, EO 14289 non-stacking, duty = rate x value |
| [04_valuation.md](04_valuation.md) | Transaction value, additions and exclusions, fallback methods, related parties, first sale, MPF FY2026/FY2027 caps, HMF |
| [05_origin_and_usmca.md](05_origin_and_usmca.md) | Substantial transformation, USMCA origin and RVC, S/S+ claims, certification of origin, 1-year post-importation claims, USMCA and IEEPA |
| [06_drawback.md](06_drawback.md) | TFTEA drawback types, 8-digit substitution, 99% refund, 5-year windows, IEEPA drawback eligibility by program |
| [07_foreign_trade_zones.md](07_foreign_trade_zones.md) | Zone basics, privileged vs non-privileged foreign status, inverted tariff, weekly entry, type 06 entries, IEEPA PF mandate |
| [08_export_controls_basics.md](08_export_controls_basics.md) | EAR vs ITAR, ECCN and EAR99, country chart, EEI in AES, $2,500 threshold, ITN, export data as drawback evidence |
| [10_tariff_stack_2026.md](10_tariff_stack_2026.md) | The 2026 duty stack: Section 122, Section 301 (forced labor, Brazil), Section 232 auto parts and metals, column 1 inclusive caps, exemption headings, 32 worked examples |
| [11_post_entry_corrections.md](11_post_entry_corrections.md) | Correcting an entry after filing: the PSC window, extension, protest, 1520(d) claims, prior disclosure, a decision table and worked examples |
| [12_section_122_refunds.md](12_section_122_refunds.md) | Section 122 after the trade court's ruling: who it covers, the stay, and the dates that keep a refund possible |
| [ieepa_ruling_and_refund_paths.md](ieepa_ruling_and_refund_paths.md) | The Supreme Court IEEPA ruling and the refund paths: CAPE phases, protest, Court of International Trade |

All importer, supplier and entry data in this project is synthetic; these primers describe the real rules the synthetic data is modeled on.
