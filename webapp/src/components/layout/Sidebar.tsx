import {
  Ban,
  BarChart3,
  BookMarked,
  Bot,
  Calendar,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  Hash,
  HelpCircle,
  History,
  LayoutDashboard,
  LayoutGrid,
  Link2,
  List,
  MessageCircle,
  MessageSquare,
  Network,
  Palette,
  Radio,
  Rocket,
  ScrollText,
  Search,
  Send,
  Server,
  Settings,
  Share2,
  Shield,
  Star,
  Terminal,
  Users,
  Webhook,
} from "lucide-react";
import { useState } from "react";
import { NavLink } from "react-router-dom";

const NAV_GROUPS = [
  {
    id: "overview",
    label: "Overview",
    items: [
      { path: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { path: "/chat", label: "Agentic Chat", icon: MessageCircle },
      { path: "/stats", label: "Statistics", icon: BarChart3 },
    ],
  },
  {
    id: "fleet",
    label: "Automation & Fleet",
    items: [
      { path: "/devcraft", label: "DevCraft & Fleet", icon: Rocket },
      { path: "/comms", label: "Comms watcher", icon: Radio },
      { path: "/rules", label: "Rules engine", icon: Cpu },
      { path: "/scheduled", label: "Scheduled", icon: Calendar },
      { path: "/bridge", label: "Slack bridge", icon: Share2 },
      { path: "/rag", label: "RAG (LanceDB)", icon: Database },
      { path: "/trawl", label: "Trawl", icon: Search },
    ],
  },
  {
    id: "servers",
    label: "Servers & Chat",
    items: [
      { path: "/guilds", label: "Servers", icon: Server },
      { path: "/tree", label: "Server tree", icon: Network },
      { path: "/channels", label: "Channels", icon: Hash },
      { path: "/messages", label: "Messages", icon: MessageSquare },
      { path: "/recents", label: "Recents", icon: History },
      { path: "/send", label: "Send message", icon: Send },
      { path: "/embed-builder", label: "Embed Builder", icon: Palette },
      { path: "/favorites", label: "Favorites", icon: Star },
    ],
  },
  {
    id: "moderation",
    label: "Moderation",
    items: [
      { path: "/members", label: "Members", icon: Users },
      { path: "/roles", label: "Roles", icon: Shield },
      { path: "/bans", label: "Bans", icon: Ban },
      { path: "/invites", label: "Invites", icon: Link2 },
      { path: "/webhooks", label: "Webhooks", icon: Webhook },
      { path: "/audit-log", label: "Audit log", icon: ScrollText },
    ],
  },
  {
    id: "system",
    label: "System",
    items: [
      { path: "/bots", label: "Bots", icon: Bot },
      { path: "/tools", label: "Tools", icon: Terminal },
      { path: "/skills", label: "Skills", icon: BookMarked },
      { path: "/apps", label: "Apps", icon: LayoutGrid },
      { path: "/logs", label: "Logs", icon: List },
      { path: "/settings", label: "Settings", icon: Settings },
      { path: "/help", label: "Help", icon: HelpCircle },
    ],
  },
];

export default function Sidebar({
  isCollapsed,
  onToggle,
}: {
  isCollapsed: boolean;
  onToggle: () => void;
}) {
  const [closedGroups, setClosedGroups] = useState<Record<string, boolean>>({});

  const toggleGroup = (id: string) => {
    setClosedGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <aside
      style={{
        width: isCollapsed ? 80 : 260,
        backgroundColor: "var(--bg-surface)",
      }}
      className="relative flex flex-col border-r border-white/5 z-50 overflow-hidden transition-[width] duration-200"
    >
      <div className="h-20 flex items-center px-6 mb-2 shrink-0">
        <div className="flex items-center gap-4">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shrink-0">
            <MessageCircle className="text-white w-6 h-6" />
          </div>
          {!isCollapsed && (
            <div className="flex flex-col min-w-0">
              <span className="text-lg font-bold tracking-tight text-white leading-tight">
                Discord MCP
              </span>
              <span className="text-[10px] font-medium text-indigo-400/80 uppercase tracking-widest">
                Fleet Cockpit
              </span>
            </div>
          )}
        </div>
      </div>
      <nav className="flex-1 px-3 pb-4 space-y-3 overflow-y-auto">
        {NAV_GROUPS.map((group) => {
          const isGroupClosed = !isCollapsed && Boolean(closedGroups[group.id]);
          return (
            <div key={group.id} className="space-y-1">
              {!isCollapsed && (
                <button
                  type="button"
                  onClick={() => toggleGroup(group.id)}
                  className="w-full flex items-center justify-between px-3 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500 hover:text-slate-300"
                >
                  <span>{group.label}</span>
                  {isGroupClosed ? (
                    <ChevronRight className="w-3 h-3" />
                  ) : (
                    <ChevronDown className="w-3 h-3" />
                  )}
                </button>
              )}
              {!isGroupClosed &&
                group.items.map((item) => (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    title={isCollapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      `flex items-center gap-3.5 px-3 py-2 rounded-xl transition-all duration-150 ${
                        isActive
                          ? "bg-indigo-500/15 text-indigo-300 border border-indigo-500/25"
                          : "text-slate-400 hover:bg-white/5 hover:text-slate-200 border border-transparent"
                      }`
                    }
                  >
                    <item.icon className="w-4 h-4 flex-shrink-0" />
                    {!isCollapsed && (
                      <span className="text-sm font-medium truncate">
                        {item.label}
                      </span>
                    )}
                  </NavLink>
                ))}
            </div>
          );
        })}
      </nav>
      <button
        type="button"
        onClick={onToggle}
        className="h-12 flex items-center justify-center border-t border-white/5 text-slate-400 hover:text-white hover:bg-white/5 transition-colors shrink-0"
        title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        {isCollapsed ? (
          <ChevronRight className="w-5 h-5" />
        ) : (
          <ChevronLeft className="w-5 h-5" />
        )}
      </button>
    </aside>
  );
}
