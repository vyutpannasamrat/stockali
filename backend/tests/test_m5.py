"""Tests for Kaggle M5 dataset validation, mapping, and experiment isolation."""
from pathlib import Path

import pytest

from app.data.m5_importer import load_m5_panel, validate_m5_archive

M5_DIR = Path("/data/raw/m5")


@pytest.mark.skipif(not M5_DIR.exists(), reason="M5 archive not mounted at /data/raw/m5")
def test_m5_archive_schema_and_relationships():
    report = validate_m5_archive(M5_DIR)
    assert report["valid"] is True
    assert report["calendar"]["null_dates"] == 0
    assert report["relationships"]["stores_match_prices"] is True
    assert report["relationships"]["items_match_prices"] is True
    assert report["relationships"]["n_stores"] == 10
    assert report["relationships"]["n_items"] == 3049


@pytest.mark.skipif(not M5_DIR.exists(), reason="M5 archive not mounted at /data/raw/m5")
def test_m5_panel_mapping_is_non_synthetic_and_f0_only():
    df = load_m5_panel(M5_DIR, n_items=9, last_n_days=90, seed=42)
    assert len(df) == 9 * 90
    assert bool(df["is_synthetic"].any()) is False
    assert (df["closing_stock"] == 0).all()
    assert (df["oos_searches"] == 0).all()
