# 2026 tariff stack: research notes (work in progress, round 2 Phase 1 step 1)

Working notes behind `config/tariff_stack.yaml`. Every fact below was read on 2026-12-20 from the primary document named, a copy of which is cached in `data/raw/tariff_stack/`. Facts still open are listed at the end. Nothing here is typed from memory.

## Verification route

The USITC HTS REST API returned HTTP 403 ("Access Denied") to this project's requests on 2026-12-20, and the day's builds served every HTS pull from the committed cache. Until it answers again, Chapter 99 headings for the new programs are verified against the CBP CSMS message that announces them and the Federal Register document that creates them, not against the live HTS. The verification file says which.

## Section 122 (CSMS 67844987, 2026-02-23)

- Heading 9903.03.01, additional 10% ad valorem, products of any country, entered on or after 12:01 a.m. EST 2026-02-24 and through 12:01 a.m. EDT 2026-07-24. Last full day: 2026-07-23.
- Exemption headings: 9903.03.02 in transit (loaded before 2026-02-24, entered before 2026-02-28); 9903.03.03 products in note 2(aa)(ii) (the annex list); 9903.03.04 eleven agricultural and religious items; 9903.03.05 civil aircraft; 9903.03.06 Section 232 goods (iron, steel, aluminum and derivatives, passenger vehicles, light trucks and their parts, semiconductors, semi-finished copper and copper derivatives, wood products, medium and heavy vehicles and parts); 9903.03.07 products of Canada entered free of duty under USMCA; 9903.03.08 the same for Mexico; 9903.03.09 CAFTA-DR textiles; 9903.03.10 donations; 9903.03.11 informational materials.
- Chapter 98 goods exempt, except 9802.00.40, .50, .60 (value of repairs) and 9802.00.80 (value less US content).
- Drawback: "Drawback is available with respect to the additional duties."
- FTZ: privileged foreign status required.
- Reporting order on a line: Chapter 98; Chapter 99 additional duties; trade remedies in the order Section 301, Section 122, Section 232, Section 201; then the Chapter 1 to 97 number.

## Section 301 forced labor (91 FR 47318, FR Doc. 2026-15181; CSMS 69326983, 2026-07-23; CBP "Forced Labor HTS List")

- Effective for goods entered on or after 12:01 a.m. eastern time 2026-07-24. 60 economies, headings 9903.05.20 to 9903.05.84.
- Flat 10%: Argentina (.22), Bangladesh (.26), Cambodia (.28), Canada (.29), Ecuador (.35), El Salvador (.37), Guatemala (.40), Honduras (.42), India (.44), Indonesia (.45), Jordan (.50), Malaysia (.54), Mexico (.55), Pakistan (.62), Sri Lanka (.72), Trinidad and Tobago (.78), United Kingdom (.81).
- Flat 12.5%: Algeria (.20), Angola (.21), Australia (.23), Bahamas (.24), Bahrain (.25), Brazil (.27), Chile (.30), China (.31), Colombia (.32), Costa Rica (.33), Dominican Republic (.34), Egypt (.36), Guyana (.41), Hong Kong (.43), Iraq (.46), Israel (.47), Kazakhstan (.51), Kuwait (.52), Libya (.53), Morocco (.56), New Zealand (.57), Nicaragua (.58), Nigeria (.59), Norway (.60), Oman (.61), Peru (.63), Philippines (.64), Qatar (.65), Russia (.66), Saudi Arabia (.67), Singapore (.68), South Africa (.69), Thailand (.77), Turkiye (.79), United Arab Emirates (.80), Uruguay (.82), Venezuela (.83), Vietnam (.84).
- Net of the column 1 rate, two headings each (first: column 1 at or above the cap, no additional duty; second: column 1 below the cap, combined column 1 plus Section 301 equals the cap): EU member states .38 and .39, cap 10%; Japan .48 and .49, cap 12.5%; South Korea .70 and .71, cap 12.5%; Switzerland .73 and .74, cap 12.5%; Taiwan .75 and .76, cap 10%.
- General exemption headings: .85 in transit (loaded before 2026-07-24, entered before 2026-07-28); .86 listed HTS provisions (CBP list: 863 codes); .87 sixteen particular articles; .88 civil aircraft (use-based); .89 pharmaceutical applications (use-based); .90 Section 232 goods; .91 donations; .92 informational materials.
- 9903.05.90 covers goods "provided for in" these Section 232 headings: metals 9903.82.02 and 9903.82.04 to 9903.82.26; vehicles 9903.94.01, .02, .03, .31, .40, .41, .50, .51, .60, .61; vehicle parts 9903.94.05, .06 (USMCA parts), .07, .32, .33, .42 to .45, .52 to .55, .62 to .69, and parts under an import adjustment offset; wood 9903.76.01 to .03 and .20 to .24; medium and heavy vehicles 9903.74.01, .02, .03, .06 and parts .08, .09, .10; semiconductors 9903.79.01. Not listed: the zero-rate metals headings 9903.82.01 and 9903.82.03.
- Canada .93 and Mexico .94: no duty on products "entered free of duty under" USMCA.
- Economy-specific exemption headings .95 to 9903.06.21 (CAFTA-DR textiles, UK, EU, Switzerland, Malaysia, Cambodia, Guatemala, El Salvador, Argentina, Bangladesh, Taiwan, Indonesia, Ecuador, Jordan).
- Products in this project's part master on an exemption list: HTS 8471 (six codes, computers and parts) are in the 9903.05.86 list, so they pay no forced-labor duty from any economy. The other matches are use-based (civil aircraft) or belong to economies not in the data, and do not apply.
- Drawback: CSMS 69567203 (2026-08-18), "9903.05.01 ... and 9903.05.20-9903.05.84 ... are drawback eligible", correcting CSMS 69535943 (2026-08-14), which had blocked them in ACE from 2026-08-12.
- FTZ: privileged foreign status. AD/CVD continue to apply.

