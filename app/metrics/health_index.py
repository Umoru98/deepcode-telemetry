"""
Architectural Health Index — weighted normalised aggregation (0–100).

Weight breakdown:
    25%  Maintainability Index (average)
    20%  Cyclomatic Distribution Stability (1 - normalised variance)
    20%  Coupling Instability (1 - average instability)
    15%  Halstead Effort Outliers (penalty for high Z-scores)
    20%  Structural Anomalies (function length outlier penalty)

Incrementally updatable via running statistics accumulators.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.metrics.distribution import compute_distribution


@dataclass
class HealthAccumulator:
    """Running-stats accumulator for incremental health index updates."""

    maintainability_scores: list[float] = field(default_factory=list)
    cyclomatic_values: list[float] = field(default_factory=list)
    instability_values: list[float] = field(default_factory=list)
    halstead_efforts: list[float] = field(default_factory=list)
    function_lengths: list[float] = field(default_factory=list)

    def add_node(
        self,
        maintainability: float,
        cyclomatic: float,
        instability: float,
        halstead_effort: float,
        loc: float,
    ) -> None:
        self.maintainability_scores.append(maintainability)
        self.cyclomatic_values.append(cyclomatic)
        self.instability_values.append(instability)
        self.halstead_efforts.append(halstead_effort)
        self.function_lengths.append(loc)

    def compute(self) -> float:
        """Return the Architectural Health Index in [0, 100]."""
        if not self.maintainability_scores:
            return 100.0

        # 1. Maintainability (avg, already 0–100)
        avg_mi = sum(self.maintainability_scores) / len(self.maintainability_scores)
        mi_component = avg_mi  # already 0–100

        # 2. Cyclomatic stability (lower variance → higher score)
        cc_dist = compute_distribution(self.cyclomatic_values)
        # Normalise variance: cap at 100 for scoring purposes
        cc_norm_var = min(cc_dist.variance / 100.0, 1.0)
        cc_component = (1.0 - cc_norm_var) * 100.0

        # 3. Coupling instability (lower avg instability → higher score)
        if self.instability_values:
            avg_instability = sum(self.instability_values) / len(self.instability_values)
        else:
            avg_instability = 0.0
        coupling_component = (1.0 - avg_instability) * 100.0

        # 4. Halstead effort outlier penalty
        effort_dist = compute_distribution(self.halstead_efforts)
        outlier_ratio = (
            len(effort_dist.outlier_indices) / max(len(self.halstead_efforts), 1)
        )
        halstead_component = (1.0 - min(outlier_ratio * 2.0, 1.0)) * 100.0

        # 5. Structural anomaly penalty (function length outliers)
        length_dist = compute_distribution(self.function_lengths)
        length_outlier_ratio = (
            len(length_dist.outlier_indices) / max(len(self.function_lengths), 1)
        )
        structural_component = (1.0 - min(length_outlier_ratio * 2.0, 1.0)) * 100.0

        # Weighted aggregation
        health = (
            0.25 * mi_component
            + 0.20 * cc_component
            + 0.20 * coupling_component
            + 0.15 * halstead_component
            + 0.20 * structural_component
        )

        return round(max(0.0, min(health, 100.0)), 2)
