"""
Coupling metrics: fan-in, fan-out, and instability.

Fan-in  = number of incoming edges (other nodes that call this one)
Fan-out = number of outgoing edges (other nodes this one calls)
Instability I = fan_out / (fan_in + fan_out)   ∈ [0, 1]
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CouplingResult:
    fan_in: int
    fan_out: int
    instability: float


def compute_coupling(fan_in: int, fan_out: int) -> CouplingResult:
    """Compute instability from fan-in and fan-out counts."""
    total = fan_in + fan_out
    if total == 0:
        instability = 0.0
    else:
        instability = round(fan_out / total, 4)
    return CouplingResult(fan_in=fan_in, fan_out=fan_out, instability=instability)
