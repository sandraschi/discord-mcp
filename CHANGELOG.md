
## [Unreleased]

## [0.4.0] - 2026-12-29
### Fixed (2026-12-29, installed app and Claude Desktop bundle)
- **Data loss in the installed app:** scheduled messages, notification routes, approvals and statistics were stored in
  the Windows temp folder (`%TEMP%\data`) and lost as soon as something cleaned it. They now live in
  `%LOCALAPPDATA%\ai.fleet.discord-mcp`, with the settings. Settings, automation rules, Slack links and the search index
  of older builds are taken along; the databases in `%TEMP%\data` are not. (Corrected after the release: this entry
  first said the data was deleted whenever the app closed.)
- **Own port 11357:** the installed app used port 10756, the same as a copy running from source, and stopped whatever
  program held that port. It now has its own port and only ever stops its own leftover backend.
- Closing the app stops the whole backend; before, the server kept running in the background.
- The Scheduled Messages page works in the installed app, and Settings finds Ollama there.
- Pages wait for the backend to start, instead of showing errors that stayed. Rules and Slack links that could not be
  loaded can no longer be overwritten. If the backend does not start, the app says so and names the log file.
- Starting the app twice shows the open window instead of breaking it.
- First start: a plain hint to enter the bot token instead of a red error, the backend state on every page, a local logo,
  the activity log no longer hidden behind the sidebar, and pages open at the top. The LLM label says "configured"
  unless a model server really answered.
- Webhook addresses and tokens are no longer written to logs, and a rules or Slack file that is damaged is reported as
  an error instead of an empty list.
- The app starts on a clean Windows without the Visual C++ runtime. Updating stops the running app first.
- The `.mcpb` bundle installs its dependencies (0.3.0 did not start), asks for the bot token, and lists the real tools.
### Fixed (2026-12-21 and 2026-12-22)
- Scheduler, approvals, search index, rules, threads, reply loop and operator checks; messages expose `author_id`.
- The embed builder sends real embeds; the scheduled list shows errors.
- Digest and CI alerts are retried, approvals are recorded before their reactions, `fleet-*` channels are mapped.
### Added & Fixed (2026-12-07)
- **WAL SQLite persistence (`storage.py`)**: durable `data/discord_mcp.db` for analytics counters/hourly volume (survives NSSM restarts), fleet notify routes, deduplicated incident threads, dispatch history, and remote gatekeeper approvals.
- **Universal Fleet Notification Bus (`notify.py`)**: `POST /api/v1/notify` + route CRUD (`/api/v1/notify/routes`, `/api/v1/notify/history`) with `explicit > repo:<name> > topic:<name> > default > DISCORD_NOTIFY_CHANNEL_ID` resolution, severity-styled embeds, rate-limit checks, and `dedupe_key` thread grouping.
- **DevCraft Fleet Control Plane (`devcraft_bridge.py`)**: bridges to `devcraft-mcp.exe tool <NAME>` for morning digest push (`POST /api/v1/devcraft/digest`), per-repo channel auto-mapping (`POST /api/v1/devcraft/sync-channels`), mobile chat commands (`!todo`, `!claim`, `!release`, `!status`, `!ci`) in watched channels, and phone-in-the-loop approvals (`/api/v1/devcraft/approvals`).
- **Discord-to-Memops Distiller & Reaction Triggers (`distiller.py`)**: summarizes Discord channels/threads via local Ollama and writes notes to `advanced-memory-mcp` REST (`http://localhost:10705/api/v1/main/knowledge/entities`); emoji workflows (approve/reject approvals, Memops distill, DevCraft todo, RAG bookmark).
- **Extended Discord Primitives & `discord_fleet_tool` (`ops_extended.py`, `routes_v2.py`)**: Forum post creation, thread create/archive, reaction add/list, and a 15-operation `discord_fleet_tool` portmanteau registered on FastMCP.
- **Webapp `DevCraft & Fleet` page (`/devcraft`)**: live DevCraft cockpit KPIs, digest push, repo-channel auto-mapper, fleet notify route manager/tester, approval queue, and Memops distiller.
- **Lifespan & Gate Hygiene**: composed `_discord_mcp_http.lifespan(app)` inside a single `@asynccontextmanager` (fixing silently ignored `@app.on_event` hooks), added `GET /api/v1/diagnostics`, aligned version to `0.3.0` across `__init__.py`/manifests/`/api/v1/meta`, fixed `ruff check .` & `ruff format --check .` (91 files green), excluded `dist/` in `webapp/biome.json`, removed tracked `justfile.bak-*` files, and expanded test suite to 106 passing tests.

