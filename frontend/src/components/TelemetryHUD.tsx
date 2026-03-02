/* ──────────────────────────────────────────────────────────────────
 *  TelemetryHUD — Left Panel
 *  Health gauge, repository stats, parsed file list, live stream log.
 * ────────────────────────────────────────────────────────────────── */

import { useEffect, useRef, type FC } from "react";
import {
    Activity,
    BarChart3,
    Code2,
    FileCode,
    Network,
    Shield,
    Zap,
} from "lucide-react";
import type { AnalysisState, ParsedFile, LogEntry } from "../types";

interface TelemetryHUDProps {
    state: AnalysisState;
    onFileSelect: (file: ParsedFile) => void;
    selectedFile: string | null;
}

/* ── Health Gauge ─────────────────────────────────────────────────── */
const HealthGauge: FC<{ value: number; status: string }> = ({ value, status }) => {
    const circumference = 2 * Math.PI * 52;
    const progress = (value / 100) * circumference;
    const color =
        value > 80
            ? "var(--color-green-glow)"
            : value > 50
                ? "var(--color-amber-glow)"
                : "var(--color-crimson-glow)";

    const glowColor =
        value > 80
            ? "var(--color-green-dim)"
            : value > 50
                ? "var(--color-amber-dim)"
                : "var(--color-crimson-dim)";

    return (
        <div className="flex flex-col items-center gap-2 py-3">
            <svg width="120" height="120" viewBox="0 0 120 120" className="drop-shadow-lg">
                {/* Background ring */}
                <circle
                    cx="60" cy="60" r="52"
                    fill="none"
                    stroke="var(--color-slate-border)"
                    strokeWidth="4"
                />
                {/* Progress ring */}
                <circle
                    cx="60" cy="60" r="52"
                    fill="none"
                    stroke={color}
                    strokeWidth="4"
                    strokeLinecap="round"
                    strokeDasharray={`${progress} ${circumference}`}
                    strokeDashoffset={circumference * 0.25}
                    style={{
                        filter: `drop-shadow(0 0 6px ${glowColor})`,
                        transition: "stroke-dasharray 1s ease-out",
                    }}
                />
                {/* Center text */}
                <text
                    x="60" y="54"
                    textAnchor="middle"
                    fill={color}
                    fontSize="24"
                    fontFamily="var(--font-mono)"
                    fontWeight="700"
                >
                    {value.toFixed(1)}
                </text>
                <text
                    x="60" y="72"
                    textAnchor="middle"
                    fill="var(--color-text-secondary)"
                    fontSize="9"
                    fontFamily="var(--font-mono)"
                    letterSpacing="0.1em"
                >
                    HEALTH INDEX
                </text>
            </svg>
            <div
                className="text-xs uppercase tracking-[0.15em] font-semibold px-2.5 py-1 rounded-sm"
                style={{
                    color,
                    backgroundColor: `color-mix(in srgb, ${color} 10%, transparent)`,
                    border: `1px solid color-mix(in srgb, ${color} 25%, transparent)`,
                }}
            >
                {status === "streaming" ? "COMPUTING" : value > 80 ? "NOMINAL" : value > 50 ? "DEGRADED" : "CRITICAL"}
            </div>
        </div>
    );
};

/* ── Stat Card ────────────────────────────────────────────────────── */
const StatCard: FC<{ icon: React.ReactNode; label: string; value: string | number }> = ({
    icon,
    label,
    value,
}) => (
    <div className="flex items-center gap-2.5 px-3 py-2 bg-[var(--color-slate-deep)] border border-[var(--color-slate-border)] rounded">
        <div className="text-[var(--color-cyan-dim)]">{icon}</div>
        <div className="flex flex-col">
            <span className="text-xs uppercase tracking-wider text-[var(--color-text-secondary)]">{label}</span>
            <span className="text-base font-semibold text-[var(--color-text-primary)]">{value}</span>
        </div>
    </div>
);

/* ── Log Level Colors ─────────────────────────────────────────────── */
const LOG_COLORS: Record<LogEntry["level"], string> = {
    info: "var(--color-text-secondary)",
    warn: "var(--color-amber-glow)",
    error: "var(--color-crimson-glow)",
    success: "var(--color-green-glow)",
};

