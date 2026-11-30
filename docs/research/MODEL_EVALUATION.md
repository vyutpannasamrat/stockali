# Model Evaluation
Primary metrics:
- **WAPE** ($\frac{\sum |y_t - \hat{y}_t|}{\sum |y_t|} \times 100$): Scale-weighted aggregate accuracy robust to zero-sales days.
- **MASE**: Mean absolute error scaled against in-sample seasonal naive error (`< 1.0` beats naive baseline).
- **Relative WAPE Improvement**: Percentage change vs `F0+` baseline, with bootstrap confidence intervals (`ci_lower`, `ci_upper`) and `P10`/`P50`/`P90` error quantiles (`test_evaluation.py`).
