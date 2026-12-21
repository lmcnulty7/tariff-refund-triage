"""Transpile every DuckDB SQL file to T-SQL with sqlglot (sql/duckdb/** -> sql/tsql/**).

The output runs on Azure SQL (scripts/azure_up.sh executes it), not only parses. sqlglot handles most of the
translation; `tsql_fixes` patches the constructs it emits but SQL Server rejects (DECISIONS.md D050):
  - CREATE OR REPLACE TABLE: T-SQL has no OR REPLACE for tables, so a DROP TABLE IF EXISTS goes first;
  - TRUE/FALSE used as a value (CASE branches, COALESCE): sqlglot writes (1 = 1), which is a predicate, not a
    value, so it becomes CAST(1 AS BIT);
  - date + INTERVAL n DAY: becomes DATEADD(DAY, n, date).
Files that need more than that (generate_series over dates, STRING_AGG DISTINCT) have hand-tuned versions in
sql/tsql_overrides/ with the same relative path; they are flagged in the header here.
"""
from __future__ import annotations

import logging

import sqlglot
from sqlglot import exp

from analytics import triage_sql
from common.paths import ROOT, SQL_DUCKDB, SQL_TSQL

SQL_TSQL_OVERRIDES = ROOT / "sql" / "tsql_overrides"

REVIEW_MARKERS = ("GENERATE_SERIES", "STRFTIME", "DATE_DIFF", "STRING_AGG")


class _Collector(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def _value_boolean(node: exp.Expression) -> exp.Expression:
    """TRUE/FALSE where T-SQL needs a value, not a predicate -> CAST(1 AS BIT) / CAST(0 AS BIT)."""
    if isinstance(node, exp.Boolean) and (node.arg_key in ("true", "default")
                                          or isinstance(node.parent, (exp.Alias, exp.Coalesce))):
        return exp.cast(exp.Literal.number(1 if node.this else 0), "BIT")
    if isinstance(node, exp.Add) and isinstance(node.expression, exp.Interval):
        iv = node.expression
        return exp.DateAdd(this=node.this, expression=exp.Literal.number(iv.this.name),
                           unit=exp.var(iv.unit.name.upper().rstrip("S")))
    return node


def tsql_fixes(e: exp.Expression) -> list[exp.Expression]:
    """Rewrite one parsed DuckDB statement into the T-SQL statement(s) that SQL Server accepts."""
    out = []
    if isinstance(e, exp.Create) and e.kind == "TABLE" and e.args.get("replace"):
        table = e.this.this if isinstance(e.this, exp.Schema) else e.this
        out.append(exp.Drop(tables=[table.copy()], kind="TABLE", exists=True))
        e = e.copy()
        e.set("replace", False)
    out.append(e.transform(_value_boolean))
    return out


def transpile_file(text: str) -> tuple[str, list[str]]:
    """Return (T-SQL text, sqlglot warnings about constructs it could not translate)."""
    h = _Collector()
    log = logging.getLogger("sqlglot")
    log.addHandler(h)
    try:
        statements = [s.sql(dialect="tsql", pretty=True)
                      for e in sqlglot.parse(text, read="duckdb") if e is not None for s in tsql_fixes(e)]
    finally:
        log.removeHandler(h)
    return ";\n\n".join(statements) + ";\n", sorted(set(h.messages))


def main() -> list[str]:
    triage_sql.write()  # the YAML rules as SQL, so the transpiled warehouse can triage without Python
    written = []
    for src in sorted(SQL_DUCKDB.rglob("*.sql")):
        rel = src.relative_to(SQL_DUCKDB)
        out = SQL_TSQL / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        text = src.read_text()
        body, warnings = transpile_file(text)
        flags = [m for m in REVIEW_MARKERS if m in text.upper()]
        header = [f"-- Transpiled from sql/duckdb/{rel} by sqlglot {sqlglot.__version__} (read=duckdb, write=tsql)."]
        if (SQL_TSQL_OVERRIDES / rel).exists():
            header.append(f"-- Not run as is: Azure SQL runs the hand-tuned sql/tsql_overrides/{rel} instead.")
        elif flags:
            header.append(f"-- Source uses {', '.join(flags)}; translated by sqlglot and run on Azure SQL.")
        header += [f"-- sqlglot warning: {w}" for w in warnings]
        out.write_text("\n".join(header) + "\n" + body)
        written.append(str(rel))
    print(f"transpiled {len(written)} files to {SQL_TSQL}")
    return written


if __name__ == "__main__":
    main()
