"""
Repository Graph — the Feature Engineering core.

Maintains an in-memory directed graph of code entities (functions,
classes, methods) and their relationships (calls, imports).  Computes
per-node metrics incrementally and caps growth for memory safety.
"""

from __future__ import annotations

import logging
from typing import Any

from app.config import settings
from app.metrics.coupling import compute_coupling
from app.metrics.cyclomatic import compute_cyclomatic
from app.metrics.cycles import detect_cycles
from app.metrics.distribution import compute_distribution
from app.metrics.halstead import compute_halstead
from app.metrics.health_index import HealthAccumulator
from app.metrics.maintainability import compute_maintainability_index
from app.models.schemas import (
    EdgeType,
    EntityType,
    GraphEdge,
    GraphNode,
    HalsteadMetrics,
    RepositoryGraphData,
)
from app.parsing.models import FunctionInfo, ParseResult

logger = logging.getLogger(__name__)


class RepositoryGraph:
    """Memory-bounded graph IR for feature engineering."""

    def __init__(self) -> None:
        self.files: list[str] = []
        self._nodes: dict[str, GraphNode] = {}
        self._edges: list[GraphEdge] = []
        self._call_targets: dict[str, set[str]] = {}   # node_id → set of callee names
        self._health = HealthAccumulator()
        self._total_loc: int = 0

    # ── Ingestion ────────────────────────────────────────────────────

    def add_file(self, file_path: str, result: ParseResult) -> list[dict[str, Any]]:
        """Ingest a parsed file — creates nodes, computes metrics.

        Returns list of per-node anomaly dicts (empty if none).
        Raises MemoryError if node/LOC cap would be exceeded.
        """
        self.files.append(file_path)
        self._total_loc += result.total_lines
        anomalies: list[dict[str, Any]] = []

        if self._total_loc > settings.max_total_loc:
            raise MemoryError(
                f"Total LOC cap exceeded: {self._total_loc} > {settings.max_total_loc}"
            )

        for fn in result.functions:
            if len(self._nodes) >= settings.max_graph_nodes:
                raise MemoryError(
                    f"Graph node cap exceeded: {len(self._nodes)} >= {settings.max_graph_nodes}"
                )

            node = self._create_function_node(file_path, fn)
            self._nodes[node.id] = node
            self._call_targets[node.id] = set(fn.calls)

            # Feed health accumulator
            self._health.add_node(
                maintainability=node.maintainability_index,
                cyclomatic=float(node.cyclomatic_complexity),
                instability=0.0,  # updated after coupling pass
                halstead_effort=node.halstead.effort,
                loc=float(node.loc),
            )

            # Simple anomaly flag: MI < 20 or CC > 20
            if node.maintainability_index < 20.0:
                anomalies.append({
                    "node": node.id,
                    "type": "low_maintainability",
                    "value": node.maintainability_index,
                })
            if node.cyclomatic_complexity > 20:
                anomalies.append({
                    "node": node.id,
                    "type": "high_cyclomatic_complexity",
                    "value": node.cyclomatic_complexity,
                })

        # Create import edges
        for imp in result.imports:
            edge = GraphEdge(
                source=file_path,
                target=imp.module,
                edge_type=EdgeType.IMPORT_DEPENDENCY,
            )
            self._edges.append(edge)

        return anomalies

    def _create_function_node(
        self, file_path: str, fn: FunctionInfo
    ) -> GraphNode:
        """Build a GraphNode from a FunctionInfo, computing all metrics."""
        prefix = f"{fn.parent_class}." if fn.parent_class else ""
        node_id = f"{file_path}::{prefix}{fn.name}"

        halstead = compute_halstead(fn.operators, fn.operands)
        cc = compute_cyclomatic(fn.decision_points)
        mi = compute_maintainability_index(halstead.volume, cc, fn.loc)

        entity = EntityType.METHOD if fn.is_method else EntityType.FUNCTION

        return GraphNode(
            id=node_id,
            file=file_path,
            entity_type=entity,
            name=fn.name,
            start_line=fn.start_line,
            end_line=fn.end_line,
            loc=fn.loc,
            cyclomatic_complexity=cc,
            halstead=HalsteadMetrics(
                n1=halstead.n1, n2=halstead.n2,
                N1=halstead.N1, N2=halstead.N2,
                vocabulary=halstead.vocabulary,
                length=halstead.length,
                volume=halstead.volume,
                difficulty=halstead.difficulty,
                effort=halstead.effort,
            ),
            maintainability_index=mi,
        )

    # ── Post-ingestion passes ────────────────────────────────────────

    def resolve_edges(self) -> None:
        """Resolve call-expression names to actual node IDs and create call edges."""
        name_to_ids: dict[str, list[str]] = {}
        for nid, node in self._nodes.items():
            name_to_ids.setdefault(node.name, []).append(nid)

        for caller_id, callees in self._call_targets.items():
            for callee_name in callees:
                targets = name_to_ids.get(callee_name, [])
                for target_id in targets:
                    if target_id != caller_id:
                        self._edges.append(
                            GraphEdge(
                                source=caller_id,
                                target=target_id,
                                edge_type=EdgeType.CALL_RELATIONSHIP,
                            )
                        )

    def compute_coupling(self) -> None:
        """Calculate fan-in/fan-out per node from resolved edges."""
        fan_in: dict[str, int] = {nid: 0 for nid in self._nodes}
        fan_out: dict[str, int] = {nid: 0 for nid in self._nodes}

        for edge in self._edges:
            if edge.edge_type == EdgeType.CALL_RELATIONSHIP:
                if edge.source in fan_out:
                    fan_out[edge.source] += 1
                if edge.target in fan_in:
                    fan_in[edge.target] += 1

        for nid, node in self._nodes.items():
            c = compute_coupling(fan_in.get(nid, 0), fan_out.get(nid, 0))
            node.fan_in = c.fan_in
            node.fan_out = c.fan_out

    def detect_cycles(self) -> list[list[str]]:
        """Run cycle detection on import dependency edges."""
        import_edges = [
            (e.source, e.target)
            for e in self._edges
            if e.edge_type == EdgeType.IMPORT_DEPENDENCY
        ]
        all_nodes = list({e[0] for e in import_edges} | {e[1] for e in import_edges})
        if not all_nodes:
            return []
        return detect_cycles(all_nodes, import_edges)

    def compute_health_index(self) -> float:
        """Return the current Architectural Health Index (0–100)."""
        return self._health.compute()

    # ── Serialisation ────────────────────────────────────────────────

    def build_feature_matrix(self) -> list[dict[str, Any]]:
        """Produce a flat feature matrix for ML downstream."""
        matrix: list[dict[str, Any]] = []
        for node in self._nodes.values():
            matrix.append({
                "id": node.id,
                "file": node.file,
                "entity_type": node.entity_type.value,
                "name": node.name,
                "loc": node.loc,
                "cyclomatic_complexity": node.cyclomatic_complexity,
                "halstead_volume": node.halstead.volume,
                "halstead_difficulty": node.halstead.difficulty,
                "halstead_effort": node.halstead.effort,
                "maintainability_index": node.maintainability_index,
                "fan_in": node.fan_in,
                "fan_out": node.fan_out,
            })
        return matrix

    def to_data(self) -> RepositoryGraphData:
        """Serialise the full graph to a Pydantic model."""
        cycles = self.detect_cycles()

        cc_values = [float(n.cyclomatic_complexity) for n in self._nodes.values()]
        effort_values = [n.halstead.effort for n in self._nodes.values()]
        length_values = [float(n.loc) for n in self._nodes.values()]

        cc_dist = compute_distribution(cc_values)
        effort_dist = compute_distribution(effort_values)
        length_dist = compute_distribution(length_values)

        return RepositoryGraphData(
            files=list(self.files),
            nodes=list(self._nodes.values()),
            edges=list(self._edges),
            feature_matrix=self.build_feature_matrix(),
            global_metrics={
                "health_index": self.compute_health_index(),
                "total_files": len(self.files),
                "total_nodes": len(self._nodes),
                "total_edges": len(self._edges),
                "total_loc": self._total_loc,
                "cycles_detected": len(cycles),
                "cycles": cycles[:10],  # Limit output
                "complexity_distribution": {
                    "mean": cc_dist.mean,
                    "variance": cc_dist.variance,
                    "entropy": cc_dist.entropy,
                    "outlier_count": len(cc_dist.outlier_indices),
                },
                "effort_distribution": {
                    "mean": effort_dist.mean,
                    "variance": effort_dist.variance,
                    "entropy": effort_dist.entropy,
                    "outlier_count": len(effort_dist.outlier_indices),
                },
                "function_length_distribution": {
                    "mean": length_dist.mean,
                    "variance": length_dist.variance,
                    "entropy": length_dist.entropy,
                    "outlier_count": len(length_dist.outlier_indices),
                },
            },
        )