/* ── Component ────────────────────────────────────────────────────── */
const TelemetryHUD: FC<TelemetryHUDProps> = ({ state, onFileSelect, selectedFile }) => {
    const logEndRef = useRef<HTMLDivElement>(null);

    // Auto-scroll log
    useEffect(() => {
        logEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [state.logs.length]);

    const avgMI =
        state.parsedFiles.length > 0
            ? state.parsedFiles.reduce((sum, f) => sum + f.health_index, 0) / state.parsedFiles.length
            : 0;

    return (
        <div className="flex flex-col h-full overflow-hidden border-r border-[var(--color-slate-border)] bg-[var(--color-abyss)]">
            {/* ── Health Gauge ───────────────────────────────────── */}
            <div className="border-b border-[var(--color-slate-border)] flex items-center justify-center">
                <HealthGauge value={state.healthIndex} status={state.status} />
            </div>

            {/* ── Stats Grid ─────────────────────────────────────── */}
            <div className="grid grid-cols-2 gap-1.5 p-3 border-b border-[var(--color-slate-border)]">
                <StatCard icon={<FileCode className="w-4 h-4" />} label="Files" value={state.totalFiles} />
                <StatCard icon={<Code2 className="w-4 h-4" />} label="LOC" value={state.totalLoc.toLocaleString()} />
                <StatCard icon={<Network className="w-4 h-4" />} label="Nodes" value={state.totalNodes} />
                <StatCard icon={<Shield className="w-4 h-4" />} label="Avg MI" value={avgMI.toFixed(1)} />
            </div>

            {/* ── Parsed Files ───────────────────────────────────── */}
            <div className="flex-1 min-h-0 flex flex-col">
                <div className="flex items-center gap-2 px-3 py-2 border-b border-[var(--color-slate-border)]">
                    <BarChart3 className="w-3.5 h-3.5 text-[var(--color-cyan-dim)]" />
                    <span className="text-xs uppercase tracking-wider text-[var(--color-text-secondary)] font-medium">
                        PARSED FILES ({state.parsedFiles.length})
                    </span>
                </div>
                <div className="flex-1 overflow-y-auto">
                    {state.parsedFiles.map((file) => (
                        <button
                            key={file.path}
                            type="button"
                            onClick={() => onFileSelect(file)}
                            className={`w-full text-left flex items-center gap-2.5 px-3 py-2.5 text-sm border-b border-[var(--color-slate-border)] transition-all duration-150 cursor-pointer group ${selectedFile === file.path
                                ? "bg-[var(--color-slate-surface)] border-l-2 border-l-[var(--color-cyan-glow)]"
                                : "border-l-2 border-l-transparent hover:bg-[var(--color-slate-hover)] hover:border-l-[var(--color-cyan-muted)]"
                                }`}
                        >
                            <FileCode className="w-4 h-4 text-[var(--color-text-secondary)] shrink-0 group-hover:text-[var(--color-cyan-dim)] transition-colors" />
                            <span className="flex-1 truncate text-[var(--color-text-secondary)] group-hover:text-[var(--color-text-primary)] transition-colors">{file.path}</span>
                            <span
                                className="text-xs font-bold shrink-0 tabular-nums"
                                style={{
                                    color:
                                        file.health_index > 80
                                            ? "var(--color-green-glow)"
                                            : file.health_index > 50
                                                ? "var(--color-amber-glow)"
                                                : "var(--color-crimson-glow)",
                                }}
                            >
                                {file.health_index.toFixed(0)}
                            </span>
                        </button>
                    ))}
                </div>
            </div>

            {/* ── Live Stream Log ────────────────────────────────── */}
            <div className="h-48 shrink-0 flex flex-col border-t border-[var(--color-slate-border)]">
                <div className="flex items-center gap-2 px-3 py-1.5 border-b border-[var(--color-slate-border)] bg-[var(--color-slate-deep)]">
                    <Zap className="w-3.5 h-3.5 text-[var(--color-cyan-dim)]" />
                    <span className="text-xs uppercase tracking-wider text-[var(--color-text-secondary)] font-medium">
                        STREAM LOG
                    </span>
                    {state.status === "streaming" && (
                        <Activity className="w-3.5 h-3.5 text-[var(--color-cyan-glow)] animate-pulse-glow ml-auto" />
                    )}
                </div>
                <div className="flex-1 overflow-y-auto px-3 py-1 bg-[var(--color-void)]">
                    {state.logs.map((log) => (
                        <div
                            key={log.id}
                            className="flex gap-2 py-0.5 text-xs leading-relaxed animate-fade-in"
                        >
                            <span className="text-[var(--color-text-secondary)] shrink-0 select-none">
                                {log.timestamp}
                            </span>
                            <span style={{ color: LOG_COLORS[log.level] }}>{log.message}</span>
                        </div>
                    ))}
                    <div ref={logEndRef} />
                </div>
            </div>
        </div>
    );
};

export default TelemetryHUD;
