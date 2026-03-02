/* ──────────────────────────────────────────────────────────────────
 * App.tsx — DeepCode Intelligence Dashboard
 *
 * Single-page application with CSS Grid layout.
 * Full SSE integration via @microsoft/fetch-event-source (POST).
 * Strict JSON parsing — never accesses msg.type directly.
 * ────────────────────────────────────────────────────────────────── */

import { useState, useCallback, useRef } from "react";
import { fetchEventSource } from "@microsoft/fetch-event-source";
import CommandStrip from "./components/CommandStrip";
import TelemetryHUD from "./components/TelemetryHUD";
import CodeMatrix from "./components/CodeMatrix";
import type {
  AnalysisState,
  TelemetryEvent,
  ParsedFile,
  LogEntry,
  GraphNode,
} from "./types";
import { INITIAL_ANALYSIS_STATE, FATAL_ERROR_REASONS } from "./types";

/* ── Constants ────────────────────────────────────────────────────── */
// Dynamically route traffic to Render in production, or localhost in dev.
const BASE_API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const STREAM_URL = `${BASE_API_URL}/analyze`;
const JSON_URL = `${BASE_API_URL}/analyze-json`;

/* ── Log helper ───────────────────────────────────────────────────── */
let logIdCounter = 0;
function createLog(level: LogEntry["level"], message: string): LogEntry {
  return {
    id: ++logIdCounter,
    timestamp: new Date().toLocaleTimeString("en-GB", {
      hour12: false,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    }),
    level,
    message,
  };
}

