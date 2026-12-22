# Learning layer

Study material for explaining every part of this project. **All entry-level data is synthetic.**

| file | what it covers |
|---|---|
| [00_overview.md](00_overview.md) | end-to-end flow, reading order, glossary of 25 terms |
| [01_refdata.md](01_refdata.md) | HTS and trade data pulls, cache fallback |
| [02_synth.md](02_synth.md) | synthetic data generator and defect injection |
| [03_warehouse_sql.md](03_warehouse_sql.md) | DuckDB layers, staging and marts SQL, T-SQL transpile |
| [04_validation.md](04_validation.md) | the first ten checks, fuzzy matching, precision and recall (the four duty stack checks are in 08; 14 in all) |
| [05_analytics.md](05_analytics.md) | refund rule engine with worked examples, drawback, USMCA, scenarios |
| [06_deliverables_and_handoff.md](06_deliverables_and_handoff.md) | report, app, rendered docs, Power BI, Alteryx, Power Automate, C# LINQ check, Azure deployment (Azure SQL, ADF) |
| [08_tariff_stack.md](08_tariff_stack.md) | The 2026 duty stack: rules file, engine, product scope from CBP's lists, segments in the generator, four checks, scenario baseline |
| [09_corrections.md](09_corrections.md) | The correction router: duty impact by re-pricing, the PSC window, tool by direction and entry state, owners, brokers |
| [10_drawback_workbench.md](10_drawback_workbench.md) | The drawback claim ledger: provision and method, per-unit averaging and the lesser-of limit, Canada and Mexico, the no-split rule, proof gaps |
| [11_section_122_calendar.md](11_section_122_calendar.md) | Section 122 refund deadlines (the page built by the calendar module): duty in dispute against filing error, the dates on each row, confidence as a column |
| [review_questions.md](review_questions.md) | 71 review questions with short answers |
| [sql_katas.md](sql_katas.md) | 15 SQL exercises on the warehouse with tested solutions |

Suggested order: overview, then 05 (the headline use case), then 02 to 04, then the drill. Do the katas with the warehouse open. Background reading on the customs side is in [../domain/README.md](../domain/README.md).
