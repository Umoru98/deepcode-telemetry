"""
Domain schemas for the telemetry engine.
All models are Pydantic v2 — immutable, serialisable, zero-disk.
"""

from __future__ import annotations

import enum
from typing import Any

from pydantic import BaseModel, Field, SecretStr


# ── API Request ──────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    """Inbound request for repository analysis."""
    repo_url: str = Field(..., description="Full GitHub repository URL")
    github_token: SecretStr | None = Field(
        default=None,
        description="Optional personal access token (never logged/persisted)",
    )
    branch: str = Field(default="main", description="Branch to analyse")


# ── Graph Primitives ─────────────────────────────────────────────────

class EntityType(str, enum.Enum):
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"


class EdgeType(str, enum.Enum):
    CALL_RELATIONSHIP = "call_relationship"
    IMPORT_DEPENDENCY = "import_dependency"


class HalsteadMetrics(BaseModel):
    n1: int = 0          # distinct operators
    n2: int = 0          # distinct operands
    N1: int = 0          # total operators
    N2: int = 0          # total operands
    vocabulary: int = 0
    length: int = 0
    volume: float = 0.0
    difficulty: float = 0.0
    effort: float = 0.0


class GraphNode(BaseModel):
    id: str
    file: str
    entity_type: EntityType
    name: str
    start_line: int
    end_line: int
    loc: int = 0
    fan_in: int = 0
    fan_out: int = 0
    cyclomatic_complexity: int = 1
    halstead: HalsteadMetrics = Field(default_factory=HalsteadMetrics)
    maintainability_index: float = 100.0


class GraphEdge(BaseModel):
    source: str
    target: str
    edge_type: EdgeType


class RepositoryGraphData(BaseModel):
    """Serialisable snapshot of the graph IR."""
    files: list[str] = Field(default_factory=list)
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    feature_matrix: list[dict[str, Any]] = Field(default_factory=list)
    global_metrics: dict[str, Any] = Field(default_factory=dict)


# ── Analysis Summary (JSON endpoint) ────────────────────────────────

class AnalysisSummary(BaseModel):
    repo: str
    branch: str
    total_files: int = 0
    total_nodes: int = 0
    total_edges: int = 0
    health_index: float = 0.0
    graph: RepositoryGraphData = Field(default_factory=RepositoryGraphData)
    errors: list[str] = Field(default_factory=list)


# ── SSE Event Types ──────────────────────────────────────────────────

class SSEEventType(str, enum.Enum):
    ANALYSIS_STARTED = "analysis_started"
    TREE_FETCHED = "tree_fetched"
    FILE_STREAMED = "file_streamed"
    FILE_PARSED = "file_parsed"
    FEATURE_EXTRACTED = "feature_extracted"
    ANOMALY_DETECTED = "anomaly_detected"
    SCORE_UPDATED = "score_updated"
    ANALYSIS_COMPLETE = "analysis_complete"
    ERROR = "error"


class SSEEvent(BaseModel):
    type: SSEEventType
    payload: dict[str, Any] = Field(default_factory=dict)