/* ── App ──────────────────────────────────────────────────────────── */
export default function App() {
  const [state, setState] = useState<AnalysisState>(INITIAL_ANALYSIS_STATE);
  const [selectedFile, setSelectedFile] = useState<ParsedFile | null>(null);
  const [graphNodes, setGraphNodes] = useState<GraphNode[]>([]);
  const [activePat, setActivePat] = useState("");
  const [activeBranch, setActiveBranch] = useState("main");
  const [activeRepoUrl, setActiveRepoUrl] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  /* ── Append log ─────────────────────────────────────────────────── */
  const appendLog = useCallback((level: LogEntry["level"], message: string) => {
    setState((prev) => ({
      ...prev,
      logs: [...prev.logs.slice(-500), createLog(level, message)],
    }));
  }, []);

  /* ── Process a single TelemetryEvent ────────────────────────────── */
  const processEvent = useCallback(
    (event: TelemetryEvent) => {
      switch (event.type) {
        case "analysis_started":
          appendLog("info", `[SYS] Analysis started: ${event.repo} @ ${event.branch}`);
          setState((prev) => ({
            ...prev,
            repoUrl: event.repo,
            branch: event.branch,
          }));
          break;

        case "tree_fetched":
          appendLog("info", `[GIT] Tree fetched — ${event.file_count} files | Rate: ${event.rate_limit_remaining} remaining`);
          setState((prev) => ({
            ...prev,
            totalFiles: event.file_count,
          }));
          break;

        case "file_streamed":
          appendLog("info", `[IO]  Streamed ${event.path} (${(event.size / 1024).toFixed(1)} KB)`);
          break;

        case "file_parsed":
          appendLog("info", `[AST] Parsed ${event.path} | fn:${event.functions} cls:${event.classes}`);
          setState((prev) => {
            const existing = prev.parsedFiles.find((f) => f.path === event.path);
            if (existing) {
              return {
                ...prev,
                parsedFiles: prev.parsedFiles.map((f) =>
                  f.path === event.path
                    ? { ...f, functions: event.functions, classes: event.classes }
                    : f
                ),
              };
            }
            return {
              ...prev,
              parsedFiles: [
                ...prev.parsedFiles,
                {
                  path: event.path,
                  size: 0,
                  functions: event.functions,
                  classes: event.classes,
                  nodes_added: 0,
                  health_index: 0,
                  anomalies: [],
                },
              ],
            };
          });
          break;

        case "feature_extracted":
          appendLog(
            "success",
            `[FE]  Extracted ${event.path} | +${event.nodes_added} nodes | HI: ${event.health_index.toFixed(1)}`
          );
          setState((prev) => ({
            ...prev,
            parsedFiles: prev.parsedFiles.map((f) =>
              f.path === event.path
                ? { ...f, nodes_added: event.nodes_added, health_index: event.health_index }
                : f
            ),
          }));
          break;

        case "anomaly_detected":
          for (const anomaly of event.anomalies) {
            appendLog("warn", `[!!]  Anomaly: ${anomaly.node} — ${anomaly.type} (${anomaly.value})`);
          }
          setState((prev) => {
            const updated = { ...prev };
            for (const anomaly of event.anomalies) {
              const nodeFile = anomaly.node.split("::")[0];
              updated.parsedFiles = updated.parsedFiles.map((f) =>
                f.path === nodeFile
                  ? { ...f, anomalies: [...f.anomalies, anomaly] }
                  : f
              );
            }
            return updated;
          });
          break;

        case "score_updated":
          setState((prev) => ({
            ...prev,
            healthIndex: event.health_index,
            totalNodes: event.total_nodes,
          }));
          break;

        case "analysis_complete":
          appendLog("success", `[OK]  Analysis complete — HI: ${event.health_index.toFixed(1)} | ${event.total_nodes} nodes | ${event.total_edges} edges`);
          setState((prev) => ({
            ...prev,
            status: "complete",
            healthIndex: event.health_index,
            totalNodes: event.total_nodes,
            totalEdges: event.total_edges,
            filesProcessed: event.files_processed,
          }));
          break;

        case "error": {
          const isFatal = FATAL_ERROR_REASONS.has(event.reason);
          appendLog("error", `[ERR] ${event.reason}: ${event.detail}`);
          if (isFatal) {
            setState((prev) => ({
              ...prev,
              status: "error",
              error: `${event.reason}: ${event.detail}`,
            }));
            // Abort the stream — no retry for business-logic errors
            abortRef.current?.abort();
          }
          break;
        }
      }
    },
    [appendLog]
  );

  /* ── Fetch the final graph (JSON endpoint) after complete ──────── */
  const fetchGraphNodes = useCallback(
    async (repoUrl: string, pat: string, branch: string) => {
      try {
        const headers: Record<string, string> = { "Content-Type": "application/json" };
        const body: Record<string, string> = { repo_url: repoUrl, branch };
        if (pat) {
          body.github_token = pat;
        }
        const res = await fetch(JSON_URL, {
          method: "POST",
          headers,
          body: JSON.stringify(body),
        });
        if (res.ok) {
          const data = await res.json();
          const nodes: GraphNode[] = data?.graph?.nodes ?? [];
          setGraphNodes(nodes);
          // Update LOC from global metrics
          const totalLoc = data?.graph?.global_metrics?.total_loc ?? 0;
          setState((prev) => ({
            ...prev,
            totalLoc,
            globalMetrics: data?.graph?.global_metrics ?? null,
          }));
        }
      } catch {
        appendLog("warn", "[SYS] Could not fetch full graph data");
      }
    },
    [appendLog]
  );

  /* ── Initiate Telemetry (SSE via POST) ──────────────────────────── */
  const handleInitiate = useCallback(
    (repoUrl: string, pat: string, branch: string) => {
      // Reset state
      setState({
        ...INITIAL_ANALYSIS_STATE,
        status: "streaming",
        logs: [createLog("info", `[SYS] Initiating telemetry stream...`)],
      });
      setSelectedFile(null);
      setGraphNodes([]);
      setActivePat(pat);
      setActiveBranch(branch);
      setActiveRepoUrl(repoUrl);
      logIdCounter = 1;

      const ctrl = new AbortController();
      abortRef.current = ctrl;

      const body: Record<string, string> = { repo_url: repoUrl, branch };
      if (pat) {
        body.github_token = pat;
      }

      fetchEventSource(STREAM_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: ctrl.signal,
        openWhenHidden: true,

        onopen: async (response) => {
          if (response.ok) {
            appendLog("info", "[SYS] SSE connection established");
          } else {
            appendLog("error", `[SYS] Connection failed: HTTP ${response.status}`);
            setState((prev) => ({
              ...prev,
              status: "error",
              error: `Connection failed: HTTP ${response.status}`,
            }));
            throw new Error(`HTTP ${response.status}`);
          }
        },

        onmessage: (msg) => {
          if (!msg.data) return;
          try {
            const payload = JSON.parse(msg.data);
            // Attach the SSE event name as the `type` field
            const event: TelemetryEvent = {
              ...payload,
              type: msg.event || payload.type,
            };
            processEvent(event);
          } catch (err) {
            appendLog("warn", `[SYS] Unparseable SSE data: ${msg.data.slice(0, 80)}`);
          }
        },

        onerror: (err) => {
          // Only set error state if we haven't already completed
          setState((prev) => {
            if (prev.status === "complete" || prev.status === "error") return prev;
            return {
              ...prev,
              status: "error",
              error: err instanceof Error ? err.message : "Stream connection lost",
            };
          });
          appendLog("error", `[SYS] Stream error: ${err instanceof Error ? err.message : "unknown"}`);
          // Do NOT retry — throw to terminate the connection
          throw err;
        },

        onclose: () => {
          appendLog("info", "[SYS] SSE stream closed");
          setState((prev) => {
            if (prev.status === "streaming") {
              // Stream closed normally — fetch full graph data
              fetchGraphNodes(repoUrl, pat, branch);
              return { ...prev, status: "complete" };
            }
            return prev;
          });
        },
      });
    },
    [appendLog, processEvent, fetchGraphNodes]
  );

  /* ── File selection handler ─────────────────────────────────────── */
  const handleFileSelect = useCallback((file: ParsedFile) => {
    setSelectedFile(file);
  }, []);

  /* ── Render ─────────────────────────────────────────────────────── */
  return (
    <div className="h-full w-full flex flex-col bg-[var(--color-void)]">
      {/* Command Strip */}
      <CommandStrip
        status={state.status}
        error={state.error}
        onInitiate={handleInitiate}
      />

      {/* Main Grid: HUD (left) + Code Matrix (right) */}
      <div className="flex-1 min-h-0 grid grid-cols-[340px_1fr]">
        <TelemetryHUD
          state={state}
          onFileSelect={handleFileSelect}
          selectedFile={selectedFile?.path ?? null}
        />
        <CodeMatrix
          file={selectedFile}
          repoUrl={activeRepoUrl}
          branch={activeBranch}
          pat={activePat}
          nodes={graphNodes}
        />
      </div>
    </div>
  );
}