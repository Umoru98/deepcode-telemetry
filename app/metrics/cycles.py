"""
Directed-graph cycle detection via iterative DFS with 3-colour marking.

WHITE → unvisited
GRAY  → in current DFS path  (back-edge target = cycle)
BLACK → fully explored

Memory-efficient: uses dict-based adjacency + visited sets.
"""

from __future__ import annotations

from typing import Sequence

WHITE, GRAY, BLACK = 0, 1, 2


def detect_cycles(
    nodes: Sequence[str],
    edges: Sequence[tuple[str, str]],
) -> list[list[str]]:
    """Return all simple cycles detected in the directed graph.

    Args:
        nodes: list of node IDs
        edges: list of (source, target) pairs

    Returns:
        List of cycles, each cycle is a list of node IDs forming the loop.
        Limited to first 50 cycles to prevent unbounded output.
    """
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    for src, tgt in edges:
        if src in adj:
            adj[src].append(tgt)

    colour: dict[str, int] = {n: WHITE for n in nodes}
    parent: dict[str, str | None] = {n: None for n in nodes}
    cycles: list[list[str]] = []

    for start in nodes:
        if colour[start] != WHITE:
            continue

        stack: list[tuple[str, int]] = [(start, 0)]
        colour[start] = GRAY

        while stack:
            node, idx = stack[-1]
            neighbours = adj.get(node, [])

            if idx < len(neighbours):
                stack[-1] = (node, idx + 1)
                neighbour = neighbours[idx]

                if colour.get(neighbour) == GRAY:
                    # Back edge → extract cycle
                    cycle = [neighbour]
                    for sn, _ in reversed(stack):
                        if sn == neighbour:
                            break
                        cycle.append(sn)
                    cycle.append(neighbour)
                    cycle.reverse()
                    cycles.append(cycle)

                    if len(cycles) >= 50:
                        return cycles

                elif colour.get(neighbour, WHITE) == WHITE:
                    colour[neighbour] = GRAY
                    parent[neighbour] = node
                    stack.append((neighbour, 0))
            else:
                colour[node] = BLACK
                stack.pop()

    return cycles
