"""Unit tests for cleaner, validator, and deduplicator (no PDF needed)."""

import pandas as pd
import numpy as np
import pytest

from config import CleaningConfig, ValidationConfig, DeduplicationConfig
from cleaner import clean
from validator import validate
from deduplicator import deduplicate


# ── cleaner ──────────────────────────────────────────────────────────────────

def test_clean_strips_whitespace():
    df = pd.DataFrame([["  Alice  ", "  30  "]], columns=["Name", "Age"])
    result = clean(df, CleaningConfig())
    assert result.iloc[0]["name"] == "Alice"


def test_clean_normalizes_headers():
    df = pd.DataFrame([[1]], columns=["First Name"])
    result = clean(df, CleaningConfig())
    assert "first_name" in result.columns


def test_clean_drops_empty_rows():
    df = pd.DataFrame([[None, None], ["Alice", 30]], columns=["a", "b"])
    result = clean(df, CleaningConfig())
    assert len(result) == 1


def test_clean_fills_merged_cells():
    df = pd.DataFrame([["Dept A", "Alice"], [None, "Bob"]], columns=["dept", "name"])
    result = clean(df, CleaningConfig())
    assert result.iloc[1]["dept"] == "Dept A"


def test_clean_coerces_numeric():
    df = pd.DataFrame([["$1,000"], ["$2,000"]], columns=["revenue"])
    result = clean(df, CleaningConfig())
    assert pd.api.types.is_numeric_dtype(result["revenue"])


def test_clean_dedupes_headers():
    df = pd.DataFrame([[1, 2, 3]], columns=["a", "a", "b"])
    result = clean(df, CleaningConfig())
    assert list(result.columns) == ["a", "a_1", "b"]


# ── validator ─────────────────────────────────────────────────────────────────

def test_validate_required_columns_missing():
    df = pd.DataFrame([{"x": 1}])
    cfg = ValidationConfig(required_columns=["y"])
    _, flags = validate(df, cfg)
    assert len(flags) > 0
    assert flags.iloc[0]["check"] == "missing_column"


def test_validate_not_null():
    df = pd.DataFrame([{"id": 1, "name": None}, {"id": 2, "name": "Bob"}])
    cfg = ValidationConfig(not_null_columns=["name"])
    _, flags = validate(df, cfg)
    assert any(flags["check"] == "null_value")


def test_validate_out_of_range():
    df = pd.DataFrame([{"score": 150}])
    cfg = ValidationConfig(value_ranges={"score": (0, 100)})
    _, flags = validate(df, cfg)
    assert any(flags["check"] == "out_of_range")


def test_validate_regex_pattern():
    df = pd.DataFrame([{"code": "ABC123"}, {"code": "!!bad!!"}])
    cfg = ValidationConfig(regex_patterns={"code": r"[A-Z]{3}\d{3}"})
    _, flags = validate(df, cfg)
    assert len(flags) == 1
    assert flags.iloc[0]["check"] == "pattern_mismatch"


def test_validate_clean_rows_excluded_from_flags():
    df = pd.DataFrame([{"score": 50}, {"score": 200}])
    cfg = ValidationConfig(value_ranges={"score": (0, 100)})
    clean_df, flags = validate(df, cfg)
    assert len(clean_df) == 1
    assert clean_df.iloc[0]["score"] == 50


# ── deduplicator ──────────────────────────────────────────────────────────────

def test_dedup_exact():
    df = pd.DataFrame([{"a": 1, "b": 2}, {"a": 1, "b": 2}, {"a": 3, "b": 4}])
    deduped, dropped = deduplicate(df, DeduplicationConfig(strategy="exact"))
    assert len(deduped) == 2
    assert len(dropped) == 1


def test_dedup_subset():
    df = pd.DataFrame([{"id": 1, "val": "x"}, {"id": 1, "val": "y"}, {"id": 2, "val": "z"}])
    cfg = DeduplicationConfig(strategy="subset", subset_cols=["id"])
    deduped, dropped = deduplicate(df, cfg)
    assert len(deduped) == 2


def test_dedup_fuzzy_key():
    df = pd.DataFrame([{"name": "Alice", "v": 1}, {"name": "alice", "v": 2}])
    cfg = DeduplicationConfig(strategy="fuzzy_key", subset_cols=["name"])
    deduped, _ = deduplicate(df, cfg)
    assert len(deduped) == 1


def test_dedup_empty():
    df = pd.DataFrame(columns=["a", "b"])
    deduped, dropped = deduplicate(df, DeduplicationConfig())
    assert len(deduped) == 0
    assert len(dropped) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
