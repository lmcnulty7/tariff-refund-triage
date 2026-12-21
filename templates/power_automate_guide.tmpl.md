# Power Automate guide: approval flow for high-value refund entries

Route every IEEPA refund entry at or above a review threshold to a reviewer before the CAPE Declaration or protest is filed. With the synthetic data and a 50,000 USD threshold this selects **{{pa_high_value_entries}} entries ({{pa_high_value_duty}})**. Build it in Power Automate (cloud) with SharePoint and Outlook (Office 365). **All entry-level data is synthetic.**

## 1. SharePoint list: `IEEPA Refund Review`

Create a list with these columns (import `outputs/refund_action_list.csv` with "Create list from CSV", then adjust types):

| column | type | from |
|---|---|---|
| Title | single line | `entry_number` |
| Importer | choice (the three company names) | `importer_name` |
| Route | choice: Claim in CAPE, Wait for CAPE class phase, File protest, File at CIT, Review filing first | `route` |
| PathId | single line (detail, for the filing team) | `path_id` |
| Rank | number | `rank` (deadline first, then dollars) |
| IeepaDuty | currency | `ieepa_duty` |
| DeadlineDate | date | `deadline_date` |
| DaysRemaining | number | `days_remaining` |
| DqFlags | single line | `dq_review_flags` (codes, used by the flow) |
| Issue | single line | `issue` (the same flags as plain phrases, shown to the reviewer) |
| Action | multiple lines | `action` |
| ReviewStatus | choice: Pending, Approved, Rejected, Needs data fix (default Pending) | new |
| Reviewer | person | new |
| ReviewComment | multiple lines | new |
| ReviewedOn | date and time | new |

Also create a SharePoint list `Refund Review Settings` with one item: `ThresholdUSD = 50000`, `ReviewerEmail`, `EscalationEmail`. Keeping these in a list (not in the flow) lets the business change them without editing the flow.

## 2. Flow: `IEEPA refund approval`

Trigger: **SharePoint: When an item is created** (site, list `IEEPA Refund Review`).

1. **Get items** from `Refund Review Settings` (Top Count 1). Initialize variables `threshold` (float) = `first(body('Get_items')?['value'])?['ThresholdUSD']`, `reviewer` (string), `escalation` (string).
2. **Condition**: `IeepaDuty` is greater than or equal to `threshold`.
   - **No**: Update item `ReviewStatus = Approved`, `ReviewComment = "Below threshold, auto-approved"`. End.
3. **Yes**: **Condition**: `DqFlags` is not empty.
   - Yes: Update item `ReviewStatus = Needs data fix`; **Send an email (V2)** to the data team with the entry number and flags. End. (Data quality exceptions must clear before filing, because a refund claimed on a duplicate or misdated line would be wrong.)
4. **Start and wait for an approval** (type: Approve/Reject, first to respond).
   - Title: `IEEPA refund review: @{triggerOutputs()?['body/Title']} (@{formatNumber(triggerOutputs()?['body/IeepaDuty'],'C0','en-US')})`
   - Assigned to: `reviewer`
   - Details (markdown): importer, route, issue, deadline, days remaining, action text, link to item.
   - Settings > Timeout: `P3D` (three days). Configure the next step to run after **has timed out** for escalation.
5. **Switch** on `outcome`:
   - `Approve`: Update item `ReviewStatus = Approved`, `Reviewer`, `ReviewComment = responses comments`, `ReviewedOn = utcNow()`. Send email to the filing team: "File CAPE Declaration / protest for entry X".
   - `Reject`: Update item `ReviewStatus = Rejected` with comments.
6. **Escalation branch** (runs after timeout): Send email to `escalation` with high importance; subject includes `DaysRemaining`. If `DaysRemaining` is 10 or fewer, also post to the team channel (Teams: Post message in a chat or channel).

## 3. Daily deadline reminder (scheduled flow)

Trigger: **Recurrence**, daily 07:00. **Get items** with filter query `ReviewStatus eq 'Pending' and DaysRemaining le 30`. **Create HTML table** from the results sorted by `Rank` (columns Title, Importer, Route, IeepaDuty, DeadlineDate). **Send an email (V2)** to the reviewer group with the table. `DaysRemaining` is static in the list, so either recompute it in the flow with `div(sub(ticks(item()?['DeadlineDate']),ticks(utcNow())),864000000000)` or refresh the list from a new export each week.

## 4. Test plan

| test | input | expected |
|---|---|---|
| Below threshold | an item with IeepaDuty 12,000 | auto-approved, no approval sent |
| DQ flag | an item at or above threshold with DqFlags `V04_DUPLICATE_LINE` | Needs data fix, data team emailed |
| Approve | an item at or above threshold, no flags, reviewer approves | Approved, filing team emailed |
| Timeout | approval not answered within the timeout (use `PT5M` while testing) | escalation email sent |
| Volume | import all rows of `outputs/refund_action_list.csv` | {{pa_high_value_entries}} items at or above 50,000 USD in the full triage; the 500-row action list contains the most urgent subset |

## 5. Controls worth mentioning

- Segregation of duties: the person who prepares the CAPE Declaration is not the approver.
- Audit trail: the SharePoint version history plus the approval record show who approved what, when.
- Thresholds and recipients in a settings list, not hard-coded.
- The flow never files anything with CBP; it gates the human filing step.
