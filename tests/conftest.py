import duckdb
import pytest

from common.paths import WAREHOUSE


@pytest.fixture(scope="session")
def con():
    if not WAREHOUSE.exists():
        pytest.skip("warehouse not built; run `make warehouse validate analytics` first")
    c = duckdb.connect(str(WAREHOUSE), read_only=True)
    yield c
    c.close()