### Fixed (2026-10-09, assfix)
- **Orderly shutdown:** new `POST /api/shutdown` (200 + 500 ms delayed exit) so
  the NSSM/fleet launcher restarts without hard-killing mid-write flows.
  Regression test `tests/test_shutdown.py` (95 tests pass).
- **MCPB manifests:** `${PWD}` → `${__dirname}`, stdio entry
  (`python -m discord_mcp --mode stdio`), tool list/version synced; pack-script
  template fixed. Audit: no NONSPEC/SIDECAR (remaining WARNs: vendored shim,
  README one-liner, NSIS hook — deferred).
- **Lint gates:** ruff `S110`/`S112` un-ignored (4 silent swallows in `depot.py`
  now log), `T20` enforced, `ruff format` clean, `biome.json` schema drift fixed.
  Webapp `biome:ci` still reports ~7000 pre-existing findings — dedicated cleanup
  pass required; pre-commit biome hook installed warn-only until then.
- **Session context + hygiene:** Claude `SessionStart` hooks, `.windsurfrules`
  mirror, `.pre-commit-config.yaml`, `renovate.json`, `.gitignore` (`reports/`,
  `*.mcpb`, `native/gen/`), new `docs/ONBOARDING.md`.
### Changed (2026-10-08)
- **RAG embeddings via Ollama (torch stack dropped).** Default provider is
  now `ollama/nomic-embed-text` (768d, model pulls lazily on first use);
  `sentence-transformers` removed from dependencies with it go torch,
  scipy, scikit-learn, transformers (~600MB of venv). Opt-in local path
  (`RAG_EMBEDDINGS=local`, FastEmbed → sentence-transformers) preserved.
  New: batched `/api/embed` client, vector-width guard (384d tables fail
  loudly with an `overwrite=true` rebuild hint instead of corrupt results),
  `embedding_provider`/`embedding_dim` in RAG telemetry. Env:
  `RAG_EMBEDDINGS`, `OLLAMA_BASE_URL`, `RAG_EMBED_MODEL`. Live-verified
  against local Ollama. Existing 384d tables need one full re-ingest.
### Added (2026-10-08)
- **Webapp gap fill A–D: every backend tool now has UI.** P1 moderation:
  message edit/delete (list + card views, inline editor), member timeout
  presets (10m/1h/24h/7d), invite revoke. P2: channel edit dialog
  (name/topic/slowmode), pins panel + per-message Pin/Unpin, webhook
  test-fire, EmbedBuilder silent channel-load fixed. P3: NEW
  `PUT/DELETE /api/v1/channels/{id}/permissions/{overwrite_id}` routes +
  Roles overwrites matrix (4 flags × allow/inherit/deny, live table), DM
  mode on Send, guild rename. P4: live prompt descriptions on Tools
  (`/api/v1/meta.prompt_descriptions`, old-backend compatible).
- **New `recent` portmanteau op + `GET /api/v1/guilds/{id}/recent`** (latest
  messages per active channel, semaphore-5, powers the new Recents page).
- **Launcher orchestrator:** repo `start.ps1` self-elevates (one UAC),
  restarts the NSSM service with fresh-PID proof, recycles vite, gates on
  health; `mcp-central-docs/starts/discord-start.bat` funnels to it;
  config declares `NssmService` + `Kind='nssm'`. Webapp hangs fixed
  (ServerTree lazy threads, Discord timeout 120s→20s, global error banner,
  no silent failures on 8 pages).
