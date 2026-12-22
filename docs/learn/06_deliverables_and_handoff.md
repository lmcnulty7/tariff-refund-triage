# 06 Deliverables and handoff: `src/deliver`, `templates/`, `app/`, `exports/powerbi`, `handoff/`, `csharp/`, `src/azure_deploy`

> **Figures and line references.** The figures in this walkthrough are from the current run (analysis date 2026-12-20, `outputs/metrics.json`), except the Azure section, which is a dated record of the 2026-11-22 dataset (DECISIONS.md D067) and says so. File and line references such as `metrics.py:47-64` were written against the 2026-11-22 code (git tag `v1-2026-11-22`) and have shifted since; use them to find the function by name. The pages added in round 2 (corrections, drawback, Section 122) are covered in walkthroughs 09 to 11.

## What this module does

- Turns `outputs/` into things people read: a static site with a home page, four topic pages (corrections, drawback, Section 122, IEEPA refunds) and a full report (plotly), a two-page Streamlit app, a client memo, a one-pager, the README, and `SOURCES.md`.
- Puts plain language on everything a reader sees: company names instead of `IMP-A`, a handful of routes instead of eight path ids, short phrases instead of check ids. The data keeps the codes.
- Exports the warehouse as a Power BI star schema (CSV and parquet) with exact expected totals, and renders build guides for Power BI, Alteryx and Power Automate.
- Ran the pipeline on Azure for real on the 2026-11-22 dataset (ADLS Gen2, Azure SQL, Data Factory, reconciled exactly to that local run; the resources were deleted before the repo was published) and reproduces one validation check in C# with LINQ. Fabric stays a reference layout.
- Every number in prose comes from `outputs/metrics.json` through templates, so docs cannot drift from the data. All entry-level data is synthetic and every deliverable says so.

## `src/common/labels.py`

**What it does.** The one place that turns codes into words: `IMPORTER_NAMES`, `ROUTE_OF_PATH` with `ROUTE_ORDER` (`labels.py:13-25`), and `CHECK_PHRASES` (`labels.py:28-39`), plus `route()`, `issue_text()` and `count_word()`.

**The reader routes (D040, D081).** The detailed paths collapse to what a client does next:

| route | paths |
|---|---|
| Claim in CAPE | CAPE_PHASE_1, CAPE_PHASE_1_RECENT_LIQ, CAPE_AFTER_PROTEST_WITHDRAWAL, CAPE_PHASE_3_CIT_PLAINTIFF |
| Wait for CAPE class phase | CLASS_MEMBER_CAPE_PHASE_3 (added 2026-12-20 for the class relief order) |
| File protest | PROTEST (fallback only since the order) |
| File at CIT | CIT_LITIGATION (fallback only since the order) |
| Review filing first | REVIEW_OUTSIDE_WINDOW, NOT_ELIGIBLE |

Phase 3 for the importer with its own case sits under "Claim in CAPE" because the action is the same (file a CAPE Declaration). The class entries get their own route because nothing can be filed for them yet. NOT_ELIGIBLE never fires on this data; if it did, a person should look, so it maps to review.

**Why it lives in `src/common/` and not in `deliver/`.** `analytics/refund_triage.py` writes `importer_name`, `route` and `issue` into the triage output, so the labels must be importable by analytics without depending on the deliverables layer. The data keeps `importer_id`, `path_id` and `dq_review_flags` next to them, so joins, filters and tests stay exact.

## `src/deliver/metrics.py`

**What it does.** `build()` (`metrics.py:47-64`) merges `analytics_metrics.json`, `validation_summary.json` and `refund_triage_entries.csv` into `outputs/metrics.json`, and `text_values()` (`metrics.py:67` onward) produces 492 formatted strings keyed for templates.

**Names, wayfinding and tables (D107).** Three more rules, each tested on every page in `tests/test_wayfinding.py`:

