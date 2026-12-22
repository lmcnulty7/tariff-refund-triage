# Cached primary sources for the 2026 tariff stack

Fetched on 2026-12-20 with a plain script (no login, no key). CBP CSMS bulletins and their attachments, Federal Register full text and White House annexes are U.S. government works (see `DATA_SOURCES.md`). File names carry the CSMS number or the Federal Register document number.

`text/` holds plain-text extractions of the PDF and Word attachments (made with `pdftotext -layout` and by unzipping the Word XML), so `src/refdata/stack_scope.py` needs only Python. The extraction changes layout, not content; the original files sit next to them.

| File | Source |
|---|---|
| `csms_67844987_s122.html` | CSMS 67844987, Section 122 guidance, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/40b3b7b |
| `s122_annex1.pdf`, `s122_annex2.pdf` | Annexes to Proclamation 11012 (91 FR 9339), https://www.whitehouse.gov/presidential-actions/2026/02/imposing-a-temporary-import-surcharge-to-address-fundamental-international-payments-problems/ |
| `fr_2026-03824_s122_proclamation.txt` | Proclamation 11012 text, https://www.federalregister.gov/documents/full_text/text/2026/02/25/2026-03824.txt |
| `csms_69326983_s301fl.html`, `fl_hts_list.pdf` | CSMS 69326983 and its "Forced Labor HTS List", https://content.govdelivery.com/accounts/USDHSCBP/bulletins/421d887 |
| `fr_2026-15181_s301fl.txt` | 91 FR 47318, https://www.federalregister.gov/documents/full_text/text/2026/07/28/2026-15181.txt |
| `csms_69302472_s301_brazil.html`, `s301_brazil_hts_list.pdf` | CSMS 69302472 and its HTS list, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/42178c8 |
| `fr_2026-14542_s301_brazil.txt` | 91 FR 45516, https://www.federalregister.gov/documents/full_text/text/2026/07/20/2026-14542.txt |
| `csms_69535943_drawback_block.html`, `csms_69567203_drawback_fix.html` | Drawback validations for the two Section 301 actions, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/42508c7 and .../42582e3 |
| `cit_slip_opinions_2026-12-21.html` | Court of International Trade, list of 2026 slip opinions (26-01 to 26-158), fetched 2026-12-21 to check for a decision in the Section 301 forced-labor cases (none listed), https://www.cit.uscourts.gov/slip-opinions |
| `csms_69668138_reporting_order.html` | Order of reporting, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/4270d2a |
| `csms_64913145_s232_autoparts.html`, `csms_64916652_s232_autoparts_upd.html`, `auto_parts_hts_list.pdf` | Section 232 auto parts and the note 33(g) list, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3de7ef9 |
| `csms_65236574_s232_usmca_parts.html` | Stacking priority under EO 14289, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3e36e5e |
| `csms_69087399_s232_offset.html` | Import adjustment offset, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/41e30a7 |
| `csms_66242844_japan.html`, `csms_66336270_eu.html`, `csms_66987366_korea.html`, `csms_68762890_taiwan.html` | Deal-partner rates for vehicles and parts, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3f2c91c , .../3f4360e , .../3fe2566 , .../4193d0a |
| `csms_68253075_s232_metals.html`, `metals_hts_list_2026-04-03.docx` | Section 232 metals from 2026-04-06, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/4117593 |
| `csms_68554727_s232_metals_corr.html` | Technical corrections, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/4160fe7 |
| `csms_68855869_s232_metals_adj.html`, `metals_hts_list_2026-06-04.docx` | June adjustment, effective 2026-06-08, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/41aa83d |
| `fr_2026-06960_s232_metals.txt`, `fr_2026-11314_s232_metals_adj.txt`, `wh_metals_annexes.pdf` | Proclamations 11021 (91 FR 18201) and 11032 (91 FR 34085) and the April annexes |