## Reporting order (CSMS 69668138, 2026-08-27)

Chapter 98; Chapter 99 additional duties; trade remedies in the order Section 301, Section 338, Section 232, Section 201 duties, Section 201 quota; replacement duty; other quota; Chapter 1 to 97.

## Section 232 auto parts (CSMS 64913145, 65236574, 69087399)

- 9903.94.05: 25% on parts of passenger vehicles and light trucks classifiable in the provisions listed in note 33(g), all countries, from 2025-05-03 (Proclamation 10908, 90 FR 14705).
- 9903.94.06: 0% for listed parts eligible for USMCA treatment (other than knock-down kits), or that are not parts of passenger vehicles or light trucks.
- Deal partners (Japan, UK, EU member states, South Korea, Taiwan): "the additional tariff rate for automobile parts is calculated based on the difference between the column one duty rate and the 232 duty rate"; headings named 9903.94.43, .55, .32, .33, .53, .45, .63, .65, .67, .69. UK parts under 9903.94.32 are subject to a total of 10% including column 1. Country-by-heading mapping and the caps for Japan, EU, Korea and Taiwan: still to read.
- Priority (CSMS 65236574): an article subject to the auto parts tariff is not subject to Section 232 aluminum or steel. USMCA-qualifying parts are not subject to the auto parts tariff.
- Drawback: "No drawback is available" (CSMS 64913145); a later change to manufacturing drawback is reported, not yet read.

## Section 232 metals from 2026-04-06 (CSMS 68253075; Proclamation 11021, FR Doc. 2026-06960; White House annexes)

- Duty on the full customs value. One rate per good even with several metals. No duty if the good has no steel, aluminum or copper; outside Chapters 72, 73, 74 and 76, no duty if the metal is under 15% of the weight (9903.82.03, 0%).
- 9903.82.02: 50% (Annex I-A). 9903.82.09: 25% (Annex I-B). 9903.82.10 and .11: 15% including column 1 (Annex III, until 2028-01-01), with .11 the no-duty heading at or above 15%. 9903.82.06: 10% and 9903.82.07 and .08: 10% including column 1, for US-melted or US-smelted metal. UK headings .04 (25%) and .05 (15%). Russia headings .14 to .17; column 2 countries .12.
- Annex match for the part master (by 8-digit provision): 7318.14.10, 7318.14.50, 7318.15.20, 7318.15.80, 7318.16.00 are in Annex I-A (50%); 8708.10.30, 8483.10.1010 and 8516.60.40 are in Annex I-B (25%); 8504.40 is in Annex III; 9403.20.00 is in Annex II (removed from scope).
- Drawback: manufacturing drawback under 1313(a) and (b) only, for articles meeting clause 13 of the proclamation.

## Product scope found by matching the part master against CBP's lists (2026-12-20)

Matching is by prefix against the codes in CBP's attachments: "Automobile Parts HTS List" (CSMS 64913145, note 33(g)), "Metals HTS List" of 2026-06-04 (CSMS 68855869) and "Forced Labor HTS List" (CSMS 69326983).

- On the auto parts list (Northbridge, an auto parts importer): 4011.10.10 (two codes), 8421.23.00, 8482.10.10, 8482.20.0040 and .0081, 8511.10, .20, .40, .50, 8512.20.40, 8544.30.00, and the 8708 codes except 8708.92.50. Three 8708 codes are on both lists; the auto parts tariff takes priority (CSMS 65236574).
- Not on the auto parts list, on the metals list under 9903.82.02 (50%): the six 7318 fastener codes (Chapter 73, so no 15% weight test).
- Not on the auto parts list, on the metals list under 9903.82.09 (25%, subject to the 15% metal-weight test): 8482.10.5016, 8482.99.1570, 8483.10.1010, 8483.10.1050, 8708.92.5000 (Northbridge); 8516.60.4086, 9403.20.0075 (Harborline).
- None of the part-master codes are in subdivision (c)(xi), so the USMCA content headings 9903.82.20 and .21 and the 15% deal heading 9903.82.22 do not arise.
- Harborline's 8471 computers and 8507.60 batteries are classifiable in provisions on the auto parts list but are not vehicle parts: heading 9903.94.06 at 0% is the filing for listed provisions that are "not passenger vehicles ... and light trucks" parts. They are not Section 232 goods for the Section 122 or forced-labor exemptions.
- Everything else (apparel, footwear, bags, toys, kitchenware, lamps, most appliances): no Section 232.

