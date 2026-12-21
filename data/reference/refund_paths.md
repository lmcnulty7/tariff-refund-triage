# IEEPA refund paths (as of 2026-11-22, with the 2026-12-18 class order added on 2026-12-20)

**Update, 2026-12-20.** The Court of International Trade's class relief order of 2026-12-18 (Freestyle World, Slip Op. 26-156, https://www.cit.uscourts.gov/sites/cit/files/26-156.pdf) puts a new rule ahead of rows 5 and 6 of the decision table below: an entry liquidated more than 80 days ago, whose importer has no court case of its own, is a class member's "CAPE Phase 3" entry. CBP must reliquidate it once a CAPE declaration is accepted; CBP has 60 days to program CAPE and 30 more to give notice; individual claims are tolled; the government reserved its appeal rights. The protest and CIT rows remain as the fallback. The rest of this page is as researched on 2026-11-22.

Machine-readable version: `config/refund_rules.yaml`. Sources: `docs/_sources/refunds.md`. Applies only to entries that carried an IEEPA Chapter 99 line, entered 2025-02-04 through 2026-02-23 [4][5].

## Decision table

Rules run top to bottom; the first match wins. "Days" means days since liquidation on the analysis date.

| # | Path id | Entry condition | Deadline | Action |
|---|---|---|---|---|
| 1 | CAPE_PHASE_1 | Unliquidated, extended or suspended | None published; becomes row 2 once liquidated | File a CAPE Declaration in the ACE Portal; confirm ACH refund enrollment [6][7] |
| 2 | CAPE_PHASE_1_RECENT_LIQ | Liquidated, 0 to 80 days, no protest | Liquidation + 80 days | File a CAPE Declaration before day 80 [6] |
| 3 | CAPE_AFTER_PROTEST_WITHDRAWAL | Liquidated, 0 to 80 days, IEEPA protest on file | Liquidation + 80 days | Withdraw the IEEPA-only protest, then file CAPE [7] |
| 4 | CAPE_PHASE_3_CIT_PLAINTIFF | Liquidated over 80 days (incl. finally liquidated), importer has a CIT action | None | Get the importer-specific reliquidation order, file Phase 3 CAPE [20][23] |
| 5 | PROTEST | Liquidated 81 to 180 days, no protest, no CIT action | Liquidation + 180 days | Protective protest under 19 U.S.C. 1514 and file a 1581(i) action [14][21] |
| 6 | CIT_LITIGATION | Liquidated over 80 days with a protest on file, or over 180 days; no CIT action | Entry date + 730 days (deposit proxy) | File a 28 U.S.C. 1581(i) action, then CAPE Phase 3 [16][22] |
| 7 | NOT_ELIGIBLE | Anything else | n/a | Manual review (data issue) |

## Paths

**CAPE, Phases 1 and 2 (rows 1 to 3).** CAPE is CBP's Consolidated Administration and Processing of Entries function in ACE [6]. Phase 1 went live 2026-04-20 for unliquidated entries and entries liquidated within the prior 80 days [7][9]. The 80-day cutoff keeps processing inside CBP's 90-day voluntary reliquidation window under 19 U.S.C. 1501 [6]. Phase 2 (2026-06-29) added reconciliation-flagged entries (types 01, 02, 06) with no type 09 on file, under the same rules [6]; later deployments added warehouse withdrawals (types 31, 32, 34, 38) [8]. The filer uploads a CSV of up to 9,999 entry numbers through the ACE Portal; ABI cannot be used [8]. Only the importer of record or the broker that filed the entries may file; attorneys may not [6]. A Post Summary Correction may not be used to request an IEEPA refund [8]. Extended, suspended and under-review entries are accepted but keep their status, and the refund issues at liquidation [8]. Accepted unliquidated entries liquidate 45 days after acceptance; liquidated entries reliquidate the next business day [7]. Refunds include 19 U.S.C. 1505 interest and generally issue 60 to 90 days after acceptance, by ACH only [6][7]. CAPE rejects entries on an open or suspended protest; an IEEPA-only protest within 80 days of liquidation can be withdrawn so the entry can go into CAPE [7]. Excluded: type 09, entries on a drawback claim, types 21/22, non-ACE entries, AD/CVD entries pending liquidation [8].

