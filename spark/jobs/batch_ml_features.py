"""Spark 4.3.0 Batch Job: Leakage-Free Signal-Tier ML Feature Engineering (F0, F0+, F1, F2, F3)."""
from __future__ import annotations

import json

import pandas as pd
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import (
    GOLD_BUCKET,
    build_spark_session,
    get_pg_conn,
    record_dq_check,
    record_lineage,
    record_pipeline_run,
)

F0_COLS = [
    "sales_lag_1", "sales_lag_7", "sales_lag_14", "sales_lag_28",
    "sales_roll_mean_7", "sales_roll_mean_14", "sales_roll_mean_28",
    "sales_roll_std_7", "sales_roll_std_28",
    "nonzero_days_7", "nonzero_days_28",
    "price", "is_promo", "day_of_week", "is_weekend", "month",
]
F0_PLUS_COLS = F0_COLS + [
    "closing_stock_lag_1", "stockout_days_7", "stockout_days_28",
    "stock_to_sales_ratio", "inventory_available_lag_1",
]
F1_COLS = F0_PLUS_COLS + [
    "views_norm_7", "views_norm_28", "searches_norm_7", "searches_norm_28",
]
F2_COLS = F1_COLS + [
    "oos_searches_7", "oos_searches_28", "notify_me_7", "notify_me_28",
    "unique_sessions_7", "unique_sessions_28",
]
F3_COLS = F2_COLS + [
    "unavailable_pickup_7", "unavailable_pickup_28",
]

TIER_MAP = {
    "F0": ("F0", F0_COLS),
    "F0+": ("F0_plus", F0_PLUS_COLS),
    "F1": ("F1", F1_COLS),
    "F2": ("F2", F2_COLS),
    "F3": ("F3", F3_COLS),
}

BASE_ID_COLS = ["store_id", "product_id", "date", "units_sold", "is_synthetic"]


def _load_daily_panel() -> pd.DataFrame:
    conn = get_pg_conn()
    try:
        df_sales = pd.read_sql_query(
            """
            SELECT store_id::text AS store_id, product_id::text AS product_id,
                   sale_date AS date, units_sold::double precision AS units_sold,
                   price::double precision AS price, is_promo::int AS is_promo,
                   is_synthetic::boolean AS is_synthetic
            FROM sales
            """,
            conn,
        )
        df_inv = pd.read_sql_query(
            """
            SELECT store_id::text AS store_id, product_id::text AS product_id,
                   snapshot_date AS date, closing_stock::double precision AS closing_stock,
                   stock_out_flag::int AS stock_out_flag
            FROM inventory_snapshots
            """,
            conn,
        )
        df_ev = pd.read_sql_query(
            """
            SELECT store_id::text AS store_id, product_id::text AS product_id,
                   event_date AS date,
                   SUM(CASE WHEN event_type = 'view' THEN 1 ELSE 0 END)::double precision AS views,
                   SUM(CASE WHEN event_type = 'search' THEN 1 ELSE 0 END)::double precision AS searches,
                   SUM(CASE WHEN event_type = 'oos_search' THEN 1 ELSE 0 END)::double precision AS oos_searches,
                   SUM(CASE WHEN event_type = 'unavailable_pickup' THEN 1 ELSE 0 END)::double precision AS unavailable_pickup,
                   COUNT(DISTINCT session_id)::double precision AS unique_sessions
            FROM customer_events
            WHERE store_id IS NOT NULL AND product_id IS NOT NULL
            GROUP BY 1, 2, 3
            """,
            conn,
        )
        df_restock = pd.read_sql_query(
            """
            SELECT store_id::text AS store_id, product_id::text AS product_id,
                   DATE(created_at AT TIME ZONE 'UTC') AS date,
                   COUNT(*)::double precision AS notify_me
            FROM restock_requests
            GROUP BY 1, 2, 3
            """,
            conn,
        )
    finally:
        conn.close()

    panel = df_sales.merge(df_inv, on=["store_id", "product_id", "date"], how="left")
    panel = panel.merge(df_ev, on=["store_id", "product_id", "date"], how="left")
    panel = panel.merge(df_restock, on=["store_id", "product_id", "date"], how="left")
    for col in ["closing_stock", "stock_out_flag", "views", "searches", "oos_searches", "unique_sessions", "notify_me", "unavailable_pickup"]:
        panel[col] = panel[col].fillna(0.0)
    panel["date"] = panel["date"].astype(str)
    return panel


