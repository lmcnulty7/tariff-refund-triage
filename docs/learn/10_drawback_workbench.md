# Walkthrough 10: the drawback workbench

All entry and export data is synthetic. Figures are from the run with analysis date 2026-12-20. The rules, the sources and four worked examples are in [../domain/06_drawback.md](../domain/06_drawback.md).

## What this module does

It turns "how much drawback might there be" into a claim ledger: every export shipment placed on specific import lines, under a provision and a method, with the refund and what stands in its way. Result: $2.3M of duty drawback is claimable on re-exported goods: $1.7M by substitution on exports outside Canada and Mexico and $555K by direct identification of lot-traced shipments to Canada and Mexico. Another $188K needs inventory records first.

The first published estimate was $2.2M: the lesser-of limit takes off $518K, designating by recoverable duty instead of duty paid adds $24K, the no-split rule takes off $3K, and direct identification of lot-traced shipments to Canada and Mexico adds $555K, which gives $2.3M.

## Files

| File | What it is |
|---|---|
| `config/drawback_rules.yaml` | Provision, the two methods, windows, the lesser-of limit, the Canada and Mexico rules, notice and bond rules, sequencing. A source and a confidence per rule |
| `src/analytics/drawback.py` | `import_lines`, `Ledger` (three designation passes), `run`, `bridge`, `compare_orders`, `add_flags`, `proof_gaps`, `calendar` |
| `tests/test_drawback.py` | Hand-worked amounts, window edges, the no-split rule, reconciliation of every output |
| `src/synth/generate.py` | Each export keeps the import line it was picked from; a share is blanked from its own random stream |

## Provision and method are two fields

The first version called substitution a claim type. It is not. The provision is why the refund is due: here, unused merchandise (19 U.S.C. 1313(j)). The method is how the import is tied to the export: direct identification (the exported units are the imported units) or substitution (other goods of the same 8-digit HTS stand in). The ledger carries both columns on every row.

## Step 1: what can be designated (`import_lines`)

Formal-entry lines with a quantity whose claim deadline (import date plus 5 years) has not passed. `duty_per_unit` is per unit averaging: the line's eligible duty divided equally over its units. Eligible duty is column 1 duty plus every program whose `drawback_eligible` flag is true in `config/tariff_stack.yaml`, so the question "which duty comes back" has one answer for the whole project. IEEPA duty is out (the refund routes recover it) and so is Section 232 duty (it comes back, if at all, on manufacturing claims).

## Step 2: three passes over the shipments (`Ledger`)

1. **Direct identification by lot.** Shipments to Canada or Mexico that carry a lot reference take exactly that import line. Refund: 99% of the duty paid on the units. No lesser-of limit.
2. **Substitution.** Shipments to every other country take import lines with the same match key (8 digits, or 10 under an "other" description). Refund per unit: the smaller of the duty paid per unit on the import and the import's duty rate times the export's unit value.
3. **First-in first-out.** Canada and Mexico shipments with no lot reference are traced to the oldest units of the same part. These rows are marked "needs inventory records" and stay out of the claimable figure, because the accounting methods of 19 CFR 190.14 need every receipt and withdrawal on record.

Two guards run through all three: a line used for direct identification is closed to substitution and the reverse (19 CFR 190.51(a)(3)), and a line's designated quantity never exceeds what was imported.

## Why Canada and Mexico are different

Substitution to a USMCA country does not count as an exportation (19 U.S.C. 1313(j)(4)(A)). That is why the second published figure dropped those shipments. But a good exported to Canada or Mexico in the same condition as imported is eligible under (j)(1) in full, outside the USMCA lower-of-two-duties limit (19 CFR 182.45(b)). So the same shipments come back by the other method, if the importer can show which import each one came from. 1,230 of the 1,633 Canada and Mexico shipments carry a lot reference; 492 of those lots paid no eligible duty (for example goods entered free under USMCA), so there is nothing to claim on them.

## The lesser-of limit, and one honest gap

19 CFR 190.32(b) caps a substitution refund at 99% of the lesser of the duty paid on the import and the duty the exported article would pay if imported. The regulation does not say which rate and value give the second amount. CBP's FAQ describes it by value: the refund is limited by the value of the substituted goods when lower than the value of the import. The engine applies the import line's duty rate to the export's unit value. This is marked medium confidence in the rules file. It matters: the limit binds on 43% of substitution designations and holds back $366K.

## The designation choice (`compare_orders`)

In substitution the claimant selects the import. First-in first-out and low-to-high are not choices here; they are inventory methods for direct identification. The ledger picks, for each shipment, the line with the highest recoverable duty per unit. It is a rule of thumb, not an optimum: a test builds a two-line case where taking the older line first recovers more. On the full data the difference between choices is large, which is the point of showing it:

| Designation choice | Claimable | By substitution | By direct identification |
|---|---:|---:|---:|
| Substitution by highest recoverable duty; lots to Canada and Mexico | $2.3M | $1.7M | $555K |
| Substitution by earliest expiry; lots to Canada and Mexico | $1.4M | $801K | $555K |
| Direct identification wherever a lot is known; substitution for the rest | $1.4M | $449K | $982K |

## What stands in the way (`add_flags`, `proof_gaps`)

| Proof gap | Designations | Shipments | Drawback affected | What to do |
|---|---:|---:|---:|---|
| IEEPA refund to claim first | 879 | 715 | $766K | File the CAPE declaration for the entry before designating it on a drawback claim. |
| Lot reference missing | 497 | 403 | $188K | Show the import by inventory records under a 19 CFR 190.14 accounting method (all receipts and withdrawals), or recover the receipt lot from warehouse records. |
| Import line has an open correction | 134 | 127 | $177K | Settle the correction first; the duty paid on the line, and so the claim, may change. |

The first is sequencing. CAPE does not accept an entry tied to a drawback claim, so an entry that still has an IEEPA refund goes through CAPE first. The correction router adds the earlier step: a post summary correction goes before the CAPE declaration. Order of work on one entry: correction, CAPE, drawback.

## Claim deadlines

No claim deadline falls before 2029-01-02: the data starts in 2024-01 and a claim may be filed up to five years after import. The calendar output is there so that on real data, value near its deadline goes first.

## Questions to expect

- "Why did your drawback number change twice?" The first figure counted every export. The second removed Canada and Mexico because substitution there is not an exportation. This one adds the lesser-of limit, which the earlier figures ignored, and brings Canada and Mexico back by direct identification where a lot reference exists.
- "Substitution or direct identification?" Direct identification gets the duty on the actual units and has no lesser-of limit, but needs the link to the import. Substitution lets you choose a higher-duty import of the same 8-digit HTS, but is capped by the export's value and is not available for Canada and Mexico. A line can only be used one way.
- "Can you claim drawback on IEEPA duty?" The fentanyl orders bar it. The reciprocal duties were eligible, but the refund routes return 100% with interest, so this project leaves all IEEPA duty out of the base and files CAPE first.
- "What would a real claim need that this does not have?" Proof of export per shipment, inventory records for fungible goods, the notice of intent or a waiver, a bond for accelerated payment, the merchandise processing fee calculation, and the history of what has already been designated.
