"""Statistical analysis services package (NumPy, Pandas, SciPy, scikit-learn)."""

from app.services.statistics.analyzer import (
    ClassificationMetrics,
    DescriptiveStats,
    SignificanceTestResult,
    build_leaderboard_dataframe,
    compute_classification_metrics,
    compute_cohens_d,
    compute_descriptive_stats,
    run_significance_test,
    safe_float,
)

__all__ = [
    "ClassificationMetrics",
    "DescriptiveStats",
    "SignificanceTestResult",
    "build_leaderboard_dataframe",
    "compute_classification_metrics",
    "compute_cohens_d",
    "compute_descriptive_stats",
    "run_significance_test",
    "safe_float",
]
