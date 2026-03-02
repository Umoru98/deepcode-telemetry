/* ──────────────────────────────────────────────────────────────────
 *  DeepCode Telemetry — Strict TypeScript Contracts
 *  Maps 1:1 to backend SSE event payloads from emitter.py
 * ────────────────────────────────────────────────────────────────── */

/* ── Halstead Metrics (per-node) ──────────────────────────────────── */
export interface HalsteadMetrics {
    n1: number;
    n2: number;
    N1: number;
    N2: number;
    vocabulary: number;
    length: number;
    volume: number;
    difficulty: number;
    effort: number;
}

/* ── Graph Node ───────────────────────────────────────────────────── */
export interface GraphNode {
    id: string;
    file: string;
    entity_type: "function" | "class" | "method";
    name: string;
    start_line: number;
    end_line: number;
    loc: number;
    fan_in: number;
    fan_out: number;
    cyclomatic_complexity: number;
    halstead: HalsteadMetrics;
    maintainability_index: number;
}

/* ── Graph Edge ───────────────────────────────────────────────────── */
export interface GraphEdge {
    source: string;
    target: string;
    edge_type: "call_relationship" | "import_dependency";
}

/* ── Distribution Metrics ─────────────────────────────────────────── */
export interface DistributionMetrics {
    mean: number;
    variance: number;
    entropy: number;
    outlier_count: number;
}

/* ── Global Metrics ───────────────────────────────────────────────── */
export interface GlobalMetrics {
    health_index: number;
    total_files: number;
    total_nodes: number;
    total_edges: number;
    total_loc: number;
    cycles_detected: number;
    cycles: string[][];
    complexity_distribution: DistributionMetrics;
    effort_distribution: DistributionMetrics;
    function_length_distribution: DistributionMetrics;
}

/* ── Repository Graph Data ────────────────────────────────────────── */
export interface RepositoryGraphData {
    files: string[];
    nodes: GraphNode[];
    edges: GraphEdge[];
    feature_matrix: Record<string, unknown>[];
    global_metrics: GlobalMetrics;
}

/* ──────────────────────────────────────────────────────────────────
 *  SSE Event Discriminated Union
 *
 *  The backend (sse-starlette) emits SSE frames where:
 *    event: <event_type>
 *    data:  <json payload>
 *
 *  fetchEventSource routes named events through onmessage,
 *  with msg.event = the event type and msg.data = the payload JSON.
 *  We parse msg.data and attach the event name as `type`.
 * ────────────────────────────────────────────────────────────────── */

export type TelemetryEvent =
    | { type: "analysis_started"; repo: string; branch: string }
    | { type: "tree_fetched"; file_count: number; rate_limit_remaining: number }
    | { type: "file_streamed"; path: string; size: number }
    | { type: "file_parsed"; path: string; functions: number; classes: number }
    | { type: "feature_extracted"; path: string; nodes_added: number; health_index: number }
    | { type: "anomaly_detected"; anomalies: AnomalyInfo[] }
    | { type: "score_updated"; health_index: number; total_nodes: number }
    | { type: "analysis_complete"; repo: string; branch: string; total_files: number; total_nodes: number; total_edges: number; health_index: number; files_processed: number }
    | { type: "error"; reason: string; detail: string };

export interface AnomalyInfo {
    node: string;
    type: string;
    value: number;
}

/* ── Terminal-style business-logic error reasons (no retry) ──────── */
export const FATAL_ERROR_REASONS = new Set([
    "github_rate_limit_exceeded",
    "repository_too_large",
    "resource_limit_exceeded",
    "too_many_files",
    "memory_limit",
]);

/* ── Parsed File Entry (for HUD file list) ────────────────────────── */
export interface ParsedFile {
    path: string;
    size: number;
    functions: number;
    classes: number;
    nodes_added: number;
    health_index: number;
    anomalies: AnomalyInfo[];
}

/* ── Stream Log Entry ─────────────────────────────────────────────── */
export interface LogEntry {
    id: number;
    timestamp: string;
    level: "info" | "warn" | "error" | "success";
    message: string;
}

/* ── Analysis State ───────────────────────────────────────────────── */
export type AnalysisStatus = "idle" | "streaming" | "complete" | "error";

export interface AnalysisState {
    status: AnalysisStatus;
    repoUrl: string;
    branch: string;
    healthIndex: number;
    totalFiles: number;
    totalNodes: number;
    totalEdges: number;
    totalLoc: number;
    filesProcessed: number;
    parsedFiles: ParsedFile[];
    logs: LogEntry[];
    error: string | null;
    globalMetrics: Partial<GlobalMetrics> | null;
}

export const INITIAL_ANALYSIS_STATE: AnalysisState = {
    status: "idle",
    repoUrl: "",
    branch: "",
    healthIndex: 0,
    totalFiles: 0,
    totalNodes: 0,
    totalEdges: 0,
    totalLoc: 0,
    filesProcessed: 0,
    parsedFiles: [],
    logs: [],
    error: null,
    globalMetrics: null,
};
