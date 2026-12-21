"""Every transpiled T-SQL file parses with sqlglot's tsql dialect and matches a DuckDB source."""
import sqlglot

from common.paths import SQL_DUCKDB, SQL_TSQL


def test_tsql_files_parse():
    files = sorted(SQL_TSQL.rglob("*.sql"))
    assert files, "run `make transpile`"
    for f in files:
        sqlglot.parse(f.read_text(), read="tsql")


def test_tsql_covers_every_duckdb_file():
    src = {p.relative_to(SQL_DUCKDB) for p in SQL_DUCKDB.rglob("*.sql")}
    out = {p.relative_to(SQL_TSQL) for p in SQL_TSQL.rglob("*.sql")}
    assert src == out


OVERRIDES = SQL_TSQL.parent / "tsql_overrides"
AZURE_ONLY = {"00_raw_tables.sql", "05_ref_from_raw.sql", "90_adf_tables.sql"}


def test_overrides_parse_and_replace_a_transpiled_file():
    for f in sorted(OVERRIDES.rglob("*.sql")):
        sqlglot.parse(f.read_text(), read="tsql")
        rel = f.relative_to(OVERRIDES)
        if str(rel) not in AZURE_ONLY:
            assert (SQL_TSQL / rel).exists(), f"override {rel} has no transpiled counterpart"
            assert "Not run as is" in (SQL_TSQL / rel).read_text(), f"{rel} header should point to the override"


def test_no_constructs_sql_server_rejects():
    """Constructs Azure SQL rejected (DECISIONS.md D050) must not reach a file that runs there."""
    for f in sorted(SQL_TSQL.rglob("*.sql")):
        if (OVERRIDES / f.relative_to(SQL_TSQL)).exists():
            continue
        text = f.read_text().upper()
        for bad in ("(1 = 1)", "(1 = 0)", "CREATE OR ALTER TABLE", "INTERVAL ", "ISODOW"):
            assert bad not in text, f"{f.name} contains {bad}"
        body = "\n".join(line for line in text.splitlines() if not line.startswith("--"))
        if " INTO " in body and "INSERT INTO" not in body:
            assert "DROP TABLE IF EXISTS" in body, f"{f.name}: SELECT INTO without a DROP first"
