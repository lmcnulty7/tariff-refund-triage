# Review questions

71 questions about this project, with short answers. Numbers refer to the committed synthetic run (see README.md); regulatory facts are sourced in SOURCES.md. **All entry-level data is synthetic.**

## A. Domain

**1. In one minute, what does this project do?**
It takes an importer's customs entry data, finds the IEEPA duty on every line by its Chapter 99 number, decides for every entry which refund route applies (CAPE now, the CAPE class phase ordered by the court on 2026-12-18, or a filing review) and how many days are left, and ranks the work by deadline first, dollars second. The result as of 2026-12-20: $79.2M of IEEPA duty is recoverable across three importers, and $16.9M has a filing deadline within 90 days. Around that it checks data quality, screens drawback and missed USMCA claims, and models tariff scenarios.

**2. What did the Supreme Court decide, and when?**
*Learning Resources, Inc. v. Trump*, decided 2026-02-20 together with *V.O.S. Selections*: IEEPA does not authorize tariffs (6 to 3). The majority said nothing about refunds. CBP stopped collecting IEEPA duties for goods entered on or after 12:00 a.m. ET on 2026-02-24 (CSMS 67834313), so the last entry date with IEEPA duty is 2026-02-23.

**3. What is CAPE?**
Consolidated Administration and Processing of Entries: CBP's IEEPA refund process in the ACE Portal. Phase 1 opened 2026-04-20 for unliquidated entries and entries liquidated within the last 80 days; the importer or its broker uploads a CAPE Declaration listing entry numbers. Phase 2 (2026-06-29) added reconciliation entries. Phase 3 (from 2026-10-06, sourced from practitioner alerts) covers CIT plaintiffs whose entries a court ordered reliquidated.

**4. Why 80 days?**
CBP can reliquidate on its own within 90 days of liquidation (19 U.S.C. 1501). CBP rejects entries liquidated more than 80 days ago, which leaves it time to process inside that 90-day window.

**5. What is liquidation and why does it drive everything here?**
Liquidation is CBP's final computation of duties on an entry. It happens about 314 days after entry in ACE's cycle and is deemed to occur at one year by statute (19 U.S.C. 1504), extendable to four years. CBP did not suspend liquidation of IEEPA entries, so each week more entries pass 80 days and fall out of CAPE.

**6. What is a protest and does it work for IEEPA duties?**
A protest (19 U.S.C. 1514) challenges a CBP decision, due within 180 days of liquidation. The CIT held in AGS (Slip Op. 25-154) that collecting IEEPA duty is not a protestable decision, so a protest is a cheap hedge, not the main route. CAPE also rejects entries with an open protest, so an IEEPA-only protest must be withdrawn first.

**7. What is the litigation route?**
A suit at the Court of International Trade under 28 U.S.C. 1581(i), which must be filed within two years of when the claim accrues (28 U.S.C. 2636(i)). The accrual date is unsettled; I use the deposit date, proxied by entry date, which gives the earliest deadline (about 2027-02-04 for the first deposits).

**8. Where does IEEPA duty appear on an entry?**
On the CBP Form 7501 line, as Chapter 99 numbers reported ahead of the product's own 10-digit HTS number. For example 9903.01.24 (China fentanyl duty) and 9903.01.25 (reciprocal baseline). Entered value is reported on the Chapter 1 to 97 number; the Chapter 99 duty is its rate times that value.

**9. Explain stacking for a Chinese good in April 2025.**
Three additional duties on top of the base rate: Section 301 (for example 25% under 9903.88.03), the fentanyl IEEPA duty at 20% (9903.01.24) and the reciprocal IEEPA duty, 125% from 2025-04-10 to 2025-05-13 (9903.01.63), then 10% under 9903.01.25. Only the two IEEPA pieces are refundable; Section 301 is untouched by the ruling.

**10. What was the "15% all-in" rule?**
For the EU, Japan and (from 2025-11-14) Korea, the reciprocal duty topped the total up to 15%: if the column 1 rate was 2.5%, the additional duty was 12.5% (for the EU under 9903.02.20); goods already at 15% or more paid nothing extra but still reported a 0% heading (9903.02.19). The generator and the scenario model both implement this.

