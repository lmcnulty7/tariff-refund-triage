"""Shared helpers: .env settings, an Azure SQL connection, the Azure CLI, and the file layout."""
from __future__ import annotations

import json
import os
import subprocess

from common.paths import OUTPUTS, ROOT

ENV_FILE = ROOT / ".env"
AZURE_OUT = OUTPUTS / "azure"
RAW_DIR = AZURE_OUT / "raw"
TSQL_OVERRIDES = ROOT / "sql" / "tsql_overrides"
ADF_DIR = ROOT / "handoff" / "adf_fabric"
AZ = [str(ROOT / ".azcli" / "bin" / "python"), "-m", "azure.cli"]


def settings() -> dict:
    """KEY=VALUE pairs from .env, overridden by the environment."""
    out = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    out.update({k: v for k, v in os.environ.items() if k.startswith("AZURE_")})
    return out


def connect(autocommit: bool = True):
    """SQL-authenticated, TLS-encrypted connection to the Azure SQL database (credentials from .env)."""
    import pymssql

    s = settings()
    server = s["AZURE_SQL_SERVER"]
    return pymssql.connect(server=server, port=1433, user=s["AZURE_SQL_USER"], password=s["AZURE_SQL_PASSWORD"],
                           database=s["AZURE_SQL_DATABASE"], autocommit=autocommit, login_timeout=120, timeout=1800,
                           tds_version="7.4", encryption="require")


def az(*args: str, parse: bool = True):
    """Run the project-local Azure CLI and return parsed JSON output."""
    r = subprocess.run([*AZ, *args, "-o", "json"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"az {' '.join(args[:3])} failed: {r.stderr.strip()[-2000:]}")
    return json.loads(r.stdout) if parse and r.stdout.strip() else r.stdout
