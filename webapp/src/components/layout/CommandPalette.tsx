import {
  CornerDownLeft,
  Palette,
  RefreshCw,
  Rocket,
  Search,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useServerStore } from "@/store/serverStore";

interface PaletteItem {
  id: string;
  label: string;
  category: string;
  keywords: string;
  run: () => void;
}

const ROUTES: Array<{ path: string; label: string; category: string }> = [
  { path: "/dashboard", label: "Dashboard", category: "Overview" },
  {
    path: "/devcraft",
    label: "DevCraft & Fleet",
    category: "Automation & Fleet",
  },
  { path: "/chat", label: "Agentic Chat", category: "Overview" },
  { path: "/stats", label: "Statistics & Telemetry", category: "Overview" },
  { path: "/guilds", label: "Servers", category: "Servers & Chat" },
  { path: "/tree", label: "Server Tree", category: "Servers & Chat" },
  { path: "/channels", label: "Channels", category: "Servers & Chat" },
  { path: "/messages", label: "Messages", category: "Servers & Chat" },
  { path: "/recents", label: "Recents", category: "Servers & Chat" },
  { path: "/send", label: "Send Message / DM", category: "Servers & Chat" },
  {
    path: "/embed-builder",
    label: "Embed Builder",
    category: "Servers & Chat",
  },
  { path: "/favorites", label: "Favorites", category: "Servers & Chat" },
  { path: "/members", label: "Members", category: "Moderation" },
  { path: "/roles", label: "Roles & Permissions", category: "Moderation" },
  { path: "/bans", label: "Bans", category: "Moderation" },
  { path: "/invites", label: "Invites", category: "Moderation" },
  { path: "/audit-log", label: "Audit Log", category: "Moderation" },
  { path: "/webhooks", label: "Webhooks", category: "Moderation" },
  { path: "/comms", label: "Comms Watcher", category: "Automation & Fleet" },
  { path: "/rules", label: "Rules Engine", category: "Automation & Fleet" },
  {
    path: "/scheduled",
    label: "Scheduled Messages",
    category: "Automation & Fleet",
  },
  { path: "/bridge", label: "Slack Bridge", category: "Automation & Fleet" },
  { path: "/rag", label: "RAG (LanceDB)", category: "Automation & Fleet" },
  { path: "/trawl", label: "Trawl", category: "Automation & Fleet" },
  { path: "/bots", label: "Bots", category: "System" },
  { path: "/tools", label: "MCP Tools", category: "System" },
  { path: "/skills", label: "Skills", category: "System" },
  { path: "/apps", label: "Fleet Apps", category: "System" },
  { path: "/logs", label: "Logs", category: "System" },
  { path: "/settings", label: "Settings", category: "System" },
  { path: "/help", label: "Help", category: "System" },
];

export default function CommandPalette({
  open,
  onClose,
  onCycleTheme,
}: {
  open: boolean;
  onClose: () => void;
  onCycleTheme: () => void;
}) {
  const navigate = useNavigate();
  const loadGuilds = useServerStore((s) => s.loadGuilds);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setSelected(0);
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  const items = useMemo<PaletteItem[]>(() => {
    const actions: PaletteItem[] = [
      {
        id: "act:digest",
        label: "Post DevCraft Morning Digest",
        category: "Quick Action",
        keywords: "devcraft digest post fleet morning",
        run: () => {
          void api.postDevCraftDigest("", false);
          navigate("/devcraft");
        },
      },
      {
        id: "act:theme",
        label: "Cycle Cockpit Theme / Skin",
        category: "Quick Action",
        keywords: "theme skin dark light synthwave carbon obsidian",
        run: onCycleTheme,
      },
      {
        id: "act:reload-guilds",
        label: "Reload Discord Servers",
        category: "Quick Action",
        keywords: "refresh reload guilds servers",
        run: () => {
          void loadGuilds();
        },
      },
    ];
    const routeItems: PaletteItem[] = ROUTES.map((r) => ({
      id: `route:${r.path}`,
      label: r.label,
      category: r.category,
      keywords: `${r.label} ${r.path} ${r.category}`.toLowerCase(),
      run: () => navigate(r.path),
    }));
    const all = [...actions, ...routeItems];
    const q = query.trim().toLowerCase();
    if (!q) return all.slice(0, 14);
    return all
      .filter(
        (item) =>
          item.label.toLowerCase().includes(q) || item.keywords.includes(q),
      )
      .slice(0, 14);
  }, [query, navigate, onCycleTheme, loadGuilds]);

  if (!open) return null;

  const execute = (item: PaletteItem | undefined) => {
    if (!item) return;
    item.run();
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center pt-24 bg-black/70 backdrop-blur-sm px-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div
        className="w-full max-w-xl rounded-2xl border border-white/15 bg-[#101016] shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3 border-b border-white/10">
          <Search className="w-4 h-4 text-indigo-400 shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelected(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              else if (e.key === "ArrowDown") {
                e.preventDefault();
                setSelected((s) => Math.min(items.length - 1, s + 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setSelected((s) => Math.max(0, s - 1));
              } else if (e.key === "Enter") {
                e.preventDefault();
                execute(items[selected]);
              }
            }}
            placeholder="Jump to page or run action... (Ctrl+K)"
            className="flex-1 bg-transparent text-sm text-white placeholder-slate-500 outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-white/10"
            aria-label="Close command palette"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <ul className="max-h-80 overflow-y-auto py-1.5 divide-y divide-white/[0.04]">
          {items.length === 0 && (
            <li className="px-4 py-6 text-center text-xs text-slate-500">
              No matching commands or pages.
            </li>
          )}
          {items.map((item, idx) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => execute(item)}
                onMouseEnter={() => setSelected(idx)}
                className={`w-full flex items-center justify-between px-4 py-2.5 text-left text-sm transition-colors ${
                  idx === selected
                    ? "bg-indigo-500/20 text-white"
                    : "text-slate-300 hover:bg-white/5"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  {item.id === "act:digest" ? (
                    <Rocket className="w-4 h-4 text-indigo-400" />
                  ) : item.id === "act:theme" ? (
                    <Palette className="w-4 h-4 text-pink-400" />
                  ) : item.id === "act:reload-guilds" ? (
                    <RefreshCw className="w-4 h-4 text-emerald-400" />
                  ) : null}
                  <span>{item.label}</span>
                </span>
                <span className="flex items-center gap-2 text-[11px] text-slate-500">
                  <span>{item.category}</span>
                  {idx === selected && (
                    <CornerDownLeft className="w-3 h-3 text-indigo-400" />
                  )}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
