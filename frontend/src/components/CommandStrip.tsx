/* ──────────────────────────────────────────────────────────────────
 *  CommandStrip — Top Panel
 *  Repository URL input, optional PAT, and streaming controls.
 * ────────────────────────────────────────────────────────────────── */

import { useState, type FC } from "react";
import {
    Activity,
    AlertTriangle,
    Eye,
    EyeOff,
    GitBranch,
    Lock,
    Radio,
    Terminal,
} from "lucide-react";
import type { AnalysisStatus } from "../types";

interface CommandStripProps {
    status: AnalysisStatus;
    error: string | null;
    onInitiate: (repoUrl: string, pat: string, branch: string) => void;
}

const CommandStrip: FC<CommandStripProps> = ({ status, error, onInitiate }) => {
    const [repoUrl, setRepoUrl] = useState("");
    const [pat, setPat] = useState("");
    const [branch, setBranch] = useState("main");
    const [showPat, setShowPat] = useState(false);

    const isActive = status === "streaming";

    const handleSubmit = () => {
        if (!repoUrl.trim() || isActive) return;
        onInitiate(repoUrl.trim(), pat.trim(), branch.trim() || "main");
    };

    return (
        <header className="flex flex-col gap-2 border-b border-[var(--color-slate-border)] bg-[var(--color-abyss)] px-4 py-3">
            {/* ── Main Control Row ─────────────────────────────────── */}
            <div className="flex flex-wrap items-center gap-3">
                {/* Status Indicator */}
                <div className="flex items-center gap-2 shrink-0">
                    <div
                        className={`w-2.5 h-2.5 rounded-full ${status === "streaming"
                            ? "bg-[var(--color-cyan-glow)] animate-pulse-glow shadow-[0_0_8px_var(--color-cyan-glow)]"
                            : status === "complete"
                                ? "bg-[var(--color-green-glow)] shadow-[0_0_6px_var(--color-green-dim)]"
                                : status === "error"
                                    ? "bg-[var(--color-crimson-glow)] shadow-[0_0_6px_var(--color-crimson-dim)]"
                                    : "bg-[var(--color-text-muted)]"
                            }`}
                    />
                    <span className="text-xs uppercase tracking-[0.15em] text-[var(--color-text-secondary)] font-medium">
                        {status === "streaming" ? "LIVE" : status === "complete" ? "DONE" : status === "error" ? "FAULT" : "STANDBY"}
                    </span>
                </div>

                {/* Separator */}
                <div className="w-px h-5 bg-[var(--color-slate-border)]" />

                {/* Repo URL Input */}
                <div className="relative flex-1 min-w-[200px]">
                    <Terminal className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[var(--color-text-secondary)]" />
                    <input
                        type="text"
                        value={repoUrl}
                        onChange={(e) => setRepoUrl(e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
                        placeholder="github.com/owner/repository"
                        disabled={isActive}
                        className="w-full bg-[var(--color-slate-deep)] border border-[var(--color-slate-border)] rounded px-3 py-2 pl-9 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none focus:border-[var(--color-cyan-dim)] disabled:opacity-40 transition-colors font-[var(--font-mono)]"
                    />
                </div>

                {/* Branch Input */}
                <div className="relative flex-1 min-w-[90px] max-w-[130px]">
                    <GitBranch className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-[var(--color-text-secondary)]" />
                    <input
                        type="text"
                        value={branch}
                        onChange={(e) => setBranch(e.target.value)}
                        placeholder="main"
                        disabled={isActive}
                        className="w-full bg-[var(--color-slate-deep)] border border-[var(--color-slate-border)] rounded px-2 py-2 pl-8 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none focus:border-[var(--color-cyan-dim)] disabled:opacity-40 transition-colors font-[var(--font-mono)]"
                    />
                </div>

                {/* PAT Input */}
                <div className="relative flex-1 min-w-[140px] max-w-[200px]">
                    <Lock className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-[var(--color-text-secondary)]" />
                    <input
                        type={showPat ? "text" : "password"}
                        value={pat}
                        onChange={(e) => setPat(e.target.value)}
                        placeholder="PAT (optional)"
                        disabled={isActive}
                        className="w-full bg-[var(--color-slate-deep)] border border-[var(--color-slate-border)] rounded px-2 py-2 pl-8 pr-8 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none focus:border-[var(--color-cyan-dim)] disabled:opacity-40 transition-colors font-[var(--font-mono)]"
                    />
                    <button
                        type="button"
                        onClick={() => setShowPat(!showPat)}
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] transition-colors"
                    >
                        {showPat ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                    </button>
                </div>

                {/* Initiate Button */}
                <button
                    type="button"
                    onClick={handleSubmit}
                    disabled={isActive || !repoUrl.trim()}
                    className={`shrink-0 flex items-center gap-2 px-5 py-2 rounded text-sm font-semibold uppercase tracking-wider transition-all duration-200 ${isActive || !repoUrl.trim()
                        ? "bg-[var(--color-slate-surface)] text-[var(--color-text-muted)] cursor-not-allowed"
                        : "bg-[var(--color-cyan-glow)] text-black hover:shadow-[0_0_16px_var(--color-cyan-dim)] hover:bg-[#00d4f0] active:scale-[0.98]"
                        }`}
                >
                    {isActive ? (
                        <>
                            <Radio className="w-4 h-4 animate-pulse-glow" />
                            STREAMING
                        </>
                    ) : (
                        <>
                            <Activity className="w-4 h-4" />
                            INITIATE TELEMETRY
                        </>
                    )}
                </button>
            </div>

            {/* ── Error Banner ─────────────────────────────────────── */}
            {error && (
                <div className="flex items-center gap-2 px-3 py-2 bg-[rgba(255,23,68,0.08)] border border-[var(--color-crimson-dim)] rounded text-sm text-[var(--color-crimson-glow)] animate-fade-in">
                    <AlertTriangle className="w-4 h-4 shrink-0" />
                    <span className="truncate">{error}</span>
                </div>
            )}
        </header>
    );
};

export default CommandStrip;
