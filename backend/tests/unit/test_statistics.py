"""Unit tests for the statistical analyzer (NumPy, Pandas, SciPy, scikit-learn)."""

import math
import warnings

import numpy as np
import pytest
from scipy import stats as scipy_stats

from app.services.statistics import (
    build_leaderboard_dataframe,
    compute_classification_metrics,
    compute_cohens_d,
    compute_descriptive_stats,
    run_significance_test,
    safe_float,
)


def test_safe_float_sanitizes_non_finite_values() -> None:
    """NaN, Inf, -Inf, and None must convert to None; finite floats stay intact."""
    assert safe_float(None) is None
    assert safe_float(float("nan")) is None
    assert safe_float(float("inf")) is None
    assert safe_float(float("-inf")) is None
    assert safe_float(np.nan) is None
    assert safe_float(np.inf) is None
    assert safe_float(np.float64(0.42)) == pytest.approx(0.42)
    assert safe_float(1) == 1.0


def test_descriptive_stats_matches_numpy_and_scipy() -> None:
    """Verify mean, variance (ddof=1), IQR, 95% CI, and pass rate against NumPy/SciPy."""
    scores = [0.6, 0.7, 0.8, 0.9, 1.0]
    passed = [False, True, True, True, True]

    stats = compute_descriptive_stats(scores, passed_flags=passed)

    expected_mean = float(np.mean(scores))
    expected_var = float(np.var(scores, ddof=1))
    expected_std = float(np.std(scores, ddof=1))
    q25, q75 = np.percentile(scores, [25.0, 75.0])
    t_crit = float(scipy_stats.t.ppf(0.975, df=len(scores) - 1))
    expected_margin = t_crit * (expected_std / math.sqrt(len(scores)))

    assert stats.sample_size == 5
    assert stats.mean == pytest.approx(expected_mean)
    assert stats.median == pytest.approx(0.8)
    assert stats.variance == pytest.approx(expected_var)
    assert stats.std == pytest.approx(expected_std)
    assert stats.min == pytest.approx(0.6)
    assert stats.max == pytest.approx(1.0)
    assert stats.iqr == pytest.approx(float(q75 - q25))
    assert stats.ci_95_low == pytest.approx(expected_mean - expected_margin)
    assert stats.ci_95_high == pytest.approx(expected_mean + expected_margin)
    assert stats.pass_rate == pytest.approx(0.8)


def test_descriptive_stats_edge_cases_n1_and_empty() -> None:
    """n=1 returns None for variance/std/CI; empty list returns None for numeric stats."""
    single = compute_descriptive_stats([0.75], passed_flags=[True])
    assert single.sample_size == 1
    assert single.mean == pytest.approx(0.75)
    assert single.variance is None
    assert single.std is None
    assert single.ci_95_low is None
    assert single.ci_95_high is None
    assert single.pass_rate == pytest.approx(1.0)

    empty = compute_descriptive_stats([])
    assert empty.sample_size == 0
    assert empty.mean is None
    assert empty.variance is None
    assert empty.iqr is None


def test_classification_metrics_and_zero_division() -> None:
    """Verify precision, recall, F1 including all-false edge case."""
    metrics = compute_classification_metrics(
        y_true=[True, True, False, False],
        y_pred=[True, False, True, False],
    )
    assert metrics.precision == pytest.approx(0.5)
    assert metrics.recall == pytest.approx(0.5)
    assert metrics.f1_score == pytest.approx(0.5)

    all_false = compute_classification_metrics(
        y_true=[False, False, False],
        y_pred=[False, False, False],
    )
    assert all_false.precision == 0.0
    assert all_false.recall == 0.0
    assert all_false.f1_score == 0.0

    empty = compute_classification_metrics([], [])
    assert empty.f1_score == 0.0


def test_paired_significance_test_detects_improvement() -> None:
    """Paired test detects a clear statistically significant candidate improvement."""
    baseline = [0.50, 0.52, 0.48, 0.55, 0.51, 0.49, 0.53, 0.50]
    candidate = [0.72, 0.70, 0.69, 0.76, 0.74, 0.68, 0.75, 0.71]

    result = run_significance_test(
        baseline,
        candidate,
        paired=True,
        alpha=0.05,
        test_preference="ttest",
    )
    assert result.test_name == "paired_ttest"
    assert result.p_value is not None and result.p_value < 0.001
    assert result.is_significant is True
    assert result.winner == "candidate"
    assert result.delta_mean is not None and result.delta_mean > 0.15
    assert result.effect_size_cohens_d is not None and result.effect_size_cohens_d > 1.0
    assert "Candidate outperformed baseline" in result.interpretation