**11. How did USMCA interact with the IEEPA duties?**
From 2025-03-07, goods of Canada and Mexico that qualified for USMCA and were claimed with SPI "S" were exempt from the fentanyl duties. So a missed USMCA claim cost both the base duty and 25% or 35% IEEPA duty.

**12. What is a MID and why check it?**
The manufacturer identification code: country (or Canadian province code), letters from the manufacturer's name, street number digits and city letters. It is required on formal entries and is how CBP ties goods to a producer. A missing MID is a compliance error and makes origin harder to defend.

**13. What is substitution drawback?**
Under 19 U.S.C. 1313(j)(2), an importer can recover 99% of duties paid on imported goods when it exports goods of the same 8-digit HTS (10-digit when the 8-digit description starts with "Other") within five years. The fentanyl IEEPA orders said no drawback; reciprocal duties were drawback-eligible (CSMS 64680374); Section 301 is eligible.

**14. Walk me through how you would classify a product.**
GRI 1 first: the heading text and section and chapter notes decide. If two headings could apply, GRI 3: most specific description, then essential character (for sets), then the last in numerical order. GRI 6 applies the same logic at subheading level. Then confirm in the live HTS and look for a CBP CROSS ruling on a similar product. The 20 exercises in `exercises/classification/` follow exactly that.

## B. Data

**15. Why synthetic data?**
Real entry data is confidential. The synthetic data keeps the real structure (header, line, one tariff row per HTS number, ERP tables) and real reference values (HTS codes and rates from the USITC API, Chapter 99 headings from the researched table), so the method transfers to a real ACE extract.

**16. How did you make it realistic?**
Three importers with different origin mixes and industries; HTS codes drawn from the live HTS under the right subheading; Chapter 99 lines following the researched schedule by origin and entry date; liquidation 314 days after entry on Fridays, 5% extended; protests on some liquidated entries; one importer with a CIT case; front-loaded imports in early 2025.

**17. How are defects injected?**
While lines are generated, so duties stay consistent with what the filer declared. Nine types: wrong HTS for a part, near-duplicate parts with different HTS, missing MID, origin different from the part master, duplicate lines, entered value different from invoice, IEEPA line missing, IEEPA line outside its window, missed USMCA claim. Each is logged in `defect_log`.

**18. Why remove `twin_of` from the part master?**
It was the generator's answer key. A client ERP would never carry it, and leaving it in would let a check cheat. Ground truth lives only in `defect_log` and is used only for scoring.

**19. Is the generator deterministic?**
Yes. One seed in `config/synth.yaml` drives Python's `random` and every pandas sample. A test generates twice and compares every table frame for frame. The one external input is the live HTS pull, which is cached.

**20. What failed when you fetched reference data, and what did you do?**
The Census trade API now redirects keyless requests to a missing-key page; two attempts failed, so the code falls back to the UN Comtrade public preview API (and uses Census when a key is set). The CBP CROSS search API returned 403, so ruling numbers were found by web search and read through the single-ruling endpoint. Both are logged in DECISIONS.md.

## C. SQL and warehouse

**21. Describe the warehouse layers.**
`raw` holds the generated tables as delivered; `ref` the researched reference data; `staging` types and cleans (blank MIDs to NULL, HTS8 and chapter derived, IEEPA flag joined); `marts` has dimensions, facts at three grains (tariff row, line, entry) and analysis outputs.

**22. How do you identify IEEPA duty without a label?**
Join `entry_tariff.hts_number` to the IEEPA reference table on the digits of the heading. Real ACE data has no program column, so the reference table is the source of truth. A test checks that every 9903.01 or 9903.02 number in the data is flagged.

**23. What bug did the reference join almost cause?**
Some headings appear on several reference rows (rate changes over time, such as 9903.01.24 at 20% then 10%). Joining directly would duplicate tariff rows and inflate duty. Staging groups the reference table to one row per heading first. The Alteryx guide has a Unique tool at the same step for the same reason.

**24. What grain is each fact table and why three?**
Tariff row (one HTS number on a line), line, entry. Duty is reported at tariff grain, origin and value at line grain, liquidation and deadlines at entry grain. A test checks that duty reconciles across all three.

