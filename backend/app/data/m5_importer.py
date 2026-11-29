"""
Kaggle M5 Forecasting Accuracy Dataset Importer & Validator (Dataset A).

Validates and imports from:
- calendar.csv
- sales_train_validation.csv
- sales_train_evaluation.csv
- sell_prices.csv
- sample_submission.csv

RESEARCH INTEGRITY:
- M5 provides historical unit sales, sell prices, store/item hierarchy, and calendar events.
- M5 does NOT contain stockout logs, inventory availability, customer searches, or notify-me requests.
- Therefore M5 is used strictly for real-world F0 sales forecasting experiments (is_synthetic=False).
"""
import argparse
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

EXPECTED_FILES = {
    "calendar.csv": {"date", "wm_yr_wk", "d"},
    "sales_train_validation.csv": {"id", "item_id", "dept_id", "cat_id", "store_id", "state_id"},
    "sales_train_evaluation.csv": {"id", "item_id", "dept_id", "cat_id", "store_id", "state_id"},
    "sell_prices.csv": {"store_id", "item_id", "wm_yr_wk", "sell_price"},
    "sample_submission.csv": {"id"},
}


def validate_m5_archive(data_dir: str | Path = "/data/raw/m5") -> dict[str, Any]:
    """
    Validate all 5 M5 CSV files: schema, row counts, date coverage,
    missing values, and store/item referential integrity.
    """
    base = Path(data_dir)
    report: dict[str, Any] = {"data_dir": str(base), "files": {}, "valid": True}

    for fname, req_cols in EXPECTED_FILES.items():
        fpath = base / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Missing required M5 file: {fpath}")

        # Read header first, then fast row count + column checks
        header_df = pd.read_csv(fpath, nrows=5)
        cols = set(header_df.columns)
        missing_cols = sorted(req_cols - cols)
        if missing_cols:
            report["valid"] = False
            raise ValueError(f"{fname} missing required columns: {missing_cols}")

        with fpath.open("rb") as fh:
            row_count = sum(1 for _ in fh) - 1

        report["files"][fname] = {
            "rows": row_count,
            "columns": len(header_df.columns),
            "missing_required_cols": missing_cols,
        }

    # Detailed validation on calendar.csv
    cal = pd.read_csv(base / "calendar.csv")
    report["calendar"] = {
        "date_min": str(cal["date"].min()),
        "date_max": str(cal["date"].max()),
        "total_days": len(cal),
        "null_dates": int(cal["date"].isna().sum()),
        "null_wm_yr_wk": int(cal["wm_yr_wk"].isna().sum()),
        "event_days": int(cal["event_name_1"].notna().sum()),
    }

    # Referential integrity: stores & items across evaluation vs sell_prices
    eval_meta = pd.read_csv(
        base / "sales_train_evaluation.csv",
        usecols=["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"],
    )
    prices = pd.read_csv(base / "sell_prices.csv")

    eval_stores = set(eval_meta["store_id"].unique())
    price_stores = set(prices["store_id"].unique())
    eval_items = set(eval_meta["item_id"].unique())
    price_items = set(prices["item_id"].unique())

    eval_day_cols = [c for c in pd.read_csv(base / "sales_train_evaluation.csv", nrows=0).columns if c.startswith("d_")]
    val_day_cols = [c for c in pd.read_csv(base / "sales_train_validation.csv", nrows=0).columns if c.startswith("d_")]

    report["relationships"] = {
        "n_series_evaluation": len(eval_meta),
        "n_stores": len(eval_stores),
        "stores": sorted(eval_stores),
        "n_items": len(eval_items),
        "categories": eval_meta["cat_id"].value_counts().to_dict(),
        "evaluation_days": len(eval_day_cols),
        "validation_days": len(val_day_cols),
        "stores_match_prices": eval_stores == price_stores,
        "items_match_prices": eval_items == price_items,
        "sell_price_nulls": int(prices["sell_price"].isna().sum()),
        "sell_price_min": float(prices["sell_price"].min()),
        "sell_price_max": float(prices["sell_price"].max()),
    }
    return report


