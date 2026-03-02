"""
Halstead complexity measures — pure-function implementation.

Given lists of operators and operands extracted from a function body,
computes all classic Halstead metrics deterministically.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class HalsteadResult:
    n1: int  # distinct operators
    n2: int  # distinct operands
    N1: int  # total operators
    N2: int  # total operands
    vocabulary: int
    length: int
    volume: float
    difficulty: float
    effort: float


def compute_halstead(operators: list[str], operands: list[str]) -> HalsteadResult:
    """Compute Halstead metrics from raw operator/operand lists.

    All formulas follow the original 1977 Halstead definitions.
    Returns zeroed result for degenerate inputs (avoids division by zero).
    """
    n1 = len(set(operators))     # distinct operators
    n2 = len(set(operands))      # distinct operands
    N1 = len(operators)          # total operators
    N2 = len(operands)           # total operands

    vocabulary = n1 + n2
    length = N1 + N2

    if vocabulary == 0:
        return HalsteadResult(
            n1=n1, n2=n2, N1=N1, N2=N2,
            vocabulary=0, length=length,
            volume=0.0, difficulty=0.0, effort=0.0,
        )

    volume = length * math.log2(vocabulary) if vocabulary > 0 else 0.0

    if n2 == 0:
        difficulty = 0.0
    else:
        difficulty = (n1 / 2.0) * (N2 / n2)

    effort = difficulty * volume

    return HalsteadResult(
        n1=n1, n2=n2, N1=N1, N2=N2,
        vocabulary=vocabulary, length=length,
        volume=round(volume, 4),
        difficulty=round(difficulty, 4),
        effort=round(effort, 4),
    )
