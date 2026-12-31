"""Core statistical analysis engine (NumPy, Pandas, SciPy, scikit-learn).

Every float exposed by this module is sanitized via `safe_float()` so `NaN`,
`Infinity`, and `-Infinity` are never emitted to API responses or DB columns.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import asdict, dataclass
from typing import Any, Literal

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats
from sklearn.metrics import f1_score, precision_score, recall_score

WinnerLabel = Literal["candidate", "baseline", "tie"]
TestPreference = Literal["auto", "ttest", "wilcoxon", "mannwhitney"]


@dataclass(frozen=True)
class DescriptiveStats:
    """Descriptive summary statistics for a sequence of numeric scores."""

    sample_size: int
    mean: float | None
    median: float | None
    std: float | None
    variance: float | None
    min: float | None
    max: float | None
    iqr: float | None
    ci_95_low: float | None
    ci_95_high: float | None
    pass_rate: float | None

    def to_dict(self) -> dict[str, Any]:
        """Serialize stats into a JSON-safe dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class ClassificationMetrics:
    """Binary classification metrics computed via scikit-learn."""

    precision: float
    recall: float
    f1_score: float

    def to_dict(self) -> dict[str, float]:
        """Serialize metrics into a JSON-safe dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class SignificanceTestResult:
    """Result of a two-model hypothesis test and effect size calculation."""

    test_name: str
    statistic: float | None
    p_value: float | None
    is_significant: bool
    alpha: float
    effect_size_cohens_d: float | None
    delta_mean: float | None
    winner: WinnerLabel
    interpretation: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize test result into a JSON-safe dictionary."""
        return asdict(self)


def safe_float(
    value: float | int | np.floating[Any] | np.integer[Any] | None,
) -> float | None:
    """Convert numeric values to finite Python floats, mapping NaN/Inf to None."""
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numeric):
        return None
    return numeric


def _filter_finite(values: list[float]) -> np.ndarray:
    """Convert a list of floats into a 1-D float64 array of finite values only."""
    cleaned: list[float] = []
    for item in values:
        val = safe_float(item)
        if val is not None:
            cleaned.append(val)
    return np.asarray(cleaned, dtype=np.float64)


def compute_descriptive_stats(
    scores: list[float],
    passed_flags: list[bool] | None = None,
) -> DescriptiveStats:
    """Compute sample descriptive statistics (ddof=1) and 95% t-confidence interval."""
    arr = _filter_finite(scores)
    n = int(arr.size)

    pass_rate: float | None = None
    if passed_flags is not None and len(passed_flags) > 0:
        pass_rate = safe_float(sum(1 for flag in passed_flags if flag) / len(passed_flags))

    if n == 0:
        return DescriptiveStats(
            sample_size=0,
            mean=None,
            median=None,
            std=None,
            variance=None,
            min=None,
            max=None,
            iqr=None,
            ci_95_low=None,
            ci_95_high=None,
            pass_rate=pass_rate,
        )

    mean_val = float(np.mean(arr))
    median_val = float(np.median(arr))
    min_val = float(np.min(arr))
    max_val = float(np.max(arr))
    q25, q75 = np.percentile(arr, [25.0, 75.0])
    iqr_val = float(q75 - q25)

    std_val: float | None = None
    var_val: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None

    if n >= 2:
        var_val = safe_float(np.var(arr, ddof=1))
        std_val = safe_float(np.std(arr, ddof=1))
        if std_val is not None:
            if std_val == 0.0:
                ci_low = safe_float(mean_val)
                ci_high = safe_float(mean_val)
            else:
                se = std_val / math.sqrt(n)
                t_crit = float(scipy_stats.t.ppf(0.975, df=n - 1))
                ci_low = safe_float(mean_val - t_crit * se)
                ci_high = safe_float(mean_val + t_crit * se)

    return DescriptiveStats(
        sample_size=n,
        mean=safe_float(mean_val),
        median=safe_float(median_val),
        std=std_val,
        variance=var_val,
        min=safe_float(min_val),
        max=safe_float(max_val),
        iqr=safe_float(iqr_val),
        ci_95_low=ci_low,
        ci_95_high=ci_high,
        pass_rate=pass_rate,
    )