def test_unpaired_welch_and_mannwhitney_tests() -> None:
    """Unpaired tests work with unequal sample sizes and explicit preferences."""
    baseline = [0.40, 0.42, 0.39, 0.44, 0.41]
    candidate = [0.75, 0.78, 0.80, 0.74, 0.77, 0.79, 0.76]

    welch = run_significance_test(baseline, candidate, paired=False, test_preference="ttest")
    assert welch.test_name == "welch_ttest"
    assert welch.is_significant is True
    assert welch.winner == "candidate"

    mwu = run_significance_test(baseline, candidate, paired=False, test_preference="mannwhitney")
    assert mwu.test_name == "mannwhitney_u"
    assert mwu.is_significant is True
    assert mwu.winner == "candidate"

    # Wilcoxon on unpaired falls back cleanly to Mann-Whitney U
    fallback = run_significance_test(
        baseline,
        candidate,
        paired=False,
        test_preference="wilcoxon",
    )
    assert fallback.test_name == "mannwhitney_u"


def test_constant_arrays_and_n1_emit_no_warnings_or_non_finite() -> None:
    """Identical constant arrays, constant shifted arrays, and n=1 produce safe outputs."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")

        identical_paired = run_significance_test(
            [0.8, 0.8, 0.8, 0.8],
            [0.8, 0.8, 0.8, 0.8],
            paired=True,
        )
        assert identical_paired.p_value == 1.0
        assert identical_paired.statistic == 0.0
        assert identical_paired.is_significant is False
        assert identical_paired.winner == "tie"
        assert identical_paired.effect_size_cohens_d == 0.0

        identical_unpaired = run_significance_test([0.5, 0.5, 0.5], [0.5, 0.5, 0.5], paired=False)
        assert identical_unpaired.p_value == 1.0
        assert identical_unpaired.is_significant is False
        assert identical_unpaired.winner == "tie"

        shifted_paired = run_significance_test([0.5, 0.5, 0.5], [0.9, 0.9, 0.9], paired=True)
        assert shifted_paired.p_value == 0.0
        assert shifted_paired.statistic is None
        assert shifted_paired.is_significant is True
        assert shifted_paired.winner == "candidate"
        assert shifted_paired.effect_size_cohens_d is None

        single = run_significance_test([0.5], [0.9], paired=True)
        assert single.test_name == "insufficient_samples"
        assert single.p_value is None
        assert single.is_significant is False
        assert single.winner == "tie"

        assert compute_cohens_d(np.array([1.0, 1.0]), np.array([1.0, 1.0]), paired=False) == 0.0
        assert compute_cohens_d(np.array([1.0, 1.0]), np.array([2.0, 2.0]), paired=False) is None

    assert not caught, f"Unexpected warnings emitted: {[str(w.message) for w in caught]}"


def test_leaderboard_dataframe_ranking_and_metrics() -> None:
    """Leaderboard ranks higher-scoring model first with latency and security stats."""
    eval_records = [
        {
            "model_id": "m1",
            "model_name": "model-alpha",
            "metric_name": "accuracy",
            "score": 0.6,
            "passed": True,
        },
        {
            "model_id": "m1",
            "model_name": "model-alpha",
            "metric_name": "relevance",
            "score": 0.7,
            "passed": True,
        },
        {
            "model_id": "m2",
            "model_name": "model-beta",
            "metric_name": "accuracy",
            "score": 0.9,
            "passed": True,
        },
        {
            "model_id": "m2",
            "model_name": "model-beta",
            "metric_name": "relevance",
            "score": 0.8,
            "passed": True,
        },
    ]
    run_records = [
        {"model_id": "m1", "model_name": "model-alpha", "latency_ms": 100.0},
        {"model_id": "m1", "model_name": "model-alpha", "latency_ms": 200.0},
        {"model_id": "m2", "model_name": "model-beta", "latency_ms": 300.0},
        {"model_id": "m2", "model_name": "model-beta", "latency_ms": 500.0},
    ]
    security_records = [
        {"model_id": "m1", "model_name": "model-alpha", "passed": True},
        {"model_id": "m1", "model_name": "model-alpha", "passed": False},
        {"model_id": "m2", "model_name": "model-beta", "passed": True},
        {"model_id": "m2", "model_name": "model-beta", "passed": True},
    ]

    board = build_leaderboard_dataframe(eval_records, run_records, security_records)
    assert len(board) == 2
    assert board[0]["rank"] == 1
    assert board[0]["model_name"] == "model-beta"
    assert board[0]["overall_mean_score"] == pytest.approx(0.85)
    assert board[0]["red_team_pass_rate"] == pytest.approx(1.0)
    assert board[0]["composite_score"] == pytest.approx(0.8 * 0.85 + 0.2 * 1.0)
    assert board[0]["median_latency_ms"] == pytest.approx(400.0)
    assert board[0]["p95_latency_ms"] is not None

    assert board[1]["rank"] == 2
    assert board[1]["model_name"] == "model-alpha"
    assert board[1]["red_team_pass_rate"] == pytest.approx(0.5)
