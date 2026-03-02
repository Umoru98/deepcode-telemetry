"""
Maintainability Index (MI) proxy.

Uses the SEI / Visual Studio variant:
    MI = max(0, (171 - 5.2·ln(V) - 0.23·G - 16.2·ln(LOC)) × 100 / 171)

Where:
    V   = Halstead Volume
    G   = Cyclomatic complexity
    LOC = Lines of code

Normalised to [0, 100].  Higher is better.
"""

from __future__ import annotations

import math


def compute_maintainability_index(
    halstead_volume: float,
    cyclomatic: int,
    loc: int,
) -> float:
    """Return normalised MI score in [0, 100]."""
    if loc <= 0:
        return 100.0

    ln_v = math.log(max(halstead_volume, 1.0))
    ln_loc = math.log(max(loc, 1))

    raw = 171.0 - 5.2 * ln_v - 0.23 * cyclomatic - 16.2 * ln_loc
    normalised = max(0.0, raw * 100.0 / 171.0)
    return round(min(normalised, 100.0), 2)
