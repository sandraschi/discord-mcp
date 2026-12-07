import {
  AlertCircle,
  Bell,
  Brain,
  Check,
  GitBranch,
  Plus,
  RefreshCw,
  Rocket,
  Send,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  api,
  type DevCraftApproval,
  type DevCraftStatusResponse,
  type Guild,
  type NotifyHistoryRow,
  type NotifyRoute,
} from "../lib/api";

export default function DevCraft() {
  const [dc, setDc] = useState<DevCraftStatusResponse | null>(null);
  const [routes, setRoutes] = useState<NotifyRoute[]>([]);
  const [history, setHistory] = useState<NotifyHistoryRow[]>([]);
  const [approvals, setApprovals] = useState<DevCraftApproval[]>([]);
  const [guilds, setGuilds] = useState<Guild[]>([]);
  const [selectedGuild, setSelectedGuild] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Route form
  const [routeKey, setRouteKey] = useState("topic:digest");
  const [routeChannel, setRouteChannel] = useState("");
  const [routeLabel, setRouteLabel] = useState("");

  // Notify tester form
  const [notifyTitle, setNotifyTitle] = useState("");
  const [notifyBody, setNotifyBody] = useState("");
  const [notifyTopic, setNotifyTopic] = useState("ops");
  const [notifySeverity, setNotifySeverity] = useState("info");
  const [notifyDedupe, setNotifyDedupe] = useState("");

  // Memops distiller form
  const [distillChannel, setDistillChannel] = useState("");
  const [distillTitle, setDistillTitle] = useState("");
  const [distillFolder, setDistillFolder] = useState("discord");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErr(null);
    try {
      const [dcRes, rRes, hRes, aRes, gRes] = await Promise.all([
        api.getDevCraftStatus(),
        api.getNotifyRoutes(),
        api.getNotifyHistory(15),
        api.getApprovals(),
        api.getGuilds().catch(() => ({ guilds: [] })),
      ]);
      setDc(dcRes);
      setRoutes(rRes.routes ?? []);
      setHistory(hRes.history ?? []);
      setApprovals(aRes.approvals ?? []);
      const gList = gRes.guilds ?? [];
      setGuilds(gList);
      if (gList.length > 0) {
        setSelectedGuild((prev) => prev || gList[0].id);
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleDigest = async (dryRun: boolean) => {
    setNotice(null);
    setErr(null);
    try {
      const res = await api.postDevCraftDigest("", dryRun);
      if (!res.success) {
        setErr(String(res.error ?? "Digest failed"));
      } else {
        setNotice(
          dryRun
            ? "Digest dry-run succeeded (preview valid)."
            : "Morning digest posted to Discord.",
        );
        loadAll();
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const handleSyncChannels = async () => {
    if (!selectedGuild) return;
    setNotice(null);
    setErr(null);
    try {
      const res = await api.syncRepoChannels(selectedGuild);
      if (!res.success) {
        setErr(res.error ?? "Sync failed");
      } else {
        setNotice(
          `Auto-mapped ${res.matched_count ?? 0} repo channels to fleet notify routes.`,
        );
        loadAll();
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const handleAddRoute = async () => {
    if (!routeKey.trim() || !routeChannel.trim()) return;
    setErr(null);
    try {
      await api.upsertNotifyRoute(
        routeKey.trim(),
        routeChannel.trim(),
        routeLabel.trim(),
      );
      setRouteChannel("");
      setRouteLabel("");
      setNotice(`Saved route ${routeKey.trim()}`);
      loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const handleDeleteRoute = async (key: string) => {
    setErr(null);
    try {
      await api.deleteNotifyRoute(key);
      loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const handleSendNotify = async () => {
    if (!notifyTitle.trim()) return;
    setErr(null);
    setNotice(null);
    try {
      const res = await api.sendFleetNotify({
        title: notifyTitle.trim(),
        body: notifyBody.trim(),
        topic: notifyTopic.trim() || "general",
        severity: notifySeverity,
        dedupe_key: notifyDedupe.trim(),
      });
      if (!res.success) {
        setErr(String(res.error ?? "Notify failed"));
      } else {
        setNotice(
          `Notification dispatched (${res.deduplicated ? "grouped in thread" : "new message"}).`,
        );
        setNotifyTitle("");
        setNotifyBody("");
        loadAll();
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const handleResolveApproval = async (
    id: string,
    decision: "approved" | "rejected",
  ) => {
    setErr(null);
    try {
      await api.resolveApproval(id, decision);
      setNotice(`Approval ${id} marked ${decision}.`);
      loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const handleDistill = async () => {
    if (!distillChannel.trim()) return;
    setErr(null);
    setNotice(null);
    try {
      const res = await api.distillToMemops({
        channel_id: distillChannel.trim(),
        title: distillTitle.trim(),
        folder: distillFolder.trim() || "discord",
      });
      if (!res.success) {
        setErr(String(res.error ?? "Distill failed"));
      } else {
        setNotice(
          `Distilled ${res.message_count ?? 0} messages to Memops (${res.title ?? "note"}).`,
        );
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const st = dc?.status;

  return (
    <div
      className="space-y-6 py-4 max-w-6xl font-sans"
      data-testid="devcraft-page"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Rocket className="w-8 h-8 text-indigo-400" />
          <div>
            <h1 className="text-2xl font-bold text-white tracking-tight">
              DevCraft & Fleet Control Plane
            </h1>
            <p className="text-sm text-slate-400">
              Morning digest push, per-repo channel auto-router, fleet notify
              bus, remote approvals, and Memops distiller
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={loadAll}
          disabled={loading}
          className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-200 text-xs font-semibold border border-white/10"
        >
          <RefreshCw
            className={loading ? "w-3.5 h-3.5 animate-spin" : "w-3.5 h-3.5"}
          />
          Refresh
        </button>
      </div>

      {err && (
        <div className="flex items-center gap-2 p-3 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{err}</span>
        </div>
      )}
      {notice && (
        <div className="flex items-center gap-2 p-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-200 text-sm">
          <Check className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* DevCraft Status KPIs */}
      <div className="rounded-2xl border border-white/10 bg-[#0f0f12]/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-indigo-400" />
            <h2 className="text-sm font-bold text-white">
              DevCraft Cockpit {st?.version ? `v${st.version}` : ""}
            </h2>
            <span
              className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                dc?.available
                  ? "bg-emerald-500/15 text-emerald-300"
                  : "bg-amber-500/15 text-amber-300"
              }`}
            >
              {dc?.available ? "Connected" : "Unavailable"}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleDigest(true)}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 font-semibold"
            >
              Dry-Run Digest
            </button>
            <button
              type="button"
              onClick={() => handleDigest(false)}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs text-white font-semibold"
            >
              Post Morning Digest
            </button>
          </div>
        </div>

        {st && (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
            {[
              { label: "Crafts", val: st.crafts ?? 0 },
              { label: "Dirty Repos", val: st.dirty_worktrees ?? 0 },
              { label: "Open Todos", val: st.todos_open ?? 0 },
              {
                label: "Claims (Stale)",
                val: `${st.claims ?? 0} (${st.stale_claims ?? 0})`,
              },
              {
                label: "Issues / PRs",
                val: `${st.open_issues ?? 0} / ${st.open_prs ?? 0}`,
              },
              { label: "Digest Age", val: `${st.digest_age_hours ?? "?"}h` },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl bg-black/30 border border-white/5 p-3"
              >
                <div className="text-[11px] text-slate-400">{item.label}</div>
                <div className="text-lg font-bold text-white mt-0.5">
                  {item.val}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-white/5">
          <select
            value={selectedGuild}
            onChange={(e) => setSelectedGuild(e.target.value)}
            className="bg-black/40 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-slate-200"
          >
            {guilds.length === 0 && <option value="">No guilds loaded</option>}
            {guilds.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name} ({g.id})
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleSyncChannels}
            disabled={!selectedGuild}
            className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-xs text-slate-200 font-semibold"
          >
            Auto-Map Repo Channels
          </button>
          <span className="text-xs text-slate-500">
            Chat commands active in watched channels:{" "}
            <code className="text-indigo-300">!todo</code>,{" "}
            <code className="text-indigo-300">!claim</code>,{" "}
            <code className="text-indigo-300">!release</code>,{" "}
            <code className="text-indigo-300">!status</code>,{" "}
            <code className="text-indigo-300">!ci</code>
          </span>
        </div>
      </div>

      {/* Fleet Notify Bus & Routes */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-white/10 bg-[#0f0f12]/80 p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-indigo-400" />
            <h2 className="text-sm font-bold text-white">
              Fleet Notify Routes ({routes.length})
            </h2>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <input
              value={routeKey}
              onChange={(e) => setRouteKey(e.target.value)}
              placeholder="topic:ci or repo:calibre-mcp"
              className="bg-black/40 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white"
            />
            <input
              value={routeChannel}
              onChange={(e) => setRouteChannel(e.target.value)}
              placeholder="Discord Channel ID"
              className="bg-black/40 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white"
            />
            <button
              type="button"
              onClick={handleAddRoute}
              className="flex items-center justify-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs text-white font-semibold"
            >
              <Plus className="w-3.5 h-3.5" /> Save Route
            </button>
          </div>
          <div className="max-h-56 overflow-y-auto divide-y divide-white/5">
            {routes.length === 0 && (
              <p className="text-xs text-slate-500 py-3">
                No routes configured yet.
              </p>
            )}
            {routes.map((r) => (
              <div
                key={r.route_key}
                className="flex items-center justify-between py-2 text-xs"
              >
                <div>
                  <span className="font-mono text-indigo-300">
                    {r.route_key}
                  </span>
                  <span className="text-slate-500 ml-2">{r.label}</span>
                  <div className="text-[11px] text-slate-400 font-mono">
                    {r.channel_id}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleDeleteRoute(r.route_key)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Send Test Notification */}
        <div className="rounded-2xl border border-white/10 bg-[#0f0f12]/80 p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Send className="w-4 h-4 text-emerald-400" />
            <h2 className="text-sm font-bold text-white">
              Dispatch Fleet Notification
            </h2>
          </div>
          <input
            value={notifyTitle}
            onChange={(e) => setNotifyTitle(e.target.value)}
            placeholder="Title (e.g. CI Failed on main)"
            className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white"
          />
          <textarea
            value={notifyBody}
            onChange={(e) => setNotifyBody(e.target.value)}
            placeholder="Body markdown..."
            rows={2}
            className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white"
          />
          <div className="grid grid-cols-3 gap-2">
            <input
              value={notifyTopic}
              onChange={(e) => setNotifyTopic(e.target.value)}
              placeholder="Topic (ops, ci)"
              className="bg-black/40 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white"
            />
            <select
              value={notifySeverity}
              onChange={(e) => setNotifySeverity(e.target.value)}
              className="bg-black/40 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white"
            >
              <option value="info">info</option>
              <option value="success">success</option>
              <option value="warning">warning</option>
              <option value="error">error</option>
              <option value="critical">critical</option>
            </select>
            <input
              value={notifyDedupe}
              onChange={(e) => setNotifyDedupe(e.target.value)}
              placeholder="dedupe_key (optional)"
              className="bg-black/40 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white"
            />
          </div>
          <button
            type="button"
            onClick={handleSendNotify}
            className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs text-white font-semibold"
          >
            Send Notification
          </button>
          {history.length > 0 && (
            <div className="pt-2 border-t border-white/5 text-[11px] text-slate-400 space-y-1 max-h-24 overflow-y-auto">
              {history.slice(0, 5).map((h) => (
                <div key={h.id} className="truncate">
                  <span className="text-indigo-300">[{h.severity}]</span>{" "}
                  {h.title}{" "}
                  <span className="text-slate-500">({h.topic || h.repo})</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Remote Approvals & Memops Distiller */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-white/10 bg-[#0f0f12]/80 p-5 space-y-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-amber-400" />
            <h2 className="text-sm font-bold text-white">
              Remote Gatekeeper Approvals ({approvals.length})
            </h2>
          </div>
          <div className="max-h-56 overflow-y-auto divide-y divide-white/5">
            {approvals.length === 0 && (
              <p className="text-xs text-slate-500 py-3">
                No approvals recorded.
              </p>
            )}
            {approvals.map((a) => (
              <div
                key={a.id}
                className="py-2.5 flex items-center justify-between gap-2 text-xs"
              >
                <div>
                  <div className="font-semibold text-white">{a.title}</div>
                  <div className="text-slate-400 font-mono text-[11px]">
                    {a.action}
                  </div>
                </div>
                {a.status === "pending" ? (
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => handleResolveApproval(a.id, "approved")}
                      className="p-1.5 rounded-lg bg-emerald-600/20 text-emerald-300 hover:bg-emerald-600/40"
                    >
                      <Check className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleResolveApproval(a.id, "rejected")}
                      className="p-1.5 rounded-lg bg-rose-600/20 text-rose-300 hover:bg-rose-600/40"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ) : (
                  <span className="px-2 py-0.5 rounded-full text-[11px] bg-white/5 text-slate-300">
                    {a.status}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#0f0f12]/80 p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Brain className="w-4 h-4 text-purple-400" />
            <h2 className="text-sm font-bold text-white">
              Discord-to-Memops Thread Distiller
            </h2>
          </div>
          <p className="text-xs text-slate-400">
            Summarizes recent channel/thread messages with local Ollama and
            writes a note to advanced-memory (:10705).
          </p>
          <input
            value={distillChannel}
            onChange={(e) => setDistillChannel(e.target.value)}
            placeholder="Discord Channel or Thread ID"
            className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              value={distillTitle}
              onChange={(e) => setDistillTitle(e.target.value)}
              placeholder="Note Title (optional)"
              className="bg-black/40 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white"
            />
            <input
              value={distillFolder}
              onChange={(e) => setDistillFolder(e.target.value)}
              placeholder="Memops folder (discord)"
              className="bg-black/40 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white"
            />
          </div>
          <button
            type="button"
            onClick={handleDistill}
            className="px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-500 text-xs text-white font-semibold"
          >
            Distill to Memops
          </button>
        </div>
      </div>
    </div>
  );
}
