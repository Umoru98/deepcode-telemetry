"""
Structural distribution metrics for complexity analysis.

Computes variance, Shannon entropy proxy, and Z-score outlier
detection over distributions of function-level metrics.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class DistributionMetrics:
    mean: float
    variance: float
    std_dev: float
    entropy: float
    outlier_indices: list[int]
    outlier_z_threshold: float = 2.0


def compute_distribution(
    values: list[float],
    z_threshold: float = 2.0,
) -> DistributionMetrics:
    """Analyse a distribution of numeric values.

    Args:
        values: list of metric values (e.g. complexity per function)
        z_threshold: Z-score threshold for outlier detection (default 2.0)

    Returns:
        DistributionMetrics with variance, entropy, and outlier indices.
    """
    n = len(values)
    if n == 0:
        return DistributionMetrics(
            mean=0.0, variance=0.0, std_dev=0.0,
            entropy=0.0, outlier_indices=[],
            outlier_z_threshold=z_threshold,
        )

    mean = sum(values) / n
    variance = sum((v - mean) ** 2 for v in values) / n
    std_dev = math.sqrt(variance)

    # Shannon entropy proxy: treat normalised values as a distribution
    total = sum(abs(v) for v in values)
    if total > 0:
        probs = [abs(v) / total for v in values]
        entropy = -sum(p * math.log2(p) for p in probs if p > 0)
    else:
        entropy = 0.0

    # Z-score outlier detection
    outliers: list[int] = []
    if std_dev > 0:
        for i, v in enumerate(values):
            z = abs(v - mean) / std_dev
            if z > z_threshold:
                outliers.append(i)

    return DistributionMetrics(
        mean=round(mean, 4),
        variance=round(variance, 4),
        std_dev=round(std_dev, 4),
        entropy=round(entropy, 4),
        outlier_indices=outliers,
        outlier_z_threshold=z_threshold,
    )