## Section 232 auto parts for deal partners (CSMS 66242844 Japan, 66336270 EU, 66987366 Korea, 68762890 Taiwan)

Same shape as the forced-labor caps. Parts with column 1 at or above 15%: additional duty zero, and the goods "are not considered to be subject to" the auto parts duties. Parts with column 1 below 15%: combined column 1 plus Section 232 equals 15%.
- Japan: 9903.94.42 (at or above 15%), 9903.94.43 (below).
- EU member states: 9903.94.52, 9903.94.53; from 2025-08-01.
- South Korea: 9903.94.62, .63 and 9903.94.64, .65 (two part groups; mapping still to read).
- Taiwan: 9903.94.66 to .69.
- UK: 9903.94.32, .33, total 10%.

## Section 232 metals after the June adjustment (CSMS 68855869; Proclamation 11032, 91 FR 34085; effective 2026-06-08)

- Proclamation 11021 is cited as 91 FR 18201. The June proclamation added derivatives and lowered some rates; the US-metal threshold fell from 95% to 85%.
- 9903.82.01: 0%, listed articles with no steel, aluminum or copper. 9903.82.03: 0%, metal under 15% of weight (not Chapters 72, 73, 74, 76).
- 9903.82.20 and .21 (USMCA goods of Canada and Mexico, by US and non-US content) and 9903.82.22 (15% for derivative steel of Japan, Korea, EU and others) apply only to subdivision (c)(xi) articles.

## Section 122 annexes (Proclamation 11012, 91 FR 9339; White House annex PDFs)

- The proclamation: the surcharge is "in addition to any other duties" but "shall not apply in addition to tariffs imposed under section 232"; where Section 232 covers part of an import the surcharge applies to the rest.
- Annex I gives U.S. note 2(aa). Subdivision (ii) is the 9903.03.03 product list (about 1,100 provisions); (iv) civil aircraft; (v) the Section 232 headings for 9903.03.06: steel 9903.81.87, .88, .94, .95 and derivative steel 9903.81.89 to .93 and .96 to .99 (steel content only), aluminum 9903.85.02, .12 and derivatives 9903.85.04, .07, .08, .09, .13, .14, .15 (aluminum content only), vehicles, vehicle parts 9903.94.05, .06 (USMCA parts), .07, .32, .33, .42 to .45, .52 to .55, .62 to .65, copper 9903.78.01, wood, medium and heavy vehicles and parts, semiconductors 9903.79.01.
- Part-master codes on the 9903.03.03 list: the six 8471 codes only.

## Section 301 on Brazil (CSMS 69302472; 91 FR 45516)

- 9903.05.01, 25% on products of Brazil entered on or after 12:01 a.m. 2026-07-22. Exemptions 9903.05.02 (in transit, entered before 2026-07-29), .03 (product list), .04 (eleven items), .05 (civil aircraft), .06 (pharmaceutical use), .07 (Section 232 goods), .08 (donations), .09 (informational materials). Products stay subject to AD/CVD and other duties.
- Part-master codes on the 9903.05.03 list: the six 8471 codes only.
- Drawback eligible (CSMS 69567203).

## Stacking of the forced-labor duty

U.S. note 52(a) (91 FR 47318): products "shall continue to be subject to antidumping, countervailing or other duties, taxes, fees, exactions and charges". Nothing in the notice or CSMS 69326983 exempts goods under the China or Brazil Section 301 actions. Modeled as stacking on both, confidence medium.

## Korea auto parts

CSMS 66987366 has two pairs. 9903.94.62 and .63 are the general part headings (at or above 15%, below 15%). 9903.94.64 and .65 are for parts certified for automobile production or repair in the United States under a separate exclusion; not modeled.

## Still open (none blocks the rules file; each is marked in config/tariff_stack.yaml)

- Section 232 metals from 2026-02-24 to 2026-04-05. The older headings charged derivatives on metal content and list membership differed. Not modeled; confidence low.
- The forced-labor court challenge: two complaints were read on 2026-12-21 (Court of International Trade No. 26-03345, filed 2026-07-24, and No. 26-03467, filed 2026-08-03 by 25 states), and the court's list of slip opinions had no decision in those cases that day. The consolidation and the three-judge hearing of 2026-09-30 are from a press report read the same day, not from a court document. The Section 122 opinions (Slip Op. 26-47 and 26-53) and the Federal Circuit stay order were read on 2026-12-21; see `config/s122_rules.yaml` and `docs/domain/12_section_122_refunds.md`.
- A reported opening of manufacturing drawback for Section 232 auto parts was not read; the rules file keeps "no drawback" from CSMS 64913145.
- Changes to these programs after August 2026 were not searched systematically. Reported additions to the 9903.05.90 list (pharmaceuticals, polysilicon) do not touch the goods in this data.
- Live HTS verification, when the USITC API answers again.
