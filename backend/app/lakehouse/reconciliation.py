"""Reconciliation between Phase 1 Python Medallion / PostgreSQL and Phase 2 Apache Spark Silver/Gold."""
from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.lakehouse.storage import (
    GOLD_BUCKET,
    SILVER_BUCKET,
    list_medallion_objects,
    read_all_parquet_in_prefix,
)
from app.models import Sale


async def reconcile_spark_outputs(db: AsyncSession) -> dict[str, Any]:
    """Compare PostgreSQL + Python Medallion against Spark Silver/Gold Parquet datasets."""
    # 1. PostgreSQL baseline sales
    pg_row = (
        await db.execute(
            select(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.units_sold), 0),
                func.coalesce(func.sum(Sale.revenue), 0.0),
            )
        )
    ).one()
    pg_sales_rows = int(pg_row[0])
    pg_units_total = int(pg_row[1])
    pg_revenue_total = round(float(pg_row[2]), 2)

    # 2. Spark Gold daily_sales_by_store_product
    spark_sales_df = read_all_parquet_in_prefix(GOLD_BUCKET, "spark/daily_sales_by_store_product/")
    if spark_sales_df.empty:
        sales_recon = {
            "available": False,
            "reason": "Spark Gold daily_sales_by_store_product not yet generated",
        }
    else:
        sp_units = int(spark_sales_df["units_sold"].sum())
        sp_rev = round(float(spark_sales_df["revenue"].sum()), 2)
        sp_nulls = int(
            spark_sales_df[["store_id", "product_id", "sale_date", "units_sold"]].isna().sum().sum()
        )
        sales_recon = {
            "available": True,
            "postgres_rows": pg_sales_rows,
            "spark_gold_rows": len(spark_sales_df),
            "postgres_units_total": pg_units_total,
            "spark_units_total": sp_units,
            "units_match": pg_units_total == sp_units,
            "postgres_revenue_total": pg_revenue_total,
            "spark_revenue_total": sp_rev,
            "revenue_diff": round(abs(pg_revenue_total - sp_rev), 2),
            "revenue_match": abs(pg_revenue_total - sp_rev) <= 0.5,
            "null_key_count": sp_nulls,
        }

    # 3. Events reconciliation: Python Silver vs Spark Silver
    py_events_df = read_all_parquet_in_prefix(SILVER_BUCKET, "events/clean_events.parquet")
    sp_events_df = read_all_parquet_in_prefix(SILVER_BUCKET, "spark/events/")
    if sp_events_df.empty:
        events_recon = {
            "available": False,
            "python_silver_rows": len(py_events_df),
            "reason": "Spark Silver events not yet generated",
        }
    else:
        sp_unique_ids = int(sp_events_df["event_id"].nunique())
        sp_dups = len(sp_events_df) - sp_unique_ids
        events_recon = {
            "available": True,
            "python_silver_rows": len(py_events_df),
            "spark_silver_rows": len(sp_events_df),
            "spark_unique_event_ids": sp_unique_ids,
            "spark_duplicates": sp_dups,
            "spark_null_event_ids": int(sp_events_df["event_id"].isna().sum()),
            "counts_match": len(py_events_df) == len(sp_events_df) if not py_events_df.empty else True,
        }

    # 4. Spark Streaming & ML Features & M5 Benchmark availability
    stream_objs = list_medallion_objects(SILVER_BUCKET, prefix="spark-stream/")
    ml_objs = list_medallion_objects(GOLD_BUCKET, prefix="spark/ml_features/")
    m5_objs = list_medallion_objects(GOLD_BUCKET, prefix="m5_benchmark/")

    return {
        "sales_reconciliation": sales_recon,
        "events_reconciliation": events_recon,
        "spark_streaming_silver_objects": len(stream_objs),
        "spark_ml_feature_objects": len(ml_objs),
        "spark_m5_benchmark_objects": len(m5_objs),
    }