### Added (2026-10-02)
- **`show_messages_card(channel_id, since="today", limit=50)`**: Prefab cards for channel messages,
  oldest first. `since` accepts `today` (midnight Europe/Vienna), `all`, `YYYY-MM-DD` or an ISO
  datetime. Work-report digests (`[agent] date | title | status`) get an agent/status header.
  Message text is shown as plain text in the card; the text returned to the model is wrapped as
  untrusted data. Report headers use allowlisted agent/status values only, so a forged post cannot
  put attacker text in a card title. Adds `tzdata` on Windows (no system tz database).

### Fixed & Infrastructure (2026-09-10)
- **NSSM Service & Path Recovery (Fleet-Wide `D:\Dev\repos` Migration):**
  - Repointed `discord-mcp` and 15 other fleet services from stale `C:\dev\repos` paths to canonical `D:\Dev\repos\discord-mcp` across 60 registry keys.
  - Added user DACL (`sc.exe sdset`) granting service query, start, and stop rights to `sandr` without administrative elevation.
  - Configured persistent Windows Service Control Manager failure actions (`actions= restart/5000/restart/10000/restart/30000 reset= 86400`) for unattended auto-recovery across reboots and crashes.
  - Fixed `.env` token resolution: populated `DISCORD_TOKEN` alongside `DISCORD_BOT_TOKEN`, verified live Discord gateway connectivity, and restored web dashboard status on `:10757` to green (`status: ok`, `token_set: true`).
  - Modernized `start.ps1` to delegate to fleet-standard `Invoke-FleetWebappStart.ps1`.
  - Optimized NSSM execution to invoke `.venv\Scripts\python.exe` directly, eliminating intermediate `uv.exe` wrapper process bloat.
  - Created fleet automation tools `repoint-all-services.bat` and `optimize-fleet-ram.bat`.

### Added
- **Full channel/category permission-overwrite coverage (44 -> 46 operations): `set_channel_permission`, `delete_channel_permission`.**
  - Role management (`create_role`/`assign_role`/`remove_role`) controls what a role grants
    server-wide, but not what it can do in a *specific* channel or category -- that's a separate
    Discord mechanism (permission overwrites on the channel/category itself), which had no
    coverage until now.
  - `set_channel_permission(channel_id, overwrite_id, overwrite_type, allow, deny)`: PUT
    `/channels/{id}/permissions/{overwrite_id}`. `overwrite_type` 0=role, 1=member. `allow`/`deny`
    accept either a raw bitfield string or comma-separated flag names (`VIEW_CHANNEL,SEND_MESSAGES`)
    resolved against a `_PERMISSION_FLAGS` table, so callers don't hand-compute Discord's bitfield
    values. Category overwrites cascade to channels inside unless the channel has its own overwrite
    for the same role/member.
  - `delete_channel_permission(channel_id, overwrite_id)`: DELETE the overwrite, reverting to
    whatever the parent category or the role's other grants provide. Added to `_DESTRUCTIVE_OPS`
    (DeepFang preflight-gateable) since removing a restriction can open access unexpectedly;
    `set_channel_permission` is not gated, matching `assign_role`/`create_role`.
  - `get_channel`/`list_channels` now also return each channel's `permission_overwrites`, so
    existing access can be audited without a separate call.
  - Tests: `tests/test_portmanteau_ops.py` (8 new cases -- named-flag resolution, raw bitfield
    passthrough, unknown-flag rejection, missing-param validation, 403/404 handling, overwrite
    surfaced on `get_channel`).

### Added
- **Comms watcher: active-window schedule + auto-RAG UI toggle.**
  - Watcher can be restricted to time windows (`schedule: {tz, windows:[{days, start, end}]}`)
    - days: `wd` / `we` / `all` / `0,2,4` (Mon=0); end <= start wraps overnight.
    - Outside windows the gateway stays connected but nothing dispatches
      (webhook, auto-reply, RAG, rules) - single gate in `_dispatch_inbound`.
  - Webapp Comms page: auto-RAG checkbox (default off) + schedule editor
    (tz, days, start/end) + status readout; REST body + status extended.
  - Env autostart now honors `DISCORD_COMMS_AUTO_RAG`.
  - Tests: `tests/test_watcher_schedule.py` (6 cases).