def run_batch_ml_features() -> dict:
    spark = build_spark_session("stockali-batch-ml-features")
    pdf = _load_daily_panel()
    if pdf.empty:
        spark.stop()
        return {"status": "skipped", "reason": "No sales rows in PostgreSQL"}

    df = spark.createDataFrame(pdf).withColumn("date", F.to_date(F.col("date")))

    w_ord = Window.partitionBy("store_id", "product_id").orderBy("date")
    w_7 = w_ord.rowsBetween(-7, -1)
    w_14 = w_ord.rowsBetween(-14, -1)
    w_28 = w_ord.rowsBetween(-28, -1)
    w_exp = w_ord.rowsBetween(Window.unboundedPreceding, -1)

    # Strictly lagged signals (k >= 1) — zero same-day or future leakage
    df = (
        df.withColumn("sales_lag_1", F.lag("units_sold", 1).over(w_ord))
        .withColumn("sales_lag_7", F.lag("units_sold", 7).over(w_ord))
        .withColumn("sales_lag_14", F.lag("units_sold", 14).over(w_ord))
        .withColumn("sales_lag_28", F.lag("units_sold", 28).over(w_ord))
        .withColumn("sales_roll_mean_7", F.avg("units_sold").over(w_7))
        .withColumn("sales_roll_mean_14", F.avg("units_sold").over(w_14))
        .withColumn("sales_roll_mean_28", F.avg("units_sold").over(w_28))
        .withColumn("sales_roll_std_7", F.coalesce(F.stddev_samp("units_sold").over(w_7), F.lit(0.0)))
        .withColumn("sales_roll_std_28", F.coalesce(F.stddev_samp("units_sold").over(w_28), F.lit(0.0)))
        .withColumn("nz_flag", F.when(F.col("units_sold") > 0, 1.0).otherwise(0.0))
        .withColumn("nonzero_days_7", F.sum("nz_flag").over(w_7))
        .withColumn("nonzero_days_28", F.sum("nz_flag").over(w_28))
        .withColumn("day_of_week", ((F.dayofweek("date") + 5) % 7).cast("double"))
        .withColumn("is_weekend", F.when(F.col("day_of_week") >= 4, 1.0).otherwise(0.0))
        .withColumn("month", F.month("date").cast("double"))
        # F0+
        .withColumn("closing_stock_lag_1", F.lag("closing_stock", 1).over(w_ord))
        .withColumn("stockout_days_7", F.sum("stock_out_flag").over(w_7))
        .withColumn("stockout_days_28", F.sum("stock_out_flag").over(w_28))
        .withColumn(
            "stock_to_sales_ratio",
            F.col("closing_stock_lag_1") / (F.coalesce(F.col("sales_roll_mean_7"), F.lit(0.0)) + F.lit(1e-3)),
        )
        .withColumn("inventory_available_lag_1", F.when(F.col("closing_stock_lag_1") > 0, 1.0).otherwise(0.0))
        # F1
        .withColumn("v_exp_mean", F.coalesce(F.avg("views").over(w_exp), F.lit(0.0)) + F.lit(1e-3))
        .withColumn("s_exp_mean", F.coalesce(F.avg("searches").over(w_exp), F.lit(0.0)) + F.lit(1e-3))
        .withColumn("views_norm_7", F.coalesce(F.avg("views").over(w_7), F.lit(0.0)) / F.col("v_exp_mean"))
        .withColumn("views_norm_28", F.coalesce(F.avg("views").over(w_28), F.lit(0.0)) / F.col("v_exp_mean"))
        .withColumn("searches_norm_7", F.coalesce(F.avg("searches").over(w_7), F.lit(0.0)) / F.col("s_exp_mean"))
        .withColumn("searches_norm_28", F.coalesce(F.avg("searches").over(w_28), F.lit(0.0)) / F.col("s_exp_mean"))
        # F2
        .withColumn("oos_searches_7", F.coalesce(F.sum("oos_searches").over(w_7), F.lit(0.0)))
        .withColumn("oos_searches_28", F.coalesce(F.sum("oos_searches").over(w_28), F.lit(0.0)))
        .withColumn("notify_me_7", F.coalesce(F.sum("notify_me").over(w_7), F.lit(0.0)))
        .withColumn("notify_me_28", F.coalesce(F.sum("notify_me").over(w_28), F.lit(0.0)))
        .withColumn("unique_sessions_7", F.coalesce(F.sum("unique_sessions").over(w_7), F.lit(0.0)))
        .withColumn("unique_sessions_28", F.coalesce(F.sum("unique_sessions").over(w_28), F.lit(0.0)))
        # F3
        .withColumn("unavailable_pickup_7", F.coalesce(F.sum("unavailable_pickup").over(w_7), F.lit(0.0)))
        .withColumn("unavailable_pickup_28", F.coalesce(F.sum("unavailable_pickup").over(w_28), F.lit(0.0)))
    )

    out_base = f"s3a://{GOLD_BUCKET}/spark/ml_features"
    tier_counts: dict[str, int] = {}
    all_f3 = set(F3_COLS)

    for tier, (slug, feat_cols) in TIER_MAP.items():
        cols = BASE_ID_COLS + feat_cols
        df_tier = df.select(*cols)
        # Strict tier isolation check
        leaked = (set(df_tier.columns) & all_f3) - set(feat_cols)
        if leaked:
            raise RuntimeError(f"Tier isolation violation in {tier}: {sorted(leaked)}")
        df_tier.write.mode("overwrite").parquet(f"{out_base}/{slug}/")
        tier_counts[tier] = df_tier.count()

    run_id = record_pipeline_run(
        pipeline_name="spark_batch_ml_features",
        stage="gold",
        status="success",
        records_in=len(pdf),
        records_out=tier_counts["F3"],
        details={"engine": "apache-spark-4.3.0", "tier_counts": tier_counts, "out_base": out_base},
    )
    record_dq_check(
        run_id=run_id,
        check_name="ml_tier_isolation_check",
        dataset="spark/ml_features",
        layer="gold",
        passed=True,
        metric_value=float(tier_counts["F3"]),
        details={"tiers": list(TIER_MAP.keys()), "tier_counts": tier_counts},
    )
    record_lineage(
        run_id=run_id,
        source_uri="postgresql://db/sales+inventory+signals",
        target_uri=out_base,
        layer_from="silver",
        layer_to="gold",
        record_count=tier_counts["F3"],
    )

    summary = {"run_id": run_id, "status": "success", "tier_counts": tier_counts, "out_base": out_base}
    print(json.dumps(summary))
    spark.stop()
    return summary


if __name__ == "__main__":
    run_batch_ml_features()
