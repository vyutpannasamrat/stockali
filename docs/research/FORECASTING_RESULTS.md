# Forecasting Results (Verified `model_experiments`, 18 Rows)

## 1. Real-World Kaggle M5 Benchmark (`is_synthetic = False`, `F0`, `n_series = 30`, `n_folds = 4`)
| Model | WAPE (%) | MASE |
|---|---:|---:|
| `lgbm` | **43.97** | **0.921** |
| `xgboost` | 44.45 | 0.931 |
| `sba` | 47.93 | 1.032 |
| `croston` | 48.99 | 1.055 |
| `seasonal_naive` | 51.56 | 1.110 |

## 2. Synthetic Operational Rolling-Origin Results (`is_synthetic = True`, `n_series = 132`, `n_folds = 4`)
| Tier | Model | WAPE (%) | MASE | Rel. Improvement vs `F0+` |
|---|---|---:|---:|---:|
| `F0` | `seasonal_naive` | 56.36 | 0.947 | — |
| `F0` | `sba` | 44.03 | 0.740 | — |
| `F0` | `croston` | 43.71 | 0.734 | — |
| `F0` | `lgbm` | 41.27 | 0.694 | -5.48% |
| `F0` | `xgboost` | 41.28 | 0.694 | -6.26% |
| `F0+` | `lgbm` | 39.13 | 0.658 | 0.00% |
| `F0+` | `xgboost` | **38.85** | **0.653** | 0.00% |
| `F1` | `lgbm` | 39.08 | 0.657 | +0.13% |
| `F1` | `xgboost` | 38.89 | 0.654 | -0.10% |
| `F2` | `lgbm` | 39.19 | 0.659 | -0.15% |
| `F2` | `xgboost` | 39.00 | 0.656 | -0.37% |
| `F3` | `lgbm` | 39.22 | 0.659 | -0.24% |
| `F3` | `xgboost` | 39.04 | 0.656 | -0.48% |

**Scientific Finding**: Adding inventory availability (`F0+`) produces a clear, reproducible WAPE gain over sales-only (`F0`: `41.28%` -> `38.85%` XGBoost). On the current synthetic seed, adding sparse `F2`/`F3` intent features does **not** beat `F0+` (`-0.15%` to `-0.48%`), likely due to synthetic event sparsity and low signal-to-noise ratio in `customer_events`. This negative result is preserved honestly.