def load_m5_panel(
    data_dir: str | Path = "/data/raw/m5",
    n_items: int = 30,
    last_n_days: int = 365,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Reproducibly load a stratified sample of M5 series (across HOBBIES, HOUSEHOLD, FOODS)
    over the most recent `last_n_days` of `sales_train_evaluation.csv`, merged with
    `calendar.csv` and `sell_prices.csv`.

    Maps M5 fields to STOCKALI F0 schema:
    - store_id -> M5 store_id
    - product_id -> M5 item_id
    - date -> calendar.date
    - units_sold -> observed M5 unit sales (real-world, is_synthetic=False)
    - price -> sell_prices.sell_price
    - is_promo -> calendar.event_name_1.notna()
    """
    base = Path(data_dir)
    cal = pd.read_csv(base / "calendar.csv")[["d", "date", "wm_yr_wk", "event_name_1"]]

    # Read header to pick last_n_days d_* columns
    all_cols = list(pd.read_csv(base / "sales_train_evaluation.csv", nrows=0).columns)
    id_cols = ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"]
    day_cols = [c for c in all_cols if c.startswith("d_")][-last_n_days:]

    sales_wide = pd.read_csv(base / "sales_train_evaluation.csv", usecols=id_cols + day_cols)

    # Stratified sample across categories for reproducible benchmark
    rng = np.random.default_rng(seed)
    per_cat = max(1, n_items // sales_wide["cat_id"].nunique())
    sampled_idx = []
    for cat in sorted(sales_wide["cat_id"].unique()):
        cat_indices = sales_wide.index[sales_wide["cat_id"] == cat].to_numpy()
        chosen = rng.choice(cat_indices, size=min(per_cat, len(cat_indices)), replace=False)
        sampled_idx.extend(chosen.tolist())
    sales_sample = sales_wide.loc[sampled_idx].copy()

    melted = sales_sample.melt(
        id_vars=id_cols,
        value_vars=day_cols,
        var_name="d",
        value_name="units_sold",
    )
    merged = melted.merge(cal, on="d", how="left")

    # Merge sell_prices only for sampled (store_id, item_id, wm_yr_wk)
    prices = pd.read_csv(base / "sell_prices.csv")
    sampled_stores = set(sales_sample["store_id"].unique())
    sampled_items = set(sales_sample["item_id"].unique())
    prices = prices[prices["store_id"].isin(sampled_stores) & prices["item_id"].isin(sampled_items)]

    merged = merged.merge(prices, on=["store_id", "item_id", "wm_yr_wk"], how="left")
    merged["price"] = merged["sell_price"].ffill().bfill().fillna(1.0).astype(float)
    merged["is_promo"] = merged["event_name_1"].notna()
    merged["date"] = pd.to_datetime(merged["date"]).dt.date
    merged["product_id"] = merged["item_id"]

    # M5 has NO inventory or customer signals — explicitly set placeholders unused by F0
    merged["closing_stock"] = 0
    merged["stock_out_flag"] = False
    merged["views"] = 0
    merged["searches"] = 0
    merged["oos_searches"] = 0
    merged["notify_me"] = 0
    merged["unique_sessions"] = 0
    merged["unavailable_pickup"] = 0
    merged["is_synthetic"] = False

    return merged[
        [
            "store_id",
            "product_id",
            "cat_id",
            "date",
            "units_sold",
            "price",
            "is_promo",
            "closing_stock",
            "stock_out_flag",
            "views",
            "searches",
            "oos_searches",
            "notify_me",
            "unique_sessions",
            "unavailable_pickup",
            "is_synthetic",
        ]
    ]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Validate M5 Kaggle dataset.")
    parser.add_argument("--data-dir", default="/data/raw/m5")
    args = parser.parse_args()
    summary = validate_m5_archive(args.data_dir)
    print(json.dumps(summary, indent=2))
