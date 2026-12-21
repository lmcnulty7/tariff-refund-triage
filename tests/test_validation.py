"""Validation suite quality gates and fuzzy matching behaviour."""
import pandas as pd

from common.paths import OUTPUTS
from validation.fuzzy_parts import model_code, near_duplicates, normalize


def test_normalize_expands_abbreviations():
    assert normalize("Cv Axle Assy Frt, a123") == "CV AXLE ASSEMBLY FRONT A123"
    assert model_code(normalize("brake pad set rr ceramic K451")) == "K451"


def test_near_duplicates_requires_model_match():
    parts = pd.DataFrame({
        "importer_id": ["X"] * 3, "part_number": ["1", "2", "3"],
        "description": ["CV AXLE ASSEMBLY FRONT A123", "cv axle assy frt, a123", "CV AXLE ASSEMBLY FRONT B456"],
        "expected_hts10": ["8708504000", "8708995000", "8708504000"]})
    pairs = near_duplicates(parts)
    assert set(zip(pairs.part_a, pairs.part_b, strict=True)) == {("1", "2")}


def test_scorecard_quality_gates():
    sc = pd.read_csv(OUTPUTS / "dq_scorecard.csv")
    assert (sc.precision >= 0.9).all(), sc
    assert (sc.recall >= 0.6).all(), sc
