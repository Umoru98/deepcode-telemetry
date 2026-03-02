"""
Cyclomatic complexity calculation.

Counts decision points within a function body.
The base complexity is 1 (single path); each decision
adds one additional independent path.
"""

from __future__ import annotations


def compute_cyclomatic(decision_points: int) -> int:
    """Return cyclomatic complexity from the number of decision nodes.

    CC = decision_points + 1  (McCabe's original formula)
    """
    return decision_points + 1
