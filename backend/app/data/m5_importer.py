"""
M5 Forecasting Dataset Importer (Dataset A).

M5 provides historical daily unit sales, sell prices, store/item hierarchy,
and calendar features (e.g. SNAP, events).
It does NOT contain customer search events, complete stock availability records,
or notify-me interactions.

Usage (once M5 CSV files are placed in /app/data/m5/):
    python -m app.data.m5_importer --data-dir /app/data/m5 --limit-items 50
"""
import argparse
import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


def load_m5_sales(data_dir: str | Path, limit_items: int = 50) -> pd.DataFrame:
    """
    Load and melt M5 sales_train_validation.csv + calendar.csv into normalized
    daily sales records.

    Raises FileNotFoundError with clear instructions if M5 CSVs are not present.
    """
    base = Path(data_dir)
    sales_path = base / "sales_train_validation.csv"
    calendar_path = base / "calendar.csv"

    if not sales_path.exists() or not calendar_path.exists():
        raise FileNotFoundError(
            f"M5 dataset files not found in {base}. "
            "Download from https://www.kaggle.com/competitions/m5-forecasting-accuracy/data "
            "and place sales_train_validation.csv and calendar.csv in that directory. "
            "Note: M5 contains historical sales/calendar/prices only — no customer search or "
            "notify-me signals."
        )

    sales_df = pd.read_csv(sales_path).head(limit_items)
    cal_df = pd.read_csv(calendar_path)[["d", "date", "wm_yr_wk", "event_name_1"]]

    id_cols = ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"]
    day_cols = [c for c in sales_df.columns if c.startswith("d_")]

    melted = sales_df.melt(
        id_vars=id_cols,
        value_vars=day_cols,
        var_name="d",
        value_name="units_sold",
    )
    merged = melted.merge(cal_df, on="d", how="left")
    merged["sale_date"] = pd.to_datetime(merged["date"]).dt.date
    merged["is_promo"] = merged["event_name_1"].notna()
    merged["is_synthetic"] = False
    return merged


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Validate and preview M5 dataset import.")
    parser.add_argument("--data-dir", default="/app/data/m5")
    parser.add_argument("--limit-items", type=int, default=20)
    args = parser.parse_args()
    try:
        df = load_m5_sales(args.data_dir, args.limit_items)
        print(f"Loaded {len(df)} M5 daily rows across {df['item_id'].nunique()} items.")
    except FileNotFoundError as exc:
        logger.warning(str(exc))