**25. Why is `end_date` exclusive in the reference table?**
The source documents say when a heading stopped applying ("on or after 2026-02-24"). Storing that date keeps the record faithful; the warehouse adds `end_date_inclusive` for BETWEEN logic. Mixing the two conventions is a classic off-by-one bug.

**26. Why DuckDB?**
A single-file analytical database that runs SQL on parquet with no server, so `make all` works from a clean clone. The SQL is standard enough to transpile to T-SQL for SQL Server or Fabric.

**27. What does the T-SQL transpile prove and not prove?**
A parse test proves syntax only. Semantics were proved by running every file on Azure SQL: the transpile step now patches what SQL Server rejected (see question 55), two files have hand-tuned overrides, and the Azure results reconcile to the local run exactly (question 54).

**28. Write a query for refunds at risk by deadline month.**
Group the triage table by importer, path and `STRFTIME(deadline_date, '%Y-%m')`, sum IEEPA duty, and add `SUM(...) OVER (PARTITION BY importer_id ORDER BY deadline_month)` for a running total. That is `sql/duckdb/40_analytics/02_refund_by_path_deadline.sql`.

## D. Validation

**29. Which checks do you run?**
V01 HTS differs from the part master for parts filed under several codes; V02 missing MID; V03 origin differs from the part master; V04 duplicate lines; V05 entered value vs invoice over 2%; V06 IEEPA line expected but missing; V07 IEEPA line outside its window; V08 USMCA-eligible without SPI "S"; V09 header vs line totals; V10 near-duplicate parts with different HTS. Four more cover the 2026 duty stack: V11 Section 232 goods also charged the forced-labor Section 301 duty; V12 Section 122 duty on an entry outside its dates; V13 a Section 301 cap not applied; V14 the forced-labor Section 301 line missing.

**30. How do you know the checks work?**
Each is scored against the injected `defect_log`: precision (share of flags that are real) and recall (share of real defects flagged). Pooled over all 5,197 planted defects, the 14 checks caught 97.8% with 99.4% precision. The mean per check is precision 0.993 and recall 0.966; it is lower on recall because each check counts equally, so the 18 planted near-duplicate parts weigh as much as the 1,385 missed USMCA claims.

**31. Isn't near-perfect recall suspicious?**
Yes, and I say so in the README: the checks and the generator share the rules, so the score measures implementation correctness, not real-world detection. I added deliberate hard cases so the trade-offs show: 1 to 2 percent undervaluation sits under the 2% tolerance (V05 recall about 0.84) and hyphen re-keyed model codes defeat V10 (recall about 0.72).

**32. Where do the false positives come from?**
Mostly duplicate lines that copy another defect: the copy has a new line number, so the check correctly flags it but the log recorded the defect only on the original. In real work that is a genuine finding, not noise.

**33. How does the fuzzy matching work?**
Normalize descriptions (upper case, strip punctuation, expand abbreviations like ASSY and FRT), score all pairs within an importer with rapidfuzz `token_sort_ratio`, keep pairs at 88 or above whose model codes match, then keep pairs with different HTS. Without the model-code rule it flags 50 pairs at 0.36 precision, because legitimate variants share long stems.

**34. Why does V06 need the USMCA condition, and what bug did you hit?**
A USMCA-claimed Mexican good after 2025-03-07 should have no fentanyl line, so it must not be flagged. My first version wrote `NOT (spi_code = 'S' AND ...)`; with a NULL `spi_code` that evaluates to NULL, which silently dropped every unclaimed Canadian and Mexican line from the check. Recall jumped back to 1.0 after `COALESCE(spi_code, '')`. Three-valued logic is a classic SQL pitfall.

## E. Analytics and rules

**35. How does the rule engine work?**
Rules are an ordered list in `config/refund_rules.yaml`. Each has conditions on liquidation status, days since liquidation, protest filed and CIT action filed, plus an optional deadline (basis date plus days). The engine returns the first match. Unknown condition keys fail on load, and the last rule is a catch-all, which a test enforces.

**36. Walk an entry through the rules.**
A liquidated entry, 120 days past liquidation, no protest, no CIT case: not unliquidated, not within 80 days, not a CIT plaintiff, within 81 to 180 days with no protest, so PROTEST, deadline liquidation date plus 180, about 60 days left. At 200 days it falls to CIT_LITIGATION with a deadline two years after entry.

