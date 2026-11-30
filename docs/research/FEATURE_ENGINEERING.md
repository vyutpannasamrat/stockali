# Feature Engineering
Five strictly isolated feature tiers prevent leakage and isolate signal value:
- **F0**: Sales history only (`sales_lag_1/7/14/28`, `sales_roll_mean_7/14/28`, `sales_roll_std_7/28`, `nonzero_days_7/28`, `days_since_last_sale`, calendar `day_of_week`, `month`, `is_weekend`, `price`, `is_promo`).
- **F0+**: `F0` + inventory availability (`closing_stock_lag_1`, `inventory_available_lag_1`, `stock_to_sales_ratio`, `stockout_days_7/28`).
- **F1**: `F0+` + general customer activity (`views_norm_7/28`, `searches_norm_7/28`, `unique_sessions_7/28`).
- **F2**: `F1` + unavailability intent (`oos_searches_7/28`, `notify_me_7/28`).
- **F3**: `F2` + unavailable pickup signals (`unavailable_pickup_7/28`).
All lags and rolling windows use strictly `t <= origin` (`test_evaluation.py`, `test_forecasters.py`, `test_spark_phase2.py`).