### Housekeeping (2026-08-05)
- Commit `5fee45f` (gitignore lib/ anchor fix) also carries the repo's pre-existing uncommitted
  WIP (cua webapp test scripts, TopBar theme work, index.css, lib helpers) - reviewed and kept.

### Added
- **7 new portmanteau operations (36 -> 43):** `get_channel`, `update_channel` (rename/topic/move-to-category/position/nsfw/slowmode), `update_guild`, `pin_message`, `unpin_message`, `get_pinned_messages`, `create_thread` (standalone or from a message). REST mirrors for all of them (`GET|PATCH /api/v1/channels/{id}`, `PATCH /api/v1/guilds/{id}`, `/api/v1/channels/{id}/pins`, `/api/v1/channels/{id}/threads`).
- **`list_channels` now returns `parent_id`** so the webapp can render the server hierarchy.
- **Server tree page** (`/tree`): collapsible category -> channel -> thread hierarchy with icons, plus a copyable ASCII view.
- **Servers catalog page** (`/guilds`): categorized "My servers" vs "Following" cards with curated descriptions/tags for known servers (opencode, ollama, lm studio, cursor), favorites, and **global server selection** via a Zustand store — one pick updates every page and persists to localStorage.
- **Human-readable audit log**: backend resolves action labels, actor and target names; frontend renders color-coded action badges and snowflake-derived timestamps.
- **Sampling model auto-resolution**: when `DISCORD_SAMPLING_MODEL` is unset, the server probes Ollama `/api/tags` and picks an installed model (prefers `llama3.2:3b`, excludes `:cloud` tags) instead of 404ing on a stale default.
- **2000-char content guard**: `send_message`/`edit_message`/`send_webhook` reject over-limit content with a structured `content_too_long` error instead of silently truncating.
- **Biome config + gate** (`webapp/biome.jsonc`, `biome:ci` npm script): Tailwind at-rule support; the fleet CI biome step now passes.

### Fixed
- **LLM completion 404**: agentic/sampling used the uninstalled default model `llama3.2`; agentic errors now include HTTP status + provider body.
- **Nested `<button>`** in the servers catalog (card vs favorite toggle).

## [0.3.0] — 2026-07-24

### Added
- **Prefab UI cards:** `show_guilds_card` and `show_guild_channels_card` with rich in-chat cards, `ToolResult(is_error=True)` on failure paths.
- **Skills REST endpoint:** `GET /api/v1/skills/{name}` returns full SKILL.md content.
- **Skills page rewrite:** Expandable cards load full content from REST, rendered with react-markdown (proper headings, code blocks, lists).
- **Chat skill-first architecture:** Fetches skills on mount, shows active skill badge in controls bar, Ollama online/offline status indicator.
- **SOTA provider detection:** Settings page probes Ollama (:11434), LM Studio (:1234), vLLM (:8000) in parallel with per-provider status, provider/model selector, model discovery, GPU opportunity prompt.
- **Governance files:** MIT license, CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md, issue/PR templates.
- **MCPB bundle scaffold:** manifest.json, assets/icon.png, prompts (system.md 3000+w, user.md 4000+w, examples.json 100+).
- **Channel CRUD:** `delete_channel` operation; REST endpoints; Create/Delete on Channels page.
- **Help page rewrite:** 6 substantive tabs — About Discord, What You Can Do, MCP Tools, RAG, Env & Setup, FAQ.
- **Markdown export:** `export_messages` operation for Notion/Obsidian. REST `/export`. Copy button on Messages page.
- **Channel navigation:** Click channel name → Messages page with channel pre-loaded.
- **Create invite form:** Invites page with channel selector, max age/uses, one-click copy.
- **Invite usage badges:** Green "Used Nx" badge for used invites, refresh button.
- **Live test suite:** 8 integration tests against real Discord API.
- **docs/PLATFORMS.md:** Discord vs Slack, Reddit, Telegram, Teams.
- **Docs:** AI & LLM policy, rate limits, bot verification, guild master flow, permissions clarification.

