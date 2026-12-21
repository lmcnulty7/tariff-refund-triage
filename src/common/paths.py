"""Project paths. Everything is relative to the repo root so the project runs from any clone location."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
DATA = ROOT / "data"
RAW = DATA / "raw"
REFERENCE = DATA / "reference"
SYNTH = DATA / "synthetic"
WAREHOUSE = DATA / "warehouse.duckdb"
SQL_DUCKDB = ROOT / "sql" / "duckdb"
SQL_TSQL = ROOT / "sql" / "tsql"
OUTPUTS = ROOT / "outputs"
REPORTS = ROOT / "reports"
DELIVERABLES = ROOT / "deliverables"
EXPORTS_PBI = ROOT / "exports" / "powerbi"
TEMPLATES = ROOT / "templates"
