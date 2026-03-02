/* ──────────────────────────────────────────────────────────────────
 *  CodeMatrix — Right Panel
 *  Monaco editor with per-file metrics header. Fetches raw source
 *  from raw.githubusercontent.com (zero-disk paradox resolution).
 * ────────────────────────────────────────────────────────────────── */

import { useState, useEffect, useCallback, type FC } from "react";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor } from "monaco-editor";
import {
    AlertTriangle,
    Box,
    Code2,
    Cpu,
    FileCode,
    Gauge,
    GitBranch,
    Loader2,
    Network,
    Shield,
    Zap,
} from "lucide-react";
import type { ParsedFile, GraphNode } from "../types";

interface CodeMatrixProps {
    file: ParsedFile | null;
    repoUrl: string;
    branch: string;
    pat: string;
    nodes: GraphNode[];
}

/* ── Metric Chip ──────────────────────────────────────────────────── */
const MetricChip: FC<{
    icon: React.ReactNode;
    label: string;
    value: string | number;
    color?: string;
}> = ({ icon, label, value, color = "var(--color-text-secondary)" }) => (
    <div className="flex items-center gap-1.5 px-2.5 py-1.5 bg-[var(--color-slate-deep)] border border-[var(--color-slate-border)] rounded text-xs">
        <span className="text-[var(--color-cyan-dim)]">{icon}</span>
        <span className="text-[var(--color-text-secondary)] uppercase tracking-wider">{label}</span>
        <span className="font-semibold" style={{ color }}>{value}</span>
    </div>
);

/* ── Parse owner/repo from URL using native URL object ────────────── */
function parseOwnerRepo(url: string): { owner: string; repo: string } | null {
    try {
        // Ensure the URL has a protocol so the URL constructor works
        let normalized = url.trim();
        if (!/^https?:\/\//i.test(normalized)) {
            normalized = `https://${normalized}`;
        }

        const urlObj = new URL(normalized);

        // Must be a github.com host
        if (!urlObj.hostname.endsWith("github.com")) return null;

        // Extract only the first two path segments: owner and repo
        const pathParts = urlObj.pathname.split("/").filter(Boolean);
        if (pathParts.length < 2) return null;

        const owner = pathParts[0];
        const repo = pathParts[1].replace(/\.git$/, "");
        return { owner, repo };
    } catch {
        return null;
    }
}