### Fixed
- **`webapp/start.ps1`:** Added missing `$Root` definition — `Split-Path $PSScriptRoot -Parent` was missing, causing `Join-Path` to resolve `scripts\FleetStartMode.ps1` as a relative path. Fixed `Split-Path -LiteralPath` + `-Parent` parameter set conflict.
- **Empty message validation:** 422 instead of 502 on empty content.
- **Invite REST endpoints:** Added create + revoke endpoints.

# Changelog

All notable changes to **discord-mcp** are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Versioning is semantic for releases.

## [Unreleased]
### Housekeeping (2026-08-05)
- Commit `5fee45f` (gitignore lib/ anchor fix) also carries the repo's pre-existing uncommitted
  WIP (cua webapp test scripts, TopBar theme work, index.css, lib helpers) - reviewed and kept.

### Changed

- **Documentation:** Fleet README structure — short README with TOC; detailed guides in `docs/` (CONFIGURATION, TOOLS, WEBAPP, CURSOR-MCP, DEVELOPMENT, TROUBLESHOOTING); INSTALL.md Options A–D.

## [0.2.0] - 2026-06-08

### Added

- **36 portmanteau operations:** moderation (`ban_member`, `unban_member`, `kick_member`, `timeout_member`, `list_bans`), messaging (`edit_message`, `delete_message`, `create_dm`), roles, webhooks, emojis, stickers, `get_audit_log`.
- **30 REST endpoints** mirroring new operations under `/api/v1/…` (OpenAPI at `/docs`).
- **CI:** GitHub Actions on Windows — ruff lint, pytest.
- **Tests:** rate-limit and REST health/meta/skills coverage (14 pass, 1 xfail for `/mcp` lifespan).
- **Playwright e2e:** dashboard and API smoke tests in `webapp/e2e/`.
- **Tauri native scaffold** under `native/` (release build on `v*` tags).
- **Vendored `scripts/FleetStartMode.ps1`** — no runtime dependency on mcp-central-docs.
- **Agentic workflow** expanded tool surface for moderation, roles, and webhooks.

### Fixed

- **Security (S104):** uvicorn binds to `127.0.0.1` instead of `0.0.0.0`.
- **Security (S110):** bare `except: pass` replaced with logged warnings in sampling handler.
- **`webapp/start.ps1`:** repo root path and FleetStartMode per-port clearing.

### Changed

- **FastMCP 3.2** standardization (`pyproject.toml`, sampling, skills caching).
- Webapp UI refresh across dashboard, guilds, channels, messages, settings, stats pages.
- Removed unused `structlog` dependency; improved docstrings and TYPE_CHECKING hygiene.

## [0.1.0] - 2026-03-20

### Added

- **FastMCP 3.1** server: `discord`, `discord_help`, `discord_agentic_workflow`; instructions; sampling handler (`DiscordSamplingHandler`, `DISCORD_SAMPLING_*`); **SkillsDirectoryProvider** (`src/discord_mcp/skills/`); prompts; resource `resource://discord-mcp/capabilities`.
- **REST:** `GET /api/v1/health`, `/meta`, `/skills`; FastAPI routes under `/api/v1/…`.
- **MCP HTTP:** Streamable HTTP mounted at **`/mcp`** (same host as REST, default port **10756**).
- **`.env` loading:** `python-dotenv` loads repo-root `.env` at startup (`DISCORD_TOKEN`, sampling vars).
- **Webapp (10757):** Fleet-style shell (top bar, activity log), pages Dashboard, Tools, Skills, Apps; Vite proxy to backend.
- **Starts launcher:** `mcp-central-docs/starts/discord-start.bat` → resolves to `discord-mcp/webapp` (relative `cd`, not symlink — avoids `%dp0` failure).
- **Glama:** `glama.json` for local discovery.
- **Discord API 429:** Automatic retry (up to 5) using `retry_after` / `Retry-After`; structured `_discord_api_error` for remaining failures.

### Fixed

- **`webapp/start.ps1`:** Repo root was one directory too high (`Split-Path` ×2); corrected to single parent of `webapp`.
- **Rate limit UX:** Clearer handling of Discord's per-route 429 vs in-repo anti-spam limits (documented in README).

### Changed

- Replaced `FastMCP.from_fastapi`-only wiring with explicit **FastMCP** instance + REST app + `app.mount("/mcp", …)`.


