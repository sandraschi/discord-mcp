import { AlertCircle, RefreshCw } from "lucide-react";
import type React from "react";
import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { API_BASE, api, type Health } from "@/lib/api";
import {
  applyTheme,
  getStoredTheme,
  nextTheme,
  type ThemeId,
} from "@/lib/theme";
import { useServerStore } from "@/store/serverStore";
import CommandPalette from "./CommandPalette";
import LoggerPanel, { type LogEntry } from "./LoggerPanel";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";

const PAGE_COPY: Record<string, { title: string; subtitle?: string }> = {
  "/dashboard": {
    title: "Dashboard",
    subtitle: "Health, sampling, and quick links.",
  },
  "/chat": {
    title: "Agentic Chat",
    subtitle: "Describe a Discord task and the agent will help.",
  },
  "/guilds": { title: "Servers", subtitle: "Servers the bot can access." },
  "/channels": {
    title: "Channels",
    subtitle: "Channels in the selected server.",
  },
  "/invites": { title: "Invites", subtitle: "Server invite codes and URLs." },
  "/members": {
    title: "Members",
    subtitle: "Requires the GUILD_MEMBERS intent.",
  },
  "/messages": { title: "Messages", subtitle: "Recent messages in a channel." },
  "/send": {
    title: "Send message",
    subtitle: "Rate-limited outbound messages.",
  },
  "/favorites": { title: "Favorites", subtitle: "Saved servers and channels." },
  "/trawl": { title: "Trawl", subtitle: "Scan patterns across channels." },
  "/rag": { title: "RAG", subtitle: "LanceDB ingest and semantic search." },
  "/devcraft": {
    title: "DevCraft & Fleet",
    subtitle:
      "Morning digest, repo-channel routing, notify bus, approvals, and Memops distiller.",
  },
  "/bridge": {
    title: "Slack Bridge",
    subtitle: "Forward Discord channels to Slack webhooks.",
  },
  "/rules": {
    title: "Rules Engine",
    subtitle: "Automated inbound message rules.",
  },
  "/comms": {
    title: "Comms Watcher",
    subtitle: "Gateway and poll inbound message stream.",
  },
  "/recents": {
    title: "Recents",
    subtitle: "Latest messages across active channels.",
  },
  "/tree": {
    title: "Server Tree",
    subtitle: "Collapsible category, channel, and thread hierarchy.",
  },
  "/stats": {
    title: "Statistics",
    subtitle: "Persisted SQLite telemetry and server presence.",
  },
  "/tools": { title: "Tools", subtitle: "MCP tool surface (stdio + HTTP)." },
  "/skills": { title: "Skills", subtitle: "Bundled SKILL.md resources." },
  "/apps": { title: "Apps", subtitle: "Fleet and related services." },
  "/settings": {
    title: "Settings",
    subtitle: "LLM providers, sampling, and environment.",
  },
  "/help": { title: "Help", subtitle: "Setup and operations." },
  "/scheduled": { title: "Scheduled", subtitle: "Messages to send later." },
  "/embed-builder": {
    title: "Embed Builder",
    subtitle: "Compose and send rich messages.",
  },
  "/roles": { title: "Roles", subtitle: "Roles in the selected server." },
  "/bans": {
    title: "Bans",
    subtitle: "Banned members of the selected server.",
  },
  "/webhooks": { title: "Webhooks", subtitle: "Webhooks per channel." },
  "/audit-log": {
    title: "Audit Log",
    subtitle: "Recent moderation and admin actions.",
  },
  "/bots": {
    title: "Bots",
    subtitle: "How Discord bots work and how to register one.",
  },
  "/logs": { title: "Logs", subtitle: "Backend activity log." },
};