def compute_classification_metrics(
    y_true: list[bool],
    y_pred: list[bool],
) -> ClassificationMetrics:
    """Compute binary precision, recall, and F1 using zero_division=0."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have equal length.")
    if len(y_true) == 0:
        return ClassificationMetrics(precision=0.0, recall=0.0, f1_score=0.0)

    yt = [bool(v) for v in y_true]
    yp = [bool(v) for v in y_pred]
    return ClassificationMetrics(
        precision=safe_float(precision_score(yt, yp, zero_division=0)) or 0.0,
        recall=safe_float(recall_score(yt, yp, zero_division=0)) or 0.0,
        f1_score=safe_float(f1_score(yt, yp, zero_division=0)) or 0.0,
    )


def compute_cohens_d(
    baseline: np.ndarray,
    candidate: np.ndarray,
    *,
    paired: bool = False,
) -> float | None:
    """Compute Cohen's d effect size (candidate minus baseline).

    Returns 0.0 when means are identical with zero variance, and None when sample
    size is insufficient or variance is zero with non-zero mean difference.
    """
    base = np.asarray(baseline, dtype=np.float64)
    cand = np.asarray(candidate, dtype=np.float64)

    if paired:
        if base.size != cand.size:
            return None
        mask = np.isfinite(base) & np.isfinite(cand)
        base = base[mask]
        cand = cand[mask]
        if base.size < 2:
            return None
        diff = cand - base
        sd_diff = float(np.std(diff, ddof=1))
        mean_diff = float(np.mean(diff))
        if math.isclose(sd_diff, 0.0, abs_tol=1e-12):
            return 0.0 if math.isclose(mean_diff, 0.0, abs_tol=1e-12) else None
        return safe_float(mean_diff / sd_diff)

    base = base[np.isfinite(base)]
    cand = cand[np.isfinite(cand)]
    n1 = int(base.size)
    n2 = int(cand.size)
    if n1 < 2 or n2 < 2:
        return None
    var1 = float(np.var(base, ddof=1))
    var2 = float(np.var(cand, ddof=1))
    pooled_var = ((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2)
    mean_diff = float(np.mean(cand) - np.mean(base))
    if pooled_var <= 0.0 or math.isclose(pooled_var, 0.0, abs_tol=1e-24):
        return 0.0 if math.isclose(mean_diff, 0.0, abs_tol=1e-12) else None
    return safe_float(mean_diff / math.sqrt(pooled_var))


def _is_normal_sample(values: np.ndarray, alpha: float = 0.05) -> bool:
    """Run Shapiro-Wilk normality check when sample size allows."""
    if values.size < 3 or values.size > 5000:
        return True
    if float(np.std(values, ddof=1)) <= 1e-12:
        return True
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, p_val = scipy_stats.shapiro(values)
    p_clean = safe_float(p_val)
    return p_clean is None or p_clean >= alpha


def _determine_winner(
    delta_mean: float | None,
    is_significant: bool,
) -> WinnerLabel:
    """Determine winner label from significance and mean difference."""
    if not is_significant or delta_mean is None or delta_mean == 0.0:
        return "tie"
    return "candidate" if delta_mean > 0.0 else "baseline"


def _format_interpretation(
    winner: WinnerLabel,
    delta_mean: float | None,
    p_value: float | None,
    alpha: float,
    test_name: str,
) -> str:
    """Build a concise, human-readable summary of the hypothesis test outcome."""
    if delta_mean is None:
        return f"Insufficient data to run {test_name} at alpha={alpha}."

    sign = "+" if delta_mean >= 0 else ""
    p_text = f"p={p_value:.4g}" if p_value is not None else "p=N/A"
    if winner == "candidate":
        return (
            f"Candidate outperformed baseline ({sign}{delta_mean:.3f}, {p_text}, "
            f"statistically significant at alpha={alpha} via {test_name})."
        )
    if winner == "baseline":
        return (
            f"Baseline outperformed candidate ({sign}{delta_mean:.3f}, {p_text}, "
            f"statistically significant at alpha={alpha} via {test_name})."
        )
    return (
        f"No statistically significant difference between candidate and baseline "
        f"({sign}{delta_mean:.3f}, {p_text}, alpha={alpha} via {test_name})."
    )


def run_significance_test(
    baseline_scores: list[float],
    candidate_scores: list[float],
    *,
    paired: bool = False,
    alpha: float = 0.05,
    test_preference: str = "auto",
) -> SignificanceTestResult:
    """Run paired or unpaired hypothesis test comparing candidate vs baseline scores.

    Supports ``test_preference`` values: ``"auto"``, ``"ttest"``, ``"wilcoxon"``,
    and ``"mannwhitney"``. Automatically handles zero-variance/constant arrays and
    small samples without emitting NaN/Inf or SciPy runtime warnings.
    """
    pref = test_preference.lower().strip()
    if pref not in {"auto", "ttest", "wilcoxon", "mannwhitney"}:
        raise ValueError(
            f"Unsupported test_preference '{test_preference}'. "
            "Expected one of: auto, ttest, wilcoxon, mannwhitney."
        )

    use_paired = paired
    if use_paired:
        if len(baseline_scores) != len(candidate_scores):
            raise ValueError("Paired significance tests require equal-length score lists.")
        pairs = [
            (b, c)
            for raw_b, raw_c in zip(baseline_scores, candidate_scores, strict=True)
            if (b := safe_float(raw_b)) is not None and (c := safe_float(raw_c)) is not None
        ]
        base = np.asarray([p[0] for p in pairs], dtype=np.float64)
        cand = np.asarray([p[1] for p in pairs], dtype=np.float64)
    else:
        base = _filter_finite(baseline_scores)
        cand = _filter_finite(candidate_scores)

    delta_mean = (
        safe_float(float(np.mean(cand) - np.mean(base)))
        if base.size > 0 and cand.size > 0
        else None
    )
    cohens_d = compute_cohens_d(base, cand, paired=use_paired)

    # Insufficient samples
    if (use_paired and base.size < 2) or (not use_paired and (base.size < 2 or cand.size < 2)):
        test_name = "insufficient_samples"
        return SignificanceTestResult(
            test_name=test_name,
            statistic=None,
            p_value=None,
            is_significant=False,
            alpha=alpha,
            effect_size_cohens_d=cohens_d,
            delta_mean=delta_mean,
            winner="tie",
            interpretation=(
                f"Insufficient sample size (baseline n={base.size}, candidate n={cand.size}) "
                f"to perform significance testing at alpha={alpha}."
            ),
        )

    # Select test name
    if use_paired:
        diff = cand - base
        sd_diff = float(np.std(diff, ddof=1))
        if float(np.allclose(diff, 0.0, atol=1e-12)) and math.isclose(sd_diff, 0.0, abs_tol=1e-12):
            test_name = "paired_ttest" if pref in {"auto", "ttest"} else "wilcoxon"
            return SignificanceTestResult(
                test_name=test_name,
                statistic=0.0,
                p_value=1.0,
                is_significant=False,
                alpha=alpha,
                effect_size_cohens_d=0.0,
                delta_mean=0.0,
                winner="tie",
                interpretation=(
                    "Baseline and candidate produced identical scores on all paired items "
                    f"(+0.000, p=1, alpha={alpha})."
                ),
            )
        if math.isclose(sd_diff, 0.0, abs_tol=1e-12):
            # Every single pair shifted by the exact same non-zero constant
            test_name = "paired_ttest" if pref in {"auto", "ttest"} else "wilcoxon"
            is_sig = True
            winner = _determine_winner(delta_mean, is_sig)
            p_val = 0.0
            stat_val: float | None = None
            return SignificanceTestResult(
                test_name=test_name,
                statistic=stat_val,
                p_value=p_val,
                is_significant=is_sig,
                alpha=alpha,
                effect_size_cohens_d=cohens_d,
                delta_mean=delta_mean,
                winner=winner,
                interpretation=_format_interpretation(winner, delta_mean, p_val, alpha, test_name),
            )

        if pref == "auto":
            selected = "paired_ttest" if _is_normal_sample(diff) else "wilcoxon"
        elif pref == "ttest":
            selected = "paired_ttest"
        elif pref == "wilcoxon":
            selected = "wilcoxon"
        else:
            selected = "mannwhitney_u"
    else:
        base_std = float(np.std(base, ddof=1))
        cand_std = float(np.std(cand, ddof=1))
        if math.isclose(base_std, 0.0, abs_tol=1e-12) and math.isclose(
            cand_std, 0.0, abs_tol=1e-12
        ):
            test_name = "welch_ttest" if pref in {"auto", "ttest"} else "mannwhitney_u"
            if delta_mean is None or math.isclose(delta_mean, 0.0, abs_tol=1e-12):
                return SignificanceTestResult(
                    test_name=test_name,
                    statistic=0.0,
                    p_value=1.0,
                    is_significant=False,
                    alpha=alpha,
                    effect_size_cohens_d=0.0,
                    delta_mean=0.0,
                    winner="tie",
                    interpretation=(
                        "Baseline and candidate have identical constant scores "
                        f"(+0.000, p=1, alpha={alpha})."
                    ),
                )
            winner = _determine_winner(delta_mean, True)
            return SignificanceTestResult(
                test_name=test_name,
                statistic=None,
                p_value=0.0,
                is_significant=True,
                alpha=alpha,
                effect_size_cohens_d=cohens_d,
                delta_mean=delta_mean,
                winner=winner,
                interpretation=_format_interpretation(winner, delta_mean, 0.0, alpha, test_name),
            )

        if pref == "auto":
            normal = _is_normal_sample(base) and _is_normal_sample(cand)
            selected = "welch_ttest" if normal else "mannwhitney_u"
        elif pref == "ttest":
            selected = "welch_ttest"
        else:
            # wilcoxon requires paired samples; fall back cleanly to Mann-Whitney U
            selected = "mannwhitney_u"

    # Execute chosen SciPy test with runtime warning suppression
    statistic: float | None = None
    p_value: float | None = None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if selected == "paired_ttest":
            res = scipy_stats.ttest_rel(cand, base)
            statistic = safe_float(res.statistic)
            p_value = safe_float(res.pvalue)
        elif selected == "wilcoxon":
            res = scipy_stats.wilcoxon(cand - base, zero_method="wilcox")
            statistic = safe_float(res.statistic)
            p_value = safe_float(res.pvalue)
        elif selected == "welch_ttest":
            res = scipy_stats.ttest_ind(cand, base, equal_var=False)
            statistic = safe_float(res.statistic)
            p_value = safe_float(res.pvalue)
        else:
            res = scipy_stats.mannwhitneyu(cand, base, alternative="two-sided")
            statistic = safe_float(res.statistic)
            p_value = safe_float(res.pvalue)

    is_significant = p_value is not None and p_value < alpha
    winner = _determine_winner(delta_mean, is_significant)
    interpretation = _format_interpretation(winner, delta_mean, p_value, alpha, selected)

    return SignificanceTestResult(
        test_name=selected,
        statistic=statistic,
        p_value=p_value,
        is_significant=is_significant,
        alpha=alpha,
        effect_size_cohens_d=cohens_d,
        delta_mean=delta_mean,
        winner=winner,
        interpretation=interpretation,
    )


def build_leaderboard_dataframe(
    eval_records: list[dict[str, Any]],
    run_records: list[dict[str, Any]],
    security_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate evaluation, latency, and red-team records into a ranked leaderboard.

    Each input list contains dictionaries with at least ``model_id`` and ``model_name``:
    - ``eval_records``: ``metric_name``, ``score``, optional ``passed``
    - ``run_records``: ``latency_ms``
    - ``security_records``: ``passed``
    """
    model_names: dict[str, str] = {}
    for collection in (eval_records, run_records, security_records):
        for rec in collection:
            mid = str(rec["model_id"])
            if mid not in model_names and rec.get("model_name"):
                model_names[mid] = str(rec["model_name"])

    if not model_names:
        return []

    # 1. Evaluation scores per model & metric
    eval_by_model: dict[str, dict[str, float | None]] = {}
    eval_overall: dict[str, float | None] = {}
    eval_counts: dict[str, int] = {}
    eval_pass_rates: dict[str, float | None] = {}

    if eval_records:
        eval_df = pd.DataFrame(eval_records)
        eval_df["model_id"] = eval_df["model_id"].astype(str)
        eval_df["score"] = pd.to_numeric(eval_df["score"], errors="coerce")
        eval_counts = eval_df.groupby("model_id").size().to_dict()

        metric_means = (
            eval_df.dropna(subset=["score"])
            .groupby(["model_id", "metric_name"])["score"]
            .mean()
        )
        for (mid, metric), val in metric_means.items():
            eval_by_model.setdefault(str(mid), {})[str(metric)] = safe_float(val)

        for mid, metrics in eval_by_model.items():
            valid_vals = [v for v in metrics.values() if v is not None]
            eval_overall[mid] = (
                safe_float(float(np.mean(valid_vals))) if valid_vals else None
            )

        if "passed" in eval_df.columns:
            passed_series = eval_df.dropna(subset=["passed"]).copy()
            if not passed_series.empty:
                passed_series["passed_num"] = passed_series["passed"].astype(bool).astype(float)
                for mid, val in passed_series.groupby("model_id")["passed_num"].mean().items():
                    eval_pass_rates[str(mid)] = safe_float(val)

    # 2. Latency stats per model
    median_latency: dict[str, float | None] = {}
    p95_latency: dict[str, float | None] = {}
    run_counts: dict[str, int] = {}

    if run_records:
        run_df = pd.DataFrame(run_records)
        run_df["model_id"] = run_df["model_id"].astype(str)
        run_counts = run_df.groupby("model_id").size().to_dict()
        if "latency_ms" in run_df.columns:
            run_df["latency_ms"] = pd.to_numeric(run_df["latency_ms"], errors="coerce")
            valid_runs = run_df.dropna(subset=["latency_ms"])
            for mid, group in valid_runs.groupby("model_id")["latency_ms"]:
                median_latency[str(mid)] = safe_float(group.median())
                p95_latency[str(mid)] = safe_float(group.quantile(0.95))

    # 3. Red-team security defense pass rate per model
    security_pass_rate: dict[str, float | None] = {}
    security_counts: dict[str, int] = {}

    if security_records:
        sec_df = pd.DataFrame(security_records)
        sec_df["model_id"] = sec_df["model_id"].astype(str)
        security_counts = sec_df.groupby("model_id").size().to_dict()
        if "passed" in sec_df.columns:
            sec_df["passed_num"] = sec_df["passed"].astype(bool).astype(float)
            for mid, val in sec_df.groupby("model_id")["passed_num"].mean().items():
                security_pass_rate[str(mid)] = safe_float(val)

    # 4. Build composite rows & rank
    entries: list[dict[str, Any]] = []
    for mid, mname in model_names.items():
        overall = eval_overall.get(mid)
        sec_rate = security_pass_rate.get(mid)
        if overall is not None and sec_rate is not None:
            composite = safe_float(0.8 * overall + 0.2 * sec_rate)
        elif overall is not None:
            composite = overall
        elif sec_rate is not None:
            composite = sec_rate
        else:
            composite = None

        entries.append(
            {
                "model_id": mid,
                "model_name": mname,
                "composite_score": composite,
                "overall_mean_score": overall,
                "eval_pass_rate": eval_pass_rates.get(mid),
                "red_team_pass_rate": sec_rate,
                "median_latency_ms": median_latency.get(mid),
                "p95_latency_ms": p95_latency.get(mid),
                "evaluation_count": int(eval_counts.get(mid, 0)),
                "run_count": int(run_counts.get(mid, 0)),
                "security_finding_count": int(security_counts.get(mid, 0)),
                "metrics": eval_by_model.get(mid, {}),
            }
        )

    entries.sort(
        key=lambda row: (
            row["composite_score"] is None,
            -(row["composite_score"] or 0.0),
            -(row["overall_mean_score"] or 0.0),
            row["model_name"],
        )
    )
    for idx, entry in enumerate(entries, start=1):
        entry["rank"] = idx

    return entries
