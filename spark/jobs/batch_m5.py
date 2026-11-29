"""Spark 4.3.0 Batch Job: Kaggle M5 Historical Sales-Only Benchmark (is_synthetic=False, strictly isolated)."""
from __future__ import annotations

import json
import os

from pyspark.sql import functions as F

from common import (
    GOLD_BUCKET,
    build_spark_session,
    record_dq_check,
    record_lineage,
    record_pipeline_run,
)

M5_SALES_PATH = "/data/raw/m5/sales_train_validation.csv"
M5_CALENDAR_PATH = "/data/raw/m5/calendar.csv"


def run_batch_m5(max_series: int = 300, tail_days: int = 180) -> dict:
    spark = build_spark_session("stockali-batch-m5")
    out_base = f"s3a://{GOLD_BUCKET}/m5_benchmark"

    if not os.path.exists(M5_SALES_PATH) or not os.path.exists(M5_CALENDAR_PATH):
        summary = {"status": "skipped", "reason": "M5 CSV files not found in /data/raw/m5"}
        print(json.dumps(summary))
        spark.stop()
        return summary

    df_cal = (
        spark.read.option("header", "true")
        .csv(M5_CALENDAR_PATH)
        .select(
            F.col("d").alias("d_col"),
            F.to_date(F.col("date")).alias("sale_date"),
            F.col("wm_yr_wk").cast("int").alias("wm_yr_wk"),
            F.col("wday").cast("int").alias("wday"),
            F.col("month").cast("int").alias("month"),
            F.col("year").cast("int").alias("year"),
        )
    )

    df_sales_wide = spark.read.option("header", "true").csv(M5_SALES_PATH).limit(max_series)
    day_cols = [c for c in df_sales_wide.columns if c.startswith("d_")]
    selected_days = day_cols[-tail_days:]

    # Build Spark SQL stack() expression to unpivot wide daily columns into long format
    stack_args = ", ".join([f"'{c}', cast(`{c}` as int)" for c in selected_days])
    df_long = (
        df_sales_wide.select(
            F.col("id").alias("series_id"),
            F.col("item_id"),
            F.col("dept_id"),
            F.col("cat_id"),
            F.col("store_id"),
            F.col("state_id"),
            F.expr(f"stack({len(selected_days)}, {stack_args}) as (d_col, units_sold)"),
        )
        .join(F.broadcast(df_cal), on="d_col", how="left")
        .withColumn("is_synthetic", F.lit(False))
        .withColumn("dataset_source", F.lit("kaggle_m5"))
    )

    df_daily_store_cat = df_long.groupBy(
        "state_id", "store_id", "cat_id", "sale_date", "is_synthetic", "dataset_source"
    ).agg(
        F.sum("units_sold").alias("units_sold"),
        F.countDistinct("item_id").alias("item_count"),
    )
    daily_uri = f"{out_base}/daily_store_category_sales/"
    df_daily_store_cat.write.mode("overwrite").parquet(daily_uri)

    df_series_summary = df_long.groupBy(
        "series_id", "item_id", "dept_id", "cat_id", "store_id", "state_id", "is_synthetic", "dataset_source"
    ).agg(
        F.sum("units_sold").alias("total_units_sold"),
        F.round(F.avg("units_sold"), 4).alias("mean_daily_units"),
        F.sum(F.when(F.col("units_sold") == 0, 1).otherwise(0)).alias("zero_sale_days"),
        F.count("*").alias("num_days"),
    )
    series_uri = f"{out_base}/series_summary/"
    df_series_summary.write.mode("overwrite").parquet(series_uri)

    daily_cnt = df_daily_store_cat.count()
    series_cnt = df_series_summary.count()
    non_synth_viol = df_daily_store_cat.filter(F.col("is_synthetic") != False).count()  # noqa: E712

    run_id = record_pipeline_run(
        pipeline_name="spark_batch_m5_benchmark",
        stage="gold",
        status="success",
        records_in=series_cnt * len(selected_days),
        records_out=daily_cnt,
        details={
            "engine": "apache-spark-4.3.0",
            "is_synthetic": False,
            "series_count": series_cnt,
            "days_window": len(selected_days),
            "daily_store_cat_rows": daily_cnt,
        },
    )
    record_dq_check(
        run_id=run_id,
        check_name="m5_non_synthetic_isolation",
        dataset="m5_benchmark/daily_store_category_sales",
        layer="gold",
        passed=(non_synth_viol == 0 and daily_cnt > 0),
        metric_value=float(daily_cnt),
        details={"non_synthetic_violations": non_synth_viol, "series_count": series_cnt},
    )
    record_lineage(
        run_id=run_id,
        source_uri="file:///data/raw/m5/sales_train_validation.csv",
        target_uri=daily_uri,
        layer_from="raw",
        layer_to="gold",
        record_count=daily_cnt,
    )

    summary = {
        "run_id": run_id,
        "status": "success",
        "is_synthetic": False,
        "series_count": series_cnt,
        "days_window": len(selected_days),
        "daily_store_cat_rows": daily_cnt,
        "daily_uri": daily_uri,
        "series_uri": series_uri,
    }
    print(json.dumps(summary))
    spark.stop()
    return summary


if __name__ == "__main__":
    run_batch_m5()