**CAPE Phase 3 (row 4).** Opened 2026-10-06 on a rolling basis for plaintiffs in pending CIT IEEPA cases, covering entries more than 80 days past liquidation, including finally liquidated ones, under importer-specific reliquidation orders patterned on Judge Eaton's mid-July 2026 order [19][20][23]. CBP issued no CSMS and did not update cbp.gov for Phase 3 [23]; the cbp.gov page still lists final-liquidation entries as a later deployment [6].

**Protest (row 5).** A protest is due within 180 days after liquidation [14]. The CIT has held that collecting IEEPA duties is not a protestable Customs decision, so jurisdiction lies under 28 U.S.C. 1581(i), not 1581(a), and liquidation of IEEPA entries is not final under 1514 [11]. Practitioners still recommend protective protests because they are cheap and do not prejudice a CIT case [21], while CBP treats CAPE, not protests, as the refund mechanism [26]. The model therefore pairs the protest with a 1581(i) filing.

**CIT litigation (row 6).** 1581(i) actions must be filed within two years after the claim accrues [16]. Accrual is unsettled (deposit, liquidation or the decision date) [26]; this model uses the deposit date, proxied by entry date, which gives an earliest deadline of 2027-02-04 [22][23]. Non-plaintiffs with finally liquidated entries are locked out of CAPE while the government appeals Judge Eaton's universal order, arguing Trump v. CASA bars relief to non-parties [25][23]. The CIT certified an importer class in Freestyle World on 2026-10-08 (payments 2025-02-01 to 2026-02-19; excludes Brazil and India IEEPA orders and anyone who sued separately), but no class-wide refund order has issued [23][24]. About 3,700 to 4,000+ refund suits were pending by August to October 2026 [21][24].

**Interest.** 19 U.S.C. 1505(c) pays interest on excess deposits from deposit to liquidation or reliquidation [13]; CAPE includes it in the refund [6].

## What changed over time

| Date | Event |
|---|---|
| 2025-02-04 | First IEEPA duty (China fentanyl, EO 14195) applies [5] |
| 2025-12-15 | CIT (AGS, Slip Op. 25-154) refuses to suspend liquidation, relying on the government's statement that it will not oppose reliquidation and refunds with interest [11] |
| 2026-02-20 | Supreme Court: IEEPA does not authorize tariffs (6-3) [1]; EO 14389 "Ending Certain Tariff Actions" signed [3] |
| 2026-02-24 | CBP stops collecting IEEPA duties (CSMS 67834313) [4]; Section 122 10% surcharge starts, not refundable through CAPE [28][20] |
| 2026-03-04 | CIT (Atmus Filtration, Judge Eaton) orders liquidation or reliquidation without IEEPA duties; immediacy suspended 2026-03-06 [27] |
| 2026-04-20 | CAPE Phase 1 live [7] |
| 2026-06-02 | Government appeals the universal order as to non-litigants [25] |
| 2026-06-29 | CAPE Phase 2 (reconciliation-flagged entries) [6] |
| 2026-07 (mid) | CIT orders reliquidation of plaintiffs' entries liquidated over 80 days [22][29] |
| 2026-10-06 | CAPE Phase 3 for CIT plaintiffs [19][20] |
| 2026-10-08 | Freestyle World class certified [23][24] |

## Unconfirmed

- Phase 3 launch and scope come from law firm and broker alerts citing CBP court declarations, not a CBP notice (medium).
- Date of the July reliquidation order: 2026-07-15 per [22][29], 2026-07-17 per [20].
- 1581(i) accrual date; 730 days from entry date is a conservative proxy (medium).
- Whether CBP will ever accept entries 81 to 180 days past liquidation in CAPE without litigation (not announced).
- Federal Circuit outcome on non-litigant relief and any appeal of class certification (pending as of the latest sources, October 2026).
- Whether Brazil and India IEEPA duties are refunded through CAPE like the others (a March 2026 CIT ruling was reported in search results but not fetched; low).
- 314 days to liquidation is CBP's ACE cycle per its PSC page [17], not statute (medium).

Numbered references are listed in `docs/_sources/refunds.md`.
