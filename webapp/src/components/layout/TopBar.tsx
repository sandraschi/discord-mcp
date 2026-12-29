import { Activity, Cpu, Palette, Search, Server } from "lucide-react";
import type { Health } from "@/lib/api";
import { THEMES, type ThemeId } from "@/lib/theme";

type Props = {
  title: string;
  subtitle?: string;
  health: Health | null;
  theme: ThemeId;
  onCycleTheme: () => void;
  onOpenPalette: () => void;
};

export default function TopBar({
  title,
  subtitle,
  health,
  theme,
  onCycleTheme,
  onOpenPalette,
}: Props) {
  const tokenOk = health?.token_set === true;
  const samplingOk = health?.sampling?.server_side_llm_ready === true;
  const themeLabel = THEMES.find((t) => t.id === theme)?.label ?? "Obsidian";

  return (
    <header className="shrink-0 z-30 flex flex-col gap-3 pb-6 border-b border-white/[0.06]">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            {title}
          </h1>
          {subtitle ? (
            <p className="text-sm text-slate-400 mt-1 max-w-2xl">{subtitle}</p>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onOpenPalette}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border border-white/10 bg-white/5 text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
            title="Open Command Palette (Ctrl+K)"
          >
            <Search className="w-3.5 h-3.5 text-indigo-400" />
            <span>Search</span>
            <kbd className="text-[10px] px-1.5 py-0.5 rounded bg-black/40 text-slate-400 border border-white/10">
              Ctrl+K
            </kbd>
          </button>
          <button
            type="button"
            onClick={onCycleTheme}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border border-white/10 bg-white/5 text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
            title={`Switch skin (current: ${themeLabel})`}
            aria-label="Cycle cockpit theme"
          >
            <Palette className="w-3.5 h-3.5 text-pink-400" />
            <span>{themeLabel}</span>
          </button>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium border ${
              health
                ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                : "bg-amber-500/10 text-amber-400 border-amber-500/20"
            }`}
          >
            <Activity className="w-3.5 h-3.5" />
            {health ? "Backend online" : "Backend offline"}
          </span>
          {health && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium border ${
                tokenOk
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  : "bg-amber-500/10 text-amber-400 border-amber-500/20"
              }`}
            >
              <Server className="w-3.5 h-3.5" />
              Bot token {tokenOk ? "set" : "missing"}
            </span>
          )}
          {health && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium border ${
                samplingOk
                  ? "bg-indigo-500/10 text-indigo-300 border-indigo-500/20"
                  : "bg-slate-500/10 text-slate-400 border-white/10"
              }`}
              title="Server-side LLM for sampling (Ollama / OpenAI-compatible)"
            >
              <Cpu className="w-3.5 h-3.5" />
              LLM {samplingOk ? "configured" : "not configured"}
            </span>
          )}
        </div>
      </div>
    </header>
  );
}
