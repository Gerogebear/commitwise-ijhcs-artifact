# Data Dictionary

The public data are processed source-data tables for manuscript figures. They are not raw participant traces.

## Files

| File | Supports | Description |
|---|---|---|
| `study1_results_source_data.csv` | Study 1 main results figure | Aggregate model performance, held-out derived participant summaries, modality ablation, and feature evidence. |
| `study1_appendix_audit_source_data.csv` | Study 1 appendix audit figure | Calibration, threshold sensitivity, held-out summaries, and window-composition counts. |
| `study2_results_source_data.csv` | Study 2 main results figure | Aggregate response distributions and user rating summaries. |
| `study2_appendix_audit_source_data_sanitized.csv` | Study 2 appendix audit figure | Sanitized session-level derived rows and feature-stability summaries. |

## Common Columns

| Column | Meaning |
|---|---|
| `panel` | Figure panel or analysis block. |
| `participant_id` | Non-linkable public identifier where participant-level derived rows are necessary. Study 1 held-out rows use `H01-H04`; Study 2 rows use `U01-U10`. These are not original participant identifiers. |
| `session_id` | Non-linkable public session label. Study 2 rows use `R01-R10`; these are not original session identifiers. |
| `rows` | Number of windows or observations in the summary row. |
| `count` | Count for a category. |
| `share` | Proportion in `0..1`. |
| `mean` | Mean score for a rating or metric. |
| `sd` | Standard deviation. |
| `value` | Category label, action label, feature name, or metric value depending on panel. |

## Study 1 Metric Columns

| Column | Meaning |
|---|---|
| `r2` | Coefficient of determination for continuous fatigue-score prediction. |
| `mae` | Mean absolute error for continuous fatigue-score prediction. |
| `macro_f1` | Macro F1 after mapping continuous scores to fatigue bands. |
| `metric` | Metric name in long-form appendix tables. |
| `x`, `y` | Plot coordinates for calibration or threshold-sensitivity panels. |

## Study 2 Columns

| Column | Meaning |
|---|---|
| `fatigue_score` | Derived fatigue score used by the commit-time support logic. |
| `code_risk` | Code-risk label assigned in the Stage 2 decision packet. |
| `lines_changed` | Derived code-change size used in source-data summaries. |
| `mean_pct` | Mean feature-contribution percentage. |
| `ci95_low_pct`, `ci95_high_pct` | 95% confidence interval bounds for feature-contribution percentage. |
| `sessions_nonzero` | Number of sessions with non-zero contribution for a feature. |

## Missing Values

Blank cells are intentionally blank because the column is not applicable for that row's panel.
