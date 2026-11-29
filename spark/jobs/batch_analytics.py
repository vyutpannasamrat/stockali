"""Spark 4.3.0 Batch Job: Operational + Silver Events -> Idempotent Gold Parquet Aggregates."""
from __future__ import annotations

import json

import pandas as pd
from pyspark.sql import functions as F

from common import (
    GOLD_BUCKET,
    SILVER_BUCKET,
    build_spark_session,
    get_pg_conn,
    record_dq_check,
    record_lineage,
    record_pipeline_run,
)


def _load_pg_table(query: str) -> pd.DataFrame:
    conn = get_pg_conn()
    try:
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()


def run_batch_analytics() -> dict:
    spark = build_spark_session("stockali-batch-analytics")
    gold_base = f"s3a://{GOLD_BUCKET}/spark"
    silver_events_path = f"s3a://{SILVER_BUCKET}/spark/events/"

    # Load operational sales & inventory from PostgreSQL
    pdf_sales = _load_pg_table(
        """
        SELECT store_id::text AS store_id,
               product_id::text AS product_id,
               sale_date::text AS sale_date,
               units_sold::int AS units_sold,
               revenue::double precision AS revenue,
               price::double precision AS price,
               is_promo::boolean AS is_promo,
               is_synthetic::boolean AS is_synthetic
        FROM sales
        """
    )
    pdf_inv = _load_pg_table(
        """
        SELECT store_id::text AS store_id,
               product_id::text AS product_id,
               snapshot_date::text AS snapshot_date,
               closing_stock::int AS closing_stock,
               stock_out_flag::boolean AS stock_out_flag,
               is_synthetic::boolean AS is_synthetic
        FROM inventory_snapshots
        """
    )

    df_sales = (
        spark.createDataFrame(pdf_sales)
        .withColumn("store_id", F.lower(F.trim(F.col("store_id"))))
        .withColumn("product_id", F.lower(F.trim(F.col("product_id"))))
        .withColumn("sale_date", F.to_date(F.col("sale_date")))
    )
    df_inv = (
        spark.createDataFrame(pdf_inv)
        .withColumn("store_id", F.lower(F.trim(F.col("store_id"))))
        .withColumn("product_id", F.lower(F.trim(F.col("product_id"))))
        .withColumn("snapshot_date", F.to_date(F.col("snapshot_date")))
    )

    # Read Spark Silver events if present
    try:
        df_events = spark.read.parquet(silver_events_path)
    except Exception:
        df_events = None

    # 1. Daily sales by store & product
    df_daily_sales = df_sales.groupBy("store_id", "product_id", "sale_date", "is_synthetic").agg(
        F.sum("units_sold").alias("units_sold"),
        F.round(F.sum("revenue"), 2).alias("revenue"),
        F.round(F.avg("price"), 2).alias("avg_price"),
        F.max(F.col("is_promo").cast("int")).alias("had_promo"),
    )
    daily_sales_uri = f"{gold_base}/daily_sales_by_store_product/"
    df_daily_sales.write.mode("overwrite").parquet(daily_sales_uri)
    daily_sales_cnt = df_daily_sales.count()

    # 2. Weekly sales by store & product
    df_weekly_sales = (
        df_daily_sales.withColumn("week_start", F.date_trunc("week", F.col("sale_date")).cast("date"))
        .groupBy("store_id", "product_id", "week_start", "is_synthetic")
        .agg(
            F.sum("units_sold").alias("units_sold"),
            F.round(F.sum("revenue"), 2).alias("revenue"),
            F.count("*").alias("active_days"),
        )
    )
    weekly_sales_uri = f"{gold_base}/weekly_sales_by_store_product/"
    df_weekly_sales.write.mode("overwrite").parquet(weekly_sales_uri)

    # 3. Daily inventory changes
    df_daily_inv = df_inv.groupBy("store_id", "product_id", "snapshot_date", "is_synthetic").agg(
        F.avg("closing_stock").alias("closing_stock"),
        F.max(F.col("stock_out_flag").cast("int")).alias("stock_out_flag"),
    )
    daily_inv_uri = f"{gold_base}/daily_inventory_changes/"
    df_daily_inv.write.mode("overwrite").parquet(daily_inv_uri)

    # 4 & 5. Daily OOS searches & Daily Restock requests from Spark Silver events
    oos_cnt = 0
    restock_cnt = 0
    if df_events is not None and df_events.head(1):
        df_ev = df_events.withColumn("event_day", F.to_date(F.col("event_timestamp_utc")))
        df_oos = (
            df_ev.filter(F.col("event_type") == "customer.oos_search")
            .groupBy("store_id", "product_id", "event_day")
            .agg(F.count("*").alias("oos_search_count"))
        )
        df_oos.write.mode("overwrite").parquet(f"{gold_base}/daily_oos_searches/")
        oos_cnt = df_oos.count()

        df_restock = (
            df_ev.filter(F.col("event_type") == "restock.requested")
            .groupBy("store_id", "product_id", "event_day")
            .agg(F.count("*").alias("restock_request_count"))
        )
        df_restock.write.mode("overwrite").parquet(f"{gold_base}/daily_restock_requests/")
        restock_cnt = df_restock.count()

        df_ev_product = df_ev.groupBy("product_id").agg(
            F.sum(F.when(F.col("event_type") == "customer.oos_search", 1).otherwise(0)).alias("oos_searches"),
            F.sum(F.when(F.col("event_type") == "restock.requested", 1).otherwise(0)).alias("restock_requests"),
            F.sum(F.when(F.col("event_type") == "pickup.unavailable", 1).otherwise(0)).alias("unavailable_pickups"),
        )
        df_ev_store = df_ev.groupBy("store_id").agg(
            F.sum(F.when(F.col("event_type") == "customer.oos_search", 1).otherwise(0)).alias("oos_searches"),
            F.sum(F.when(F.col("event_type") == "restock.requested", 1).otherwise(0)).alias("restock_requests"),
            F.sum(F.when(F.col("event_type") == "pickup.unavailable", 1).otherwise(0)).alias("unavailable_pickups"),
        )
    else:
        df_ev_product = spark.createDataFrame([], "product_id string, oos_searches long, restock_requests long, unavailable_pickups long")
        df_ev_store = spark.createDataFrame([], "store_id string, oos_searches long, restock_requests long, unavailable_pickups long")

    # 6. Product demand summary (observed sales kept strictly separate from unmet demand signals)
    df_prod_sales = df_daily_sales.groupBy("product_id", "is_synthetic").agg(
        F.sum("units_sold").alias("observed_units_sold"),
        F.round(F.sum("revenue"), 2).alias("observed_revenue"),
    )
    df_prod_summary = (
        df_prod_sales.join(df_ev_product, on="product_id", how="left")
        .fillna(0, subset=["oos_searches", "restock_requests", "unavailable_pickups"])
    )
    df_prod_summary.write.mode("overwrite").parquet(f"{gold_base}/product_demand_summary/")

    # 7. Store demand summary
    df_store_sales = df_daily_sales.groupBy("store_id", "is_synthetic").agg(
        F.sum("units_sold").alias("observed_units_sold"),
        F.round(F.sum("revenue"), 2).alias("observed_revenue"),
    )
    df_store_summary = (
        df_store_sales.join(df_ev_store, on="store_id", how="left")
        .fillna(0, subset=["oos_searches", "restock_requests", "unavailable_pickups"])
    )
    df_store_summary.write.mode("overwrite").parquet(f"{gold_base}/store_demand_summary/")

    run_id = record_pipeline_run(
        pipeline_name="spark_batch_analytics",
        stage="gold",
        status="success",
        records_in=len(pdf_sales) + len(pdf_inv),
        records_out=daily_sales_cnt,
        details={
            "engine": "apache-spark-4.3.0",
            "daily_sales_rows": daily_sales_cnt,
            "weekly_sales_rows": df_weekly_sales.count(),
            "daily_inventory_rows": df_daily_inv.count(),
            "daily_oos_rows": oos_cnt,
            "daily_restock_rows": restock_cnt,
        },
    )
    record_dq_check(
        run_id=run_id,
        check_name="spark_gold_non_negative_sales",
        dataset="spark/daily_sales_by_store_product",
        layer="gold",
        passed=bool(df_daily_sales.filter(F.col("units_sold") < 0).count() == 0),
        metric_value=float(daily_sales_cnt),
        details={"daily_sales_rows": daily_sales_cnt},
    )
    record_lineage(
        run_id=run_id,
        source_uri="postgresql://db/sales+inventory_snapshots",
        target_uri=daily_sales_uri,
        layer_from="silver",
        layer_to="gold",
        record_count=daily_sales_cnt,
    )

    summary = {
        "run_id": run_id,
        "status": "success",
        "daily_sales_rows": daily_sales_cnt,
        "weekly_sales_rows": df_weekly_sales.count(),
        "daily_inventory_rows": df_daily_inv.count(),
        "daily_oos_rows": oos_cnt,
        "daily_restock_rows": restock_cnt,
        "gold_base": gold_base,
    }
    print(json.dumps(summary))
    spark.stop()
    return summary


if __name__ == "__main__":
    run_batch_analytics()