- *One name per page.* `PAGE_NAMES` in `report.py` is the only place a page is named. The menu, the home card, the heading, the browser title, the trail, every link to the page and the README take the name from it. The site name is "Trade Duty Recovery Workbench"; every other heading is in sentence case.
- *Every link lands, and there is a way back.* Each link resolves to a file and each anchor to an id. The menu marks exactly one item. No page is reachable only through the menu: the home page links to all the others. A wrong address gets `site/404.html`, which `deliver.site` builds with links that start at the site root, because it is served at whatever wrong address was asked for. Published addresses are listed in `PUBLISHED` and must keep existing.
- *Columns are told apart by spacing first.* `column_classes()` gives every table the same marks: a text column that follows a right-aligned number gets extra space, and a thin divider appears only where a named group of columns starts after another (the filing calendar's "Filings" and "Dollars"). A card whose table is wider than the screen shows a soft shadow at the edge.

**Page standards (D106).** Four things hold every page to the same standard, each with its own test file:

- *One job per page.* `PAGE_JOBS` in `report.py` says, for each page, who reads it, what they know after 30 seconds, what they do next, which link or download carries that next action, and how many words the page may spend before its first list and in all. `tests/test_site.py` checks each page against its row.
- *A state, a direction and a unit on every dollar.* The four states (ready to file, needs a step first, waiting on CBP or a court, closed) are defined once in `src/common/labels.py`; a total is shown with its split by state, duty to recover and duty owed are never added, and a count is named for what it counts. `tests/test_figures.py`.
- *A universal statement is proven or softened.* `tests/test_claims.py` finds every sentence that says every, all, none, never, only or always and requires a check, a source or a written reason for it.
- *One rule for every chart*, described above. `tests/test_charts.py`.


**Key lines.**

- `headline_sentence()` (`metrics.py:41-44`): "$79.2M of IEEPA duty is recoverable across three importers; $16.9M has a filing deadline within 90 days." Built once from metrics and reused by the summary report, the full report, the app, the README and the one-pager. It says "filing deadline", never "will be lost": a missed CAPE cutoff moves an entry to a protest or CIT case, it does not forfeit the money.
- `pooled_recall` and `pooled_precision` (`metrics.py:53-54`): true positives over all planted defects (97.8%) and over all flags (99.4%). The summary's trust sentence uses these because "caught X% of planted filing errors" literally means the pooled share. The README also keeps the mean per-check figures (precision 0.993, recall 0.966); the mean weights the 18 near-duplicate parts as much as the 1,385 missed USMCA claims, so it is lower.
- `route_*` keys (`metrics.py:103-105`) total the five routes (Claim in CAPE, Wait for CAPE class phase, File protest, File at CIT, Review filing first; the two fallback routes are at $0 since the class order); `cape_now_*` and `cape_p3_*` (`CAPE_NOW_PATHS`, line 22) keep the detail inside the CAPE route.
- `usd()` (`metrics.py:26-34`): `$79.2M`, `$505K`, `$1.24B`. One formatter means the report, app, README and memo round identically. The correction figures use its `toward` argument: money to recover is rounded down and money owed or lost is rounded up (DECISIONS.md D099).
- Per-importer keys such as `impa_cape_duty`, `impa_due90_duty` and `impa_due30_duty` feed the memo. They use `days_remaining.between(0, n)`, the same open-deadlines-only convention as the 90-day headline (`05_analytics.md`).
- `scorecard_table` (`metrics.py:122-125`) prints check phrases, not ids.

**Why.** One metrics file is the contract between analytics and every deliverable. `tests/test_deliverables.py::test_readme_numbers_match_metrics` checks fifteen README values against it, including the headline sentence.

## `src/deliver/render_docs.py` and `templates/`

**What it does.** For each of six templates in `TARGETS` (`render_docs.py:14-21`), replace `{{key}}` placeholders and write the result to README, `deliverables/` or `handoff/`. Then rebuild `SOURCES.md`.

**Key lines.**

- `PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")` (`render_docs.py:22`).
- `render` (`render_docs.py:25-29`) collects every key the template uses and raises `KeyError` if any is missing, before substituting. A typo in a template fails the build instead of publishing `{{impa_ieepa}}` to a client.
- `values.update(expected_totals())` inside `try/except FileNotFoundError` (`render_docs.py:34-38`): the build-guide numbers come from the Power BI export, so `make exports` must run first (`make deliverables` orders it that way).

**Why docs are rendered (D005, D029).** Hand-typed numbers go stale the moment the data, a rule or the as-of date changes. With templates, a rule change in YAML flows to README, memo, one-pager and guides in one `make all`. The trade-off: edit `templates/*.tmpl.md`, never the rendered files, or the next build overwrites your edit.

**Templates.** `README.tmpl.md` (memo-style README), `client_memo.tmpl.md` (two pages for Northbridge Auto Components, findings first, D032), `one_pager.tmpl.md` (a one-page summary), and three build guides. `tests/test_docs.py` skips `templates/` for link checks because links are relative to the render target.

## `src/deliver/sources.py`

Merges the nine topic tables in `docs/_sources/` (refunds, ieepa_ch99, domain, classification, project, tariff_stack, corrections, drawback, s122) into one `SOURCES.md` table (`sources.py:29-43`). `rows()` (`sources.py:14-26`) keeps any markdown table row whose second-to-last cell starts with `http`, dropping numbering and header rows. Why: four research subagents wrote their own tables in parallel without write conflicts (D006); one merged file is what a reviewer reads.

## `src/deliver/report.py` and `src/deliver/charts.py`

**What it does.** `make report` writes eight pages, all with the same menu (D101, D102, D106): the home page, the filing calendar, four topic pages (corrections, drawback, 2026 tariffs, IEEPA refunds), Section 122 refund deadlines under 2026 tariffs, and the full report. The home page, the calendar, the 2026 tariffs page, the IEEPA page and the full report are described here; the corrections, drawback and Section 122 pages are in walkthroughs 09 to 11:

- `reports/index.html`, the home page built by `home_page()`: the title, the author's name with LinkedIn and email links from `config/site.yaml`, one sentence on what the project does, the synthetic-data line, four cards (corrections, drawback, 2026 tariffs, IEEPA refunds) and "How it works" (D105): four boxes joined by arrows, built by `home_flow()` from the `FLOW_INPUTS` and `FLOW_STEPS` constants. What goes in (customs entries, parts list and invoices, export records, published rules, each with a note of where it is used), Check the filings, Apply the rules, What comes out. The boxes are real text in an ordered list, so they read in order without styles and restack on a phone; the arrows are small inline drawings hidden from screen readers. The flow ends in one box that points to the four cards, so it repeats neither their names nor their links. Why the notes beside the inputs: not every input feeds every page. Export records are read by drawback only, and the parts list and invoices only by the checks and the correction router. A test reads `src/analytics/run.py` and the check SQL to hold the flow to that, and another checks that every rule in the five rule files names a source. Each card is a link to a topic page and shows the question that page answers, one number and one line on what is inside. The cards come from the `TOPICS` list in `report.py`; the number is a key of the metrics text, so it is the same string the topic page shows. The home page carries no other figure, and a test checks that.
- `reports/tariffs_2026_report.html`, built by `tariffs_page()` (D102). It answers "which tariffs apply after IEEPA, what did these importers pay, and was it filed correctly?" in that order (Section 232 was in force before IEEPA ended, so the page does not say "replaced"): a table of the six programs, the four stacking checks, a link to the Section 122 refund deadlines page, and the duty-by-month chart. Each table row is one program of `config/tariff_stack.yaml`: the dates come from its `window`, the duty from `duty_by_program` in the metrics, the drawback answer from `drawback_eligible`, and the plain-language rate, coverage and legal status from its `reader` block. The China Section 301 row is marked `predates_2026`, so it is labeled and left out of the 2026 total; a test recomputes the total without it. Each legal status carries the document it was read from and a confidence, and what was only reported in the press is printed as unconfirmed. No number on the page is new: every figure was already in `outputs/`.
- `reports/calendar_report.html`, built by `calendar_page()` (D106). Every filing with a last day from the four lists, in one calendar built by `src/analytics/filing_calendar.py`: the next 30 days by importer and broker, the first ten filings, and downloads of the whole calendar and of one importer at a time. It reuses the flags the router and the ledger already compute to say which filing on an entry goes before another, and computes nothing again.
- `reports/ieepa_refund_triage_report.html`, the IEEPA page built by `summary_page()`. It was the site's home page until D101. Fixed order: the question; the headline, which splits the duty paid by state (ready to claim, needs a filing error settled first, waiting for CBP, past its last day); three tiles (ready to claim, deadline within 90 days, needs a step first); the top 10 actions; one chart of refund dollars by deadline month with "no deadline yet" ($62.1M) and "deadline passed" ($120K) as labeled totals beside it; the court-order paragraph under "Rules as of"; the trust sentence and the footer.
- `reports/full_report.html`, built by `full_page()`: the evidence behind the pages and only what no topic page shows (D106). How the checks score against planted errors, IEEPA duty by importer, route and program, what the class order moved, USMCA claims that were not made, and the tariff scenarios. It is linked from every footer, not from the menu.

**One layout for every topic page.** `topic_header()` writes the top of each of the four topic pages: a short synthetic-data tag with the analysis date, the title, then the question the page answers (the same sentence as on its home card). The headline, the three tiles and the top 10 list follow. Method notes, caveats and the full synthetic-data notice sit lower on the page. Why: a reader who lands on any page should learn what it answers and what to do first before reading how it was worked out.

**The menu.** `nav()` writes seven links (Home, Filing calendar, Corrections, Drawback, 2026 tariffs, IEEPA refunds, Code) and marks the current page with `aria-current="page"`, which the CSS underlines. `page()` puts it at the top of every page. In `reports/` the Code item points at the repository folder; `deliver.site` turns it into the public repository link. Two pages are not in the menu and sit under a parent (`PARENT`): Section 122 refund deadlines under 2026 tariffs, and the full report under Home. The menu marks the parent while one of them is open, and `trail()` writes the way back above the heading ("2026 tariffs > Section 122 refund deadlines").

**Downloads.** `csv_link()` writes a link to a file in `outputs/` and fails if the file does not exist. `deliver.site` rewrites the link to `data/<file>` and copies the file into `site/data/` byte for byte, so each list named on a page is a working download on the web host. A download is the whole list: the caps the analytics step once put on two lists were removed in D106, and a test fails if a page says "the first N".

**Titles, icon and link previews (D104).** `page()` writes a `<title>`, a description and Open Graph tags from the `TITLES` and `DESCRIPTIONS` tables; the descriptions hold no figures so they cannot go stale. The icon is drawn in code (`icon_svg()`, `icon_png()`), in the accent color already used on the pages. `deliver.site` adds the absolute page address and image address, which only the site knows.

**One rule for every chart (D104, D106).** A chart reaches a page only through `chart_card()` in `report.py`, which calls `standard()` in `charts.py`. Together they stop the build unless: the card heading states a finding with a number in it; the chart has no title of its own; it has at most four series (more is a table); every bar carries its value, on the bar or as a total on its stack (`total_labels()`); the value axis starts at zero; and no category at either end is empty. Dense column charts are marked so their labels stand upright on a narrow screen, and long category names beside horizontal bars wrap. A test checks that every chart in every page carries the mark `standard()` leaves.
- IEEPA page: `summary_deadlines()` drops the months after the last deadline and leaves the small "Review filing first" amount to a note under the chart, so the columns are one series with no legend.
- Corrections page: `corrections_by_month()` and `chart_corrections()` draw diverging columns, duty to recover above zero and duty owed below, in two colors. It reads `outputs/correction_candidates.csv`. The chart it replaced read the action list, which holds only the first 1,000 corrections, and so left out later months' corrections.
- Drawback page: `drawback_steps()` computes the four amounts of the waterfall from the claim ledger and asserts that potential, less the lesser-of limit, less shipments needing records, equals the claimable total to the cent. The build fails if it ever does not.

**Key lines.**

- `chart_deadlines()` in `charts.py` is the app's deadline chart; the IEEPA page draws its own from the same `deadline_frame()`, which keeps open deadlines only and reindexes to every month between the first and last deadline.
- `ROUTE_COLORS` (`charts.py:14`): each route always gets the same color from the fixed palette order (color follows the entity, not its rank). Stacked segments have a 2px white outline so they separate.
- `chart_card(..., first=True)`: only the first chart on a page loads plotly.js, from the CDN at the version bundled with the Python package (D030). Inlining would add about 4.5 MB. Trade-off: charts need internet; text and tables do not.
- Section ids (`report-header`, `question`, `headline`, `kpis`, `actions`, `deadlines`, `no-deadline`, `rules-as-of`, `trust`, `report-footer`): `tests/test_deliverables.py::test_summary_report_order_and_plain_labels` parses the HTML, checks the sections come in that order and that no `IMP-`, `CAPE_` or `V0` text is visible.
- CSS tokens and the dark-mode script (`report.py:62-126`): colors are CSS variables with a `prefers-color-scheme: dark` override, and a small script swaps each trace's color to its dark-palette twin by index.

**Why a short page plus an appendix.** A first-time reader gives a page about a minute. The first version put five tiles, six charts and six tables on one long page, so the point (how much, how urgent, can it be trusted) was buried. Each topic page answers its question in order; the full report keeps the evidence one click away. The home page exists for the same reason one level up: with four topics, a reader needs to know what the project is before any one of them.

## `app/` (Streamlit)

- `app/main.py`: `st.navigation` with two `st.Page` files in `app/app_pages/`: "Action list" (default) and "Supporting analysis". The old five-page navigation was removed (D043).
- `app_pages/action_list.py`: the headline sentence and the same three KPIs as the summary, the shared deadline chart with "no deadline yet" and "deadline passed" beside it, then the full ranked list (all 3,808 entries, not just the top 500 in the CSV) with `st.pills` filters for importer, route and deadline bucket (lines 58-60) and a CSV download of the filtered rows. Filtering never re-sorts: the `rank` column is the global rank.
- `app_pages/supporting.py`: four `st.tabs`: Data quality (scorecard with phrases, exception drill-down by check and importer), Drawback, USMCA, Scenario model. The scenario tab recomputes landed cost live with `analytics.scenario.apply` and reads its window from `config/analytics.yaml`, the same file `analytics/run.py` uses.
- `app/ui.py`: `@st.cache_resource` for the read-only DuckDB connection (`ui.py:27`), `@st.cache_data` for queries, CSVs, `metrics.json` and `ranked_actions()` (`ui.py:47`, which applies `refund_triage.action_list`, so the app cannot rank differently from the analytics). `require_warehouse()` (`ui.py:76`) shows a clear error instead of a stack trace if `make all` has not run.
- Each page inserts `app/` and `src/` into `sys.path` itself, so `streamlit.testing.v1.AppTest` can load a single page file directly (D031). `tests/test_app.py` renders both pages, checks the default page and the four tab labels, and sets the route filter to "File protest" to check the table only shows that route and keeps rank order.

**Why two pages.** One page for the question a reviewer asks first (what do we file, for whom, by when), one for everything that supports it. Five equal pages made the action list one choice among five.

## `src/deliver/powerbi_export.py` and `exports/powerbi/`

**What it does.** Runs twelve queries (`QUERIES`, `powerbi_export.py:18-38`) plus `dim_recovery_path` from the YAML rules and writes each table as CSV and parquet, then `expected_totals.json`.

**The star schema.**

| table | grain | rows | key |
|---|---|---:|---|
| `fact_entry_line` | entry line | 59,252 | `line_key`: entry number and line number joined with a pipe |
| `fact_tariff_line` | HTS number on a line | 120,670 | `line_key` (to the line) |
| `fact_refund` | entry with IEEPA duty | 3,808 | `entry_number` |
| `fact_correction` | correction candidate (a line and a check) | 4,596 | `line_key` (to the line) |
| `fact_drawback` | drawback designation (a shipment placed on an import line) | 2,985 | `line_key` (to the line) |
| `dim_entry`, `dim_importer`, `dim_broker`, `dim_part`, `dim_hts`, `dim_country`, `dim_date`, `dim_recovery_path` | one row per member | 11,994 / 3 / 6 / 510 / 174 / 11 / 1,827 / 9 | natural key, or `part_key` (importer id and part number joined with a pipe) |

**Design choices.**

- **Single-column surrogate keys** (`powerbi_export.py:27`, `29`, D033): Power BI relationships join on one column, so the composite keys (entry plus line, importer plus part) are concatenated.
- **Three core facts at three grains**, matching the warehouse (line, tariff row, refund entry); round 2 added the correction and drawback facts at their own grains. `fact_tariff_line` relates to `fact_entry_line` through `line_key` because origin and importer live on the line.
- **Inactive relationships** for second date roles (`fact_refund[deadline_date]`) and for `fact_tariff_line[hts_number]`, activated with `USERELATIONSHIP` inside specific measures. This is the standard answer to "role-playing dimensions" in Power BI.
- `dim_recovery_path` carries `route`, `evaluation_order`, `action` and `source_url` (`powerbi_export.py:44-50`), so the dashboard can show why each entry got its path. `fact_refund` carries `route`, `deadline_bucket` and `issue` next to the codes.
- `totals()` and `expected_totals()` (`powerbi_export.py:71-107`) write exact sums (total duty $258,474,431.28, IEEPA $79,209,927.04, refund by path and importer) for reconciliation. `alteryx_counts()` (`powerbi_export.py:110-135`) computes the expected row count after each Alteryx step.
- Fact CSVs over 5 MB are gitignored; parquet is committed (D033).

## `handoff/`: what to practice

**Power BI** (`powerbi_build_guide.md`): load parquet, set HTS columns to Text (CSV import drops leading zeros, for example `0901210020`), build the relationships, write the DAX measures, then check totals against `expected_totals.json` before any visual. Practice explaining `CALCULATE` with filter arguments, `USERELATIONSHIP`, `DIVIDE` vs `/`, and the cumulative-by-deadline measure with `REMOVEFILTERS`. The guide notes that its `USMCA Utilization` measure differs from the Python figure because it does not require declared origin to match the part master; be ready to explain that gap.

**Alteryx** (`alteryx_build_guide.md`): 19 tools from three inputs to the ranked action list (step 18 adds `route` and `deadline_bucket`, step 19 sorts deadline first, dollars second), each with an expected record count. The key step is the Unique tool on `heading_digits` before the Join, the same fan-out guard as the `GROUP BY` in `04_stg_entry_tariff.sql`. Practice the step 15 IF/ELSEIF expression (the YAML rules in order) and the extensions (Section 301 branch, V03 rebuild, rules table).

**Power Automate** (`power_automate_guide.md`): a SharePoint list, an approval flow for entries at or above a threshold read from a settings list ($50,000 gives 293 entries, $26.6M), a DQ gate that routes flagged entries to the data team first, a 3-day timeout with escalation, and a daily reminder. Practice talking about controls: segregation of duties, audit trail, thresholds in config, and that the flow gates a human filing step and never files with CBP.

**ADF, Azure SQL and Fabric**: deployed and run; see the next two sections and [../azure_deployment.md](../azure_deployment.md). Fabric stays a reference layout (`handoff/adf_fabric/fabric_lakehouse_layout.md`, not deployed).

## `csharp/OriginCheck`: check V03 in C# with LINQ

`make csharp` runs it (the .NET 8 SDK lives in `./.dotnet`, installed by `make dotnet`; without it the target prints a skip message). It reads the Power BI exports, not the warehouse, so it needs nothing but two CSV files, and writes `outputs/exceptions/V03_ORIGIN_MISMATCH_csharp.csv`. `tests/test_csharp.py` sorts that file and the SQL check's output the same way and requires them to be identical (782 rows).

The query, `csharp/OriginCheck/Program.cs:15-41`, line by line:

| lines | code | what it does |
|---|---|---|
| 15-22 | `Csv.Read(...).Select(r => new EntryLine(...))` | Reads `fact_entry_line.csv` lazily, one dictionary per row, and projects each row into a typed `EntryLine` record. `int.Parse` and `decimal.Parse` with `CultureInfo.InvariantCulture` so a machine set to a comma decimal separator reads `1689.24` correctly. Duty is `decimal`, not `double`: money sums stay exact. Nothing is read yet: `Select` is deferred until something enumerates it. |
| 24-25 | `parts = ... new Part(...)` | Same for `dim_part.csv`: part key, part number, and the origin the ERP part master expects. |
| 29 | `from l in lines` | Query syntax. `l` ranges over entry lines, like `FROM fct_entry_line AS l`. |
| 30 | `join p in parts on l.PartKey equals p.PartKey` | Inner join, like `JOIN dim_part AS p ON ...`. LINQ builds a hash lookup of `parts` once, then probes it for each line, so it is a hash join, not a nested loop. `part_key` is `importer_id + "\|" + part_number`, so two importers' identical part numbers never match. `equals` (not `==`) is required in a LINQ join. |
| 31 | `where l.CountryOfOrigin != p.OriginCountry` | The check itself: declared origin differs from the part master. String comparison is ordinal and case-sensitive; both sides are upper-case ISO codes. |
| 32 | `orderby l.ImporterId, l.EntryNumber, l.LineNumber` | Deterministic output order (SQL gives no order without ORDER BY; the test sorts both sides anyway). |
| 33-40 | `select new ExceptionRow(...)` | Shapes one row per exception with the same seven columns as `marts.dq_exceptions`; the detail string is an interpolated string, `$"declared {..}, part master {..}"`, identical to the SQL `||` concatenation. |
| 41 | `.ToList()` | Executes the whole query once and materializes it, so counting, summing and writing do not re-read the files. |

Below the query: write the CSV (quoting any field with a comma), then print counts per importer with `GroupBy`. The C# records (`record EntryLine(...)`) are immutable value-like types with structural equality, which is why they suit rows. In one sentence: "LINQ is SQL-shaped querying over in-memory collections: `from`, `join`, `where`, `orderby`, `select` map to the SQL clauses, execution is deferred until you enumerate, and the join is a hash join."

## Azure deployment: storage, Azure SQL, Data Factory

`scripts/azure_up.sh` builds everything in one resource group and is safe to rerun (each step checks what exists first). Architecture, names, the run record and costs are in [../azure_deployment.md](../azure_deployment.md); this section explains the pieces.

**Azure SQL build** (`src/azure_deploy/sql_build.py`). Raw tables are all text, filled from the uploaded CSVs; then the ref layer, then every transpiled file in `sql/tsql/` in layer order, using a hand-tuned file from `sql/tsql_overrides/` where one exists. The triage itself is SQL rendered from `refund_rules.yaml` by `src/analytics/triage_sql.py` (tested equal to the Python engine). The same steps are wrapped in `marts.usp_build_marts`, each as `EXEC sp_executesql`, so ADF can rebuild the marts with one activity. `reconcile.py` then compares 41 figures with `outputs/metrics.json` (39 from the T-SQL build, 2 from the data flow), exactly.

**The pipeline** (`handoff/adf_fabric/pipeline/pl_ieepa_refund_triage.json`), activity by activity:

1. **Load raw files** (ForEach over the `rawFiles` parameter, 11 items, all in parallel). Inside it, **Copy CSV to raw table**: source dataset `ds_raw_csv` (DelimitedText on `ls_adls`, folder and file passed as parameters, header row, double quotes as quote and escape character, empty field read as NULL); sink dataset `ds_sql_table` (`raw.<table>`). The `preCopyScript` truncates the table first, so a rerun replaces rather than appends. Columns map by name. 2 DIUs per copy, the minimum, because the files are small and copies are billed per DIU-minute.
2. **Build staging and marts** (Stored procedure, after step 1 succeeds): runs `marts.usp_build_marts`, the transpiled T-SQL from ref to analytics. Runs inside the database, so ADF only orchestrates.
3. **IEEPA line duty data flow** (Execute data flow, also after step 1, in parallel with step 2): `df_ieepa_line_duty` on the default Azure integration runtime with 8 general-purpose cores (the smallest size). Its script: read `raw.entry_tariff` and `raw.ieepa_ch99`; `derive` strips the dots from each heading; `aggregate` keeps one row per heading (the fan-out guard, same as the `GROUP BY` in `04_stg_entry_tariff.sql`); `join` (inner, broadcast of the small side) keeps only IEEPA Chapter 99 rows; `derive` casts text to integer and decimal; `aggregate` sums IEEPA duty and counts rows per entry line; `filter` keeps lines with duty above zero (exemption headings carry none); `select` renames; `sink` truncates and loads `marts.adf_ieepa_line_duty`.
4. **Read results for reconciliation** (Lookup, after 2 and 3): one row of counts and totals from both branches, kept in the run output, so the run record itself shows what the pipeline produced.

**Identity.** The factory has a system-assigned managed identity. Storage: an Azure role assignment, Storage Blob Data Contributor on the account (the account does not accept shared keys at all). SQL: a contained database user for the identity, `CREATE USER [adf-trt-460db6] WITH SID = <application id bytes>, TYPE = E`, with read, write, DDL and EXECUTE rights. No password or key exists anywhere in ADF.

## Questions to expect

- "Isn't rendering docs from templates over-engineering?" It replaces a manual check that would otherwise be needed after every rerun, and it makes the as-of date a one-line change.
- "Why both an app and a static report?" Different users: an analyst filters and downloads; a manager reads one screen.
- "Why do the app and report show names but the CSV has IMP-A?" Codes are for machines (joins, filters, tests); labels are for people. One label module keeps the two in step.
- "How do you know the Power BI model is right?" Row counts and totals in `expected_totals.json`, and `tests/test_deliverables.py::test_powerbi_totals_reconcile`.

## Try it yourself

1. Add `{{not_a_key}}` to `templates/one_pager.tmpl.md` and run `make docs`. Read the `KeyError`, then remove it.
2. In Power BI, build `Refund Duty` and `Due Within 90 Days`, then compare the card with the README headline ($16.9M). They should match: both now count only open deadlines (0 to 90 days). Then add a `Deadline Passed` measure (`days_remaining < 0`) and check it against bucket 6 ($120K on 52 entries).
3. Change the threshold in the Power Automate settings list to $100,000 and predict the new item count with a one-line pandas query on `outputs/refund_triage_entries.csv` before testing the flow.