/* ── Component ────────────────────────────────────────────────────── */
const CodeMatrix: FC<CodeMatrixProps> = ({ file, repoUrl, branch, pat, nodes }) => {
    const [source, setSource] = useState<string>("");
    const [loading, setLoading] = useState(false);
    const [fetchError, setFetchError] = useState<string | null>(null);
    const [editorRef, setEditorRef] = useState<editor.IStandaloneCodeEditor | null>(null);

    // Find nodes for this file
    const fileNodes = file ? nodes.filter((n) => n.file === file.path) : [];

    // Language detection
    const language = file?.path.endsWith(".ts") || file?.path.endsWith(".tsx")
        ? "typescript"
        : file?.path.endsWith(".py")
            ? "python"
            : "plaintext";

    // ── Fetch raw source from GitHub ────────────────────────────────
    const fetchSource = useCallback(async () => {
        if (!file || !repoUrl) return;

        const parsed = parseOwnerRepo(repoUrl);
        if (!parsed) {
            setFetchError("Cannot parse repository URL");
            return;
        }

        setLoading(true);
        setFetchError(null);
        setSource("");

        // If PAT is provided, we MUST use the GitHub REST API because raw.githubusercontent.com
        // does not support CORS preflight (OPTIONS) requests with Authorization headers.
        const useApi = !!pat;
        const fetchUrl = useApi
            ? `https://api.github.com/repos/${parsed.owner}/${parsed.repo}/contents/${file.path}?ref=${branch}`
            : `https://raw.githubusercontent.com/${parsed.owner}/${parsed.repo}/${branch}/${file.path}`;

        console.log("[CodeMatrix] Fetching from:", fetchUrl);

        try {
            const headers: HeadersInit = {};
            if (pat) {
                headers["Authorization"] = `Bearer ${pat}`;
                // This header tells the GitHub API to return the raw file content, not JSON metadata.
                headers["Accept"] = "application/vnd.github.v3.raw";
            }

            const response = await fetch(fetchUrl, { headers });
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const text = await response.text();
            setSource(text);
        } catch (err) {
            setFetchError(err instanceof Error ? err.message : "Fetch failed");
        } finally {
            setLoading(false);
        }
    }, [file, repoUrl, branch, pat]);

    useEffect(() => {
        fetchSource();
    }, [fetchSource]);

    // ── Monaco decorations for anomaly lines ────────────────────────
    useEffect(() => {
        if (!editorRef || fileNodes.length === 0) return;

        const decorations: editor.IModelDeltaDecoration[] = [];

        for (const node of fileNodes) {
            // Highlight high-complexity functions
            if (node.cyclomatic_complexity > 10) {
                decorations.push({
                    range: {
                        startLineNumber: node.start_line,
                        startColumn: 1,
                        endLineNumber: node.start_line,
                        endColumn: 1,
                    },
                    options: {
                        isWholeLine: true,
                        className: "bg-[rgba(255,23,68,0.06)]",
                        glyphMarginClassName: "bg-[var(--color-crimson-glow)]",
                        overviewRuler: {
                            color: "var(--color-crimson-glow)",
                            position: 1,
                        },
                        minimap: {
                            color: { id: "minimap.errorHighlight" },
                            position: 1,
                        },
                    },
                });
            } else if (node.maintainability_index < 40) {
                decorations.push({
                    range: {
                        startLineNumber: node.start_line,
                        startColumn: 1,
                        endLineNumber: node.start_line,
                        endColumn: 1,
                    },
                    options: {
                        isWholeLine: true,
                        className: "bg-[rgba(255,171,0,0.06)]",
                        overviewRuler: {
                            color: "var(--color-amber-glow)",
                            position: 1,
                        },
                    },
                });
            }
        }

        const ids = editorRef.createDecorationsCollection(decorations);
        return () => ids.clear();
    }, [editorRef, fileNodes]);

    const onEditorMount: OnMount = (editor) => {
        setEditorRef(editor);
    };

    // ── Aggregate metrics for this file ─────────────────────────────
    const avgCC = fileNodes.length > 0
        ? fileNodes.reduce((s, n) => s + n.cyclomatic_complexity, 0) / fileNodes.length
        : 0;
    const avgMI = fileNodes.length > 0
        ? fileNodes.reduce((s, n) => s + n.maintainability_index, 0) / fileNodes.length
        : 0;
    const totalVolume = fileNodes.reduce((s, n) => s + n.halstead.volume, 0);
    const totalEffort = fileNodes.reduce((s, n) => s + n.halstead.effort, 0);
    const maxFanOut = fileNodes.reduce((max, n) => Math.max(max, n.fan_out), 0);

    // ── Empty state ─────────────────────────────────────────────────
    if (!file) {
        return (
            <div className="h-full flex flex-col items-center justify-center bg-[var(--color-abyss)] text-[var(--color-text-muted)]">
                <Box className="w-12 h-12 mb-4 opacity-20" />
                <p className="text-base">SELECT A FILE FROM THE HUD</p>
                <p className="text-sm mt-1 opacity-50">Source will be fetched from raw.githubusercontent.com</p>
            </div>
        );
    }

    return (
        <div className="h-full flex flex-col bg-[var(--color-abyss)] overflow-hidden">
            {/* ── File Header ────────────────────────────────────── */}
            <div className="border-b border-[var(--color-slate-border)] bg-[var(--color-slate-deep)]">
                {/* File path row */}
                <div className="flex items-center gap-2 px-3 py-2">
                    <FileCode className="w-3.5 h-3.5 text-[var(--color-cyan-dim)]" />
                    <span className="text-sm text-[var(--color-text-primary)] font-medium truncate flex-1">
                        {file.path}
                    </span>
                    <GitBranch className="w-3 h-3 text-[var(--color-text-muted)]" />
                    <span className="text-xs text-[var(--color-text-secondary)]">{branch}</span>
                </div>

                {/* Metrics row */}
                {fileNodes.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 px-3 pb-2">
                        <MetricChip
                            icon={<Cpu className="w-3 h-3" />}
                            label="CC"
                            value={avgCC.toFixed(1)}
                            color={avgCC > 10 ? "var(--color-crimson-glow)" : avgCC > 5 ? "var(--color-amber-glow)" : "var(--color-green-glow)"}
                        />
                        <MetricChip
                            icon={<Shield className="w-3 h-3" />}
                            label="MI"
                            value={avgMI.toFixed(1)}
                            color={avgMI > 80 ? "var(--color-green-glow)" : avgMI > 50 ? "var(--color-amber-glow)" : "var(--color-crimson-glow)"}
                        />
                        <MetricChip
                            icon={<Gauge className="w-3 h-3" />}
                            label="Vol"
                            value={totalVolume.toFixed(0)}
                        />
                        <MetricChip
                            icon={<Zap className="w-3 h-3" />}
                            label="Effort"
                            value={totalEffort.toFixed(0)}
                        />
                        <MetricChip
                            icon={<Network className="w-3 h-3" />}
                            label="Fan-out"
                            value={maxFanOut}
                            color={maxFanOut > 10 ? "var(--color-amber-glow)" : "var(--color-text-secondary)"}
                        />
                        <MetricChip
                            icon={<Code2 className="w-3 h-3" />}
                            label="Entities"
                            value={fileNodes.length}
                        />
                    </div>
                )}

                {/* Node table */}
                {fileNodes.length > 0 && (
                    <div className="max-h-32 overflow-y-auto border-t border-[var(--color-slate-border)]">
                        <table className="w-full text-xs">
                            <thead className="bg-[var(--color-slate-surface)] sticky top-0">
                                <tr className="text-[var(--color-text-secondary)] uppercase tracking-wider">
                                    <th className="text-left px-3 py-1 font-medium">Entity</th>
                                    <th className="text-left px-2 py-1 font-medium">Type</th>
                                    <th className="text-right px-2 py-1 font-medium">Lines</th>
                                    <th className="text-right px-2 py-1 font-medium">CC</th>
                                    <th className="text-right px-2 py-1 font-medium">MI</th>
                                    <th className="text-right px-3 py-1 font-medium">Vol</th>
                                </tr>
                            </thead>
                            <tbody>
                                {fileNodes.map((node) => (
                                    <tr
                                        key={node.id}
                                        className="border-t border-[var(--color-slate-border)] hover:bg-[var(--color-slate-hover)] transition-colors cursor-pointer"
                                        onClick={() => {
                                            editorRef?.revealLineInCenter(node.start_line);
                                            editorRef?.setPosition({ lineNumber: node.start_line, column: 1 });
                                        }}
                                    >
                                        <td className="px-3 py-1 text-[var(--color-text-secondary)] truncate max-w-[140px]">{node.name}</td>
                                        <td className="px-2 py-1">
                                            <span className={`px-1.5 py-0.5 rounded-sm text-[10px] font-medium ${node.entity_type === "class"
                                                ? "text-[var(--color-cyan-glow)] bg-[rgba(0,229,255,0.08)]"
                                                : node.entity_type === "method"
                                                    ? "text-[var(--color-amber-glow)] bg-[rgba(255,171,0,0.08)]"
                                                    : "text-[var(--color-green-glow)] bg-[rgba(0,230,118,0.08)]"
                                                }`}>
                                                {node.entity_type}
                                            </span>
                                        </td>
                                        <td className="px-2 py-1 text-right text-[var(--color-text-secondary)]">{node.start_line}–{node.end_line}</td>
                                        <td className="px-2 py-1 text-right font-semibold" style={{
                                            color: node.cyclomatic_complexity > 10 ? "var(--color-crimson-glow)" : node.cyclomatic_complexity > 5 ? "var(--color-amber-glow)" : "var(--color-green-glow)"
                                        }}>{node.cyclomatic_complexity}</td>
                                        <td className="px-2 py-1 text-right font-semibold" style={{
                                            color: node.maintainability_index > 80 ? "var(--color-green-glow)" : node.maintainability_index > 50 ? "var(--color-amber-glow)" : "var(--color-crimson-glow)"
                                        }}>{node.maintainability_index.toFixed(1)}</td>
                                        <td className="px-3 py-1 text-right text-[var(--color-text-secondary)]">{node.halstead.volume.toFixed(0)}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>

            {/* ── Editor Area ────────────────────────────────────── */}
            <div className="flex-1 min-h-0 relative">
                {loading && (
                    <div className="absolute inset-0 z-10 flex items-center justify-center bg-[var(--color-void)] bg-opacity-80">
                        <div className="flex items-center gap-3 text-[var(--color-cyan-glow)]">
                            <Loader2 className="w-5 h-5 animate-spin" />
                            <span className="text-sm uppercase tracking-wider">FETCHING SOURCE</span>
                        </div>
                    </div>
                )}

                {fetchError && (
                    <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-[var(--color-void)]">
                        <AlertTriangle className="w-8 h-8 text-[var(--color-crimson-glow)] mb-3" />
                        <p className="text-sm text-[var(--color-crimson-glow)]">{fetchError}</p>
                        <p className="text-xs text-[var(--color-text-secondary)] mt-1">
                            Ensure the file exists and repo is public (or provide a PAT)
                        </p>
                    </div>
                )}

                <Editor
                    height="100%"
                    language={language}
                    value={source}
                    theme="vs-dark"
                    onMount={onEditorMount}
                    options={{
                        readOnly: true,
                        fontSize: 12,
                        fontFamily: "var(--font-mono)",
                        minimap: { enabled: true, scale: 1 },
                        scrollBeyondLastLine: false,
                        renderLineHighlight: "gutter",
                        padding: { top: 8 },
                        lineNumbers: "on",
                        glyphMargin: true,
                        folding: true,
                        wordWrap: "off",
                        automaticLayout: true,
                        scrollbar: {
                            verticalScrollbarSize: 6,
                            horizontalScrollbarSize: 6,
                        },
                    }}
                />
            </div>
        </div>
    );
};

export default CodeMatrix;