function ts() {
  return new Date().toISOString().split("T")[1].slice(0, 12);
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [theme, setTheme] = useState<ThemeId>(() => getStoredTheme());
  const location = useLocation();

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  const cycleTheme = useCallback(() => {
    setTheme((prev) => nextTheme(prev));
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);
  const copy = PAGE_COPY[location.pathname] ?? {
    title: "Discord MCP",
    subtitle: "Fleet dashboard",
  };
  const [health, setHealth] = useState<Health | null>(null);
  // False until the backend first answers. The installed app opens before it is up.
  const [connected, setConnected] = useState(false);
  const [slowStart, setSlowStart] = useState(false);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  // Global server-list status: every page inherits this banner, so a dead
  // backend or bad token is never a silent blank page.
  const guilds = useServerStore((s) => s.guilds);
  const guildsLoading = useServerStore((s) => s.loading);
  const guildsError = useServerStore((s) => s.error);
  const loadGuilds = useServerStore((s) => s.loadGuilds);
  const tokenMissing = guildsError?.includes("token not set") ?? false;

  useEffect(() => {
    if (connected && guilds.length === 0) loadGuilds();
  }, [connected, guilds.length, loadGuilds]);

  useEffect(() => {
    let cancelled = false;
    let first = true;
    let timer: number | undefined;
    const slow = window.setTimeout(() => setSlowStart(true), 90000);
    const poll = async () => {
      try {
        const h = await api.getHealth();
        if (!cancelled) {
          setHealth(h);
          if (first) {
            first = false;
            setConnected(true);
            setLogs((prev) => [
              ...prev.slice(-200),
              {
                t: ts(),
                level: "INFO",
                message: `connected token_set=${h.token_set}`,
              },
            ]);
          }
        }
      } catch (e) {
        // Before the first answer this is startup, not an error.
        if (!cancelled && !first) {
          setHealth(null);
          const msg = e instanceof Error ? e.message : "health fetch failed";
          setLogs((prev) => [
            ...prev.slice(-200),
            { t: ts(), level: "ERROR", message: msg },
          ]);
        }
      }
    };
    const loop = async () => {
      await poll();
      if (!cancelled) timer = window.setTimeout(loop, first ? 1500 : 15000);
    };
    loop();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      window.clearTimeout(slow);
    };
  }, []);

  return (
    <div
      className="flex w-screen h-screen text-slate-200 overflow-hidden font-sans"
      style={{ backgroundColor: "var(--bg-canvas)" }}
    >
      <Sidebar
        isCollapsed={isCollapsed}
        onToggle={() => setIsCollapsed(!isCollapsed)}
      />
      <main
        className="flex-1 flex flex-col overflow-hidden relative min-w-0"
        style={{ backgroundColor: "var(--bg-canvas)" }}
      >
        <div
          className="absolute top-0 right-0 w-[520px] h-[520px] blur-[140px] rounded-full -translate-y-1/2 translate-x-1/3 pointer-events-none"
          style={{ backgroundColor: "var(--accent-glow-1)" }}
        />
        <div
          className="absolute bottom-0 left-0 w-[400px] h-[400px] blur-[100px] rounded-full translate-y-1/3 -translate-x-1/4 pointer-events-none"
          style={{ backgroundColor: "var(--accent-glow-2)" }}
        />
        {/* key: every page opens at the top, not at the last scroll position */}
        <div
          key={location.pathname}
          className="flex-1 overflow-y-auto relative z-10 pb-36 w-full"
        >
          <div className="max-w-7xl mx-auto w-full px-6 lg:px-10 pt-8">
            <TopBar
              title={copy.title}
              subtitle={copy.subtitle}
              health={health}
              theme={theme}
              onCycleTheme={cycleTheme}
              onOpenPalette={() => setPaletteOpen(true)}
            />
            {!connected && (
              <p className="text-slate-400 text-sm mb-4">
                Waiting for the backend to start…
              </p>
            )}
            {!connected && slowStart && (
              <p className="text-amber-200 text-sm mb-4">
                {API_BASE
                  ? "The backend does not answer. Another program may be using port 11357, or security software may have blocked it. Details: %LOCALAPPDATA%\\ai.fleet.discord-mcp\\logs\\backend-spawn.log"
                  : "The backend does not answer. Start it with start.ps1."}
              </p>
            )}
            {connected && !health && (
              <p className="text-amber-200 text-sm mb-4">
                The backend stopped answering. If it does not come back, restart the app.
              </p>
            )}
            {connected && guildsLoading && guilds.length === 0 && (
              <p className="text-slate-400 text-sm mb-4">Loading servers…</p>
            )}
            {connected && tokenMissing && (
              <p className="p-4 rounded-2xl border border-amber-500/20 bg-amber-500/10 text-amber-200 text-sm mb-4">
                No bot token yet.{" "}
                <Link to="/settings" className="underline">
                  Enter it under Settings
                </Link>{" "}
                to connect your servers. The Bots page explains how to get one.
              </p>
            )}
            {connected && guildsError && !tokenMissing && (
              <div className="flex items-center gap-3 p-4 rounded-2xl border border-red-500/20 bg-red-500/10 text-red-200 mb-4">
                <AlertCircle className="w-5 h-5 flex-shrink-0" />
                <p className="text-sm flex-1">
                  Servers unavailable: {guildsError.replace(/\.$/, "")}.
                  {health ? " Check the bot token under Settings." : ""}
                </p>
                <button
                  type="button"
                  onClick={() => loadGuilds()}
                  className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-red-600/30 hover:bg-red-600/50 text-red-200 text-xs"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Retry
                </button>
              </div>
            )}
            {/* Pages load their data once, so they open only when there is a backend. */}
            {connected && children}
          </div>
        </div>
        <LoggerPanel lines={logs} />
      </main>
      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onCycleTheme={cycleTheme}
      />
    </div>
  );
}