**37. What is REVIEW_OUTSIDE_WINDOW?**
Entries dated before 2025-02-04 or after 2026-02-23 that still carry an IEEPA heading. That duty was never owed, so it is a filing error to fix by post summary correction or protest, not an IEEPA refund. Some of those protest windows have already closed, which the output shows.

**38. How do you rank the action list?**
Deadline bucket first (due within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then IEEPA duty descending inside each bucket. Today that puts 61 entries due within 7 days, nearly all CAPE entries close to day 80 after liquidation, ahead of a $174K entry due in 15 days, which is rank 62. The same rule runs in Python and in SQL (`ROW_NUMBER()` over a `CASE` bucket), and a test checks the two orders match.

**39. Why rank by deadline before amount?**
Because the cost of missing a deadline is not the same as the cost of filing a week later. If a $1K entry misses its 80-day CAPE cutoff tomorrow, it does not vanish, but it moves to a protest or a CIT case: slower, more expensive per entry, and less certain. A $900K entry due in 15 days loses nothing by waiting a week. Pure dollar ranking would put the $900K first and let the near deadlines lapse; the first version of this project did exactly that within a 30-day bucket, and the entry at rank 1 had 15 days left while 100 entries had 1 to 7. Buckets also match how a filing team plans (this week, this month), and inside a bucket the biggest refund still goes first. The trade-off: inside the 7-day bucket an entry due in 6 days can rank above one due tomorrow if it is larger; at that horizon all of them get filed this week anyway.

**40. How do you avoid double counting across analyses?**
IEEPA duty is recovered through the refund paths, so it is excluded from the drawback base and reported only as context in the USMCA analysis. Each dollar is counted once, in the place it will actually be recovered.

**41. How is the drawback estimate built?**
As a claim ledger: every export shipment is placed on import lines under one provision (unused merchandise, 19 U.S.C. 1313(j)) and one method. Shipments to Canada and Mexico that carry a lot reference take that import line by direct identification, at 99% of the duty paid. Shipments to other countries are matched by substitution on importer and 8-digit HTS (10 digits for "Other" lines), import on or before export and within five years, and the refund is 99% of the lesser of the duty paid per unit and the duty the exported article would pay. Canada and Mexico shipments with no lot reference are sized first-in first-out and kept out of the claimable figure. Quantities are drawn down so no unit is used twice, and a line used one way is closed to the other. Substitution to Canada and Mexico is never counted (19 U.S.C. 1313(j)(4)(A)). The result is $2.3M claimable, and questions 67 to 69 go through the limit and the bridge from the earlier figures.

**42. What does the scenario model assume?**
Baseline is today's duty stack: every line of the 12 months ending on the analysis date is re-priced with the stack in force on that date (column 1 duty, China Section 301, the 2026 Section 301 actions and Section 232; the Section 122 surcharge has ended), and landed cost adds the allocated MPF. A scenario adds a rate by country and/or chapter, optionally exempting USMCA-claimed lines, or re-applies the IEEPA schedule as of a date, including the 15% top-up computed from each line's actual base rate. Quantities do not respond to price; it is a first-order cost view.

## F. Design and limitations

**43. Why put rules in YAML instead of code?**
The rules changed several times in 2026 (Phase 2, Phase 3, court orders). Keeping each rule with its source URL and confidence lets a reviewer audit it and lets me update it without touching code. The same idea is in the Fabric layout: rules as a table.

**44. Why fix the analysis date instead of using today?**
Reproducibility: the same inputs give the same action list and the README numbers can be checked. Changing the date is one line in the YAML; here the synthetic liquidation status also depends on it, so the rebuild runs from `make synth`.

**45. Why render the README and memo from templates?**
So the numbers cannot drift from the outputs. The renderer fails on an unknown placeholder and a test checks the README headline numbers against `metrics.json`.

**46. What would change with real client data?**
Inputs would come from ACE reports (entry summary line and tariff detail) and the client's ERP, so staging would grow type and code-list cleaning. I would add Section 232 and the IEEPA product exemptions, refund interest, and real liquidation and protest status from ACE instead of estimates.

**47. What are the main limitations?**
Synthetic data, with no filing history. Section 232 is modeled only from 2026-02-24 (auto parts) and 2026-04-06 (metals), so 2025 entries carry IEEPA duty on goods that were Section 232 goods then; IEEPA carve-outs, FTZ and per-year MPF are not modeled. The CAPE class phase is ordered but not yet open and can be appealed; the court accrual date is unsettled; refund interest is not estimated. Two correction routes are inferences at medium confidence. In drawback, the exported-article side of the lesser-of limit follows a CBP FAQ (medium), and the claim assumes unused goods in the same condition without documentary proof. For Section 122 there is no refund process: the page is a calendar, a protest is marked low confidence, and the appeals court's stay order was read from a copy that is not the court's own (medium).

**48. What would you test next?**
Property tests on the rule engine (every entry gets exactly one path, deadlines never before the basis date), a regression test that pins the action list for the seed, and a check that every rule in the YAML is reachable by some entry.

## G. Microsoft stack

**49. How would you build this in Power BI?**
Load the star schema from `exports/powerbi/`: three facts (line, tariff row, refund) and seven dimensions, single-direction many-to-one relationships, an inactive relationship from the refund deadline to the date table used through `USERELATIONSHIP` for the deadline view. The guide lists every DAX measure and the totals to reconcile to.

**50. And in Alteryx?**
Inputs, a Formula to strip dots from headings, a Unique on headings, a Join to the tariff rows, Summarize to entry, Filter on duty above zero, Join to the header and importer, Formula for days since liquidation and for the path (same order as the YAML), Formula for the route and deadline bucket, Summarize, then Sort by bucket and duty with a Record ID for the rank, and Output. The guide gives the expected record count after each tool.

**51. What does the Power Automate flow add?**
A control: refund entries at or above a threshold go to a reviewer through an approval in SharePoint and Outlook before anyone files, entries with data quality flags go back to the data team first, and unanswered approvals escalate. Thresholds and recipients sit in a settings list, and the approval history is the audit trail.

**52. Why a managed identity for Data Factory instead of keys or a password?**
Nothing to store, leak or rotate. The factory's system-assigned identity lives and dies with the factory; Azure issues it short-lived tokens. Access is granted where the data is: an Azure role (Storage Blob Data Contributor) on the storage account, which does not accept shared keys at all, and a contained database user in Azure SQL with only read, write, DDL and EXECUTE rights. The linked service JSON in git holds a server name and `authenticationType: SystemAssignedManagedIdentity`, so committing it exposes nothing. The only secret in the project is the SQL admin password the deployment script uses, generated once and kept in a gitignored `.env`.

**53. Why land raw data in staging tables before transforming it?**
The raw tables are an exact, all-text copy of the files, so a failed or questioned transform can be rerun or audited without going back to the source, and the load and the logic fail separately: a bad file fails the Copy, a bad rule fails the procedure. Typing happens in one place (the staging SQL), the same SQL as locally, so DuckDB and Azure SQL apply identical casts. Each Copy truncates its table first, so reruns are idempotent. It is also cheaper: Copy is billed per DIU-minute, and the heavy work runs inside the database the client already pays for.

**54. How did you prove Azure gives the same answer as your laptop?**
This describes the 2026-11-22 dataset, which is what was deployed; the Azure resources have since been deleted and the files are kept as a dated record (D067). `azure_deploy/reconcile.py` reads `outputs/metrics.json` from the local run, without recomputing anything, and queries the Azure SQL marts: entries, lines, total duty, IEEPA entries, lines and duty, entries and duty for each of the seven recovery paths and four routes, the within-90-days total, and exceptions per check. Money is compared to the cent with `Decimal`, counts exactly. The ADF data flow's line table is reconciled the same way (15,458 lines with IEEPA duty, $79,209,927.04): 41 of 41 figures match. Before that, a local test proves the SQL version of the rules agrees with the Python engine on every one of the 3,808 entries, so a mismatch in Azure would point at the platform, not the logic.

**55. What broke when the transpiled T-SQL first ran on SQL Server?**
It all parsed; several things did not run. `CREATE OR REPLACE TABLE ... AS` became `SELECT INTO`, which fails on a rerun (Msg 2714, object exists), so the transpile step now emits `DROP TABLE IF EXISTS` first. `CREATE OR ALTER TABLE` does not exist (Msg 156). `CASE ... THEN TRUE` came out as `THEN (1 = 1)`: T-SQL has no boolean values, only predicates (Msg 102), so it is `CAST(1 AS BIT)` now. Date plus `INTERVAL` passed through untranslated (Msg 102), now `DATEADD`. Two files got hand-tuned overrides: the date dimension (`GENERATE_SERIES` only counts integers, and there is no `ISODOW`, Msg 155) and V06 (`STRING_AGG(DISTINCT ...)` is not allowed; sqlglot silently dropped the DISTINCT). Lesson: a parse test proves syntax, only execution proves semantics.

**56. How did you keep the Azure bill down?**
A free account with $200 of credit, and a target under $5. Azure SQL uses the free offer (serverless, auto-pauses after an hour idle, and set to pause rather than bill when the monthly free allowance runs out). A $10 monthly budget on the resource group emails at 50% and 100% of actual spend and at 100% forecast. No always-on compute: the data flow cluster starts for the run and stops after it, copies use the minimum 2 DIUs, no data flow debug session was ever started, and the pipeline ran only as many times as needed to prove it. Storage holds about 15 MB. Everything sits in one resource group, so `azure_down.sh` removes it all in one command. The estimate is in `docs/azure_deployment.md`.

**57. What is LINQ, and what does your C# check do with it?**
Language Integrated Query: SQL-shaped queries over in-memory collections in C#. `from l in lines join p in parts on l.PartKey equals p.PartKey where l.CountryOfOrigin != p.OriginCountry orderby ... select new ExceptionRow(...)` is check V03: join each entry line to the ERP part master and keep lines whose declared origin differs. Execution is deferred until the query is enumerated (`.ToList()` runs it once), and the join builds a hash lookup, so it is linear, not a nested loop. Money is `decimal`. A pytest test requires the C# output to equal the SQL check row for row (621 rows).

**58. A court order changed the refund rules on a Friday. What did you do?**
On 2026-12-18 the Court of International Trade ordered class relief: importers without their own case no longer need to sue for entries liquidated more than 80 days ago, and wait for CBP to open CAPE Phase 3 to them. I read the order, added one rule to the YAML ahead of the protest and court rules, and reran. To show the effect of the rule alone I ran the triage twice on the same data and date, with and without it: 1,536 entries and $29.2M moved off the protest and court routes, and total IEEPA duty was identical in both runs. Because the government reserved its appeal rights, each moved entry keeps its earlier route and deadline as a fallback.

**59. Why is the class route separate from "Claim in CAPE"?**
Because nothing can be filed for it yet. CBP has 60 days from the order to program CAPE and 30 more to give notice. A route name should say what the client does this week; for these entries that is prepare the declaration, confirm ACH enrollment and keep the fallback dates, not file.

**60. How do you price a line under the 2026 tariffs?**
One function, `Stack.layers_for`, takes the product, origin, entry date, column 1 rate and whether USMCA was claimed, and returns the Chapter 99 rows in reporting order. The rules are in `config/tariff_stack.yaml`: windows, flat rates by country, caps that include the column 1 rate, and exemptions tested in order. Section 232 is decided by product from CBP's own lists and switches Section 122 and the 2026 Section 301 duties off. Thirty-two hand-worked examples are its tests.

**61. What is a cap that includes the column 1 rate?**
For EU and Taiwan goods the forced-labor Section 301 duty tops the column 1 rate up to 10% (12.5% for Japan, Korea and Switzerland). A lamp with a 6% base rate from Germany pays 4% more; a sweater at 16.5% pays nothing extra and files the zero-duty heading. Section 232 auto parts from Japan, the EU and Korea work the same way at 15%, so one small function prices both.

**62. How did you add six months of data without changing the published numbers?**
The original date range runs on the original random stream; the new months run on a second stream and the new planted defects on a third, so no new draw can shift an old one. Before changing the generator I recorded a fingerprint of every original entry, line, tariff row, invoice and export, and a test compares it on every run. IEEPA duty is still $79.2M to the cent.

**63. Where did the Chapter 99 headings come from, and how were they checked?**
From the CBP CSMS message and Federal Register notice that create each one, cached in the repo. A script locates each of the 87 new headings in the cached document for its program, and a test parses CBP's forced-labor message and requires each economy's rate to equal the rules file. The live HTS could not be queried that day (the API refused requests), and the reference table says so in a column.

**64. You found a filing error. What happens next?**
It depends on which way the duty moves and where the entry is. Before liquidation and inside the window, a post summary correction: the last day is the earlier of 300 days after entry and 15 days before scheduled liquidation. After liquidation an overpayment needs a protest within 180 days and an underpayment a prior disclosure. A USMCA claim that was not made is a 19 U.S.C. 1520(d) claim within a year of importation, never a PSC. On this data: $1.78M of overpaid duty can still be recovered and $1.85M of underpaid duty still has to be put right, on 1,662 entry lines. Another 514 lines need a correction that changes no duty, and 1,193 can no longer be corrected on the entry and are fixed at source. 153 lines have a filing deadline within 30 days, 109 of them with duty at stake.

**65. How do you size a correction?**
Price the line twice with the duty stack engine, as filed and with the one field corrected, and take the difference. Plus is an overpayment, minus an underpayment. IEEPA duty is left out because it is recovered through CAPE, and a PSC cannot be used to ask for it.

**66. Why does the order of filings matter?**
CBP asks that a PSC for any other issue be filed before a CAPE declaration, and an accepted declaration sets an unliquidated entry to liquidate 45 days later, which shortens the PSC window. The list flags 55 PSC lines on entries that also have a CAPE claim.

**67. Substitution or direct identification: how do you choose?**
They are two methods inside one provision, unused merchandise. Direct identification claims the duty paid on the actual units and has no lesser-of limit, but you must show which import the exported units came from. Substitution lets any import of the same 8-digit HTS stand in, so you can designate a higher-duty line, but the refund is capped by the export's value and an export to Canada or Mexico does not count. An entry line can only be used one way. On this data: $2.3M of duty drawback is claimable on re-exported goods: $1.7M by substitution on exports outside Canada and Mexico and $555K by direct identification of lot-traced shipments to Canada and Mexico. Another $188K needs inventory records first.

**68. What is the lesser-of limit, and how sure are you of your implementation?**
A substitution refund is at most 99% of the lesser of the duty paid on the import, averaged per unit over the entry line, and the duty the exported article would pay if imported (19 CFR 190.32(b)). The regulation does not say how to compute the second amount. I follow CBP's FAQ, which describes a limit by value, and apply the import line's duty rate to the export's unit value. That is marked medium confidence in the rules file. It binds on 43% of substitution designations and holds back $366K.

**69. Your drawback figure changed twice. Why should I trust this one?**
Each change is a rule I had missed, and the bridge shows each one in dollars. The first published estimate was $2.2M: the lesser-of limit takes off $518K, designating by recoverable duty instead of duty paid adds $24K, the no-split rule takes off $3K, and direct identification of lot-traced shipments to Canada and Mexico adds $555K, which gives $2.3M. What I still would not claim without more evidence is stated too: $188K needs inventory records, and $766K of it sits on 476 entries that still have an IEEPA refund to claim, which CBP wants filed in CAPE first, and $177K on lines with an open correction.

**70. Can importers get Section 122 duty back?**
Not through any process that exists today, unless they are one of three plaintiffs. The Court of International Trade held the surcharge unlawful on 2026-05-07 and ordered refunds for the State of Washington and two companies only; the Federal Circuit stayed that judgment on 2026-06-11. So I do not count this duty as recoverable. I list it as in dispute with the dates that keep a refund possible. $9.9M of Section 122 duty on 1,214 entries is in dispute and none of it has liquidated yet: the first is scheduled for 2027-01-01, and 119 entries ($863K) liquidate within 30 days.

**71. What can an importer do about it now, and how sure are you?**
Before an entry liquidates, ask CBP to extend liquidation (medium: it is CBP's decision). After liquidation, a protective protest within 180 days (low: the date is firm, the effect is disputed). A court action within two years of the deposit (medium: relief so far went only to importers that sued). Or drawback, which returns 99% on exported goods whatever the courts decide (high). A further $202K on 100 entries was charged outside the surcharge's dates. That is a filing error, never owed, and the correction router already lists it.

