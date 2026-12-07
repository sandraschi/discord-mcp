# Web Dashboard & REST API

## Dashboard

**URL:** http://127.0.0.1:10757 (Vite dev server; proxies `/api` → backend **10756**)

| Page | Route | Purpose |
|------|-------|---------|
| Dashboard | `/dashboard` | Health, KPIs (members, channels, intents, RAG), quick actions |
| Agentic Chat | `/chat` | Sampling-based agentic workflow UI |
| Servers | `/guilds` | Catalog: "My servers" vs "Following", curated descriptions, rename server, **global server selection** (persisted; every page follows) |
| Server tree | `/tree` | Category → channel → thread hierarchy, collapsible, copyable ASCII view (threads load lazily on expand) |
| Channels | `/channels` | Channel list + create/edit (name, topic, slowmode)/delete |
| Audit log | `/audit-log` | Decoded moderation/admin history (action labels, actor/target names, timestamps) |
| Invites | `/invites` | Create, list, revoke invites |
| Members | `/members` | Member list + timeout presets (needs GUILD_MEMBERS intent) |
| Messages | `/messages` | Read channel history; edit/delete/pin messages; pinned panel |
| Recents | `/recents` | Latest messages per recently-active channel, paginated cards |
| Send message | `/send` | Post to a channel or DM a member |
| Roles | `/roles` | Roles + channel permission overwrites (allow/inherit/deny matrix) |
| Favorites | `/favorites` | Saved server/channel shortcuts |
| Trawl | `/trawl` | Bulk message fetch |
| RAG (LanceDB) | `/rag` | Ingest and semantic search |
| Slack bridge | `/bridge` | Discord-to-Slack webhook channel forwarding |
| DevCraft & Fleet | `/devcraft` | DevCraft cockpit KPIs, morning digest, repo-channel auto-router, fleet notify bus, remote approvals, Memops distiller |
| Rules engine | `/rules` | No-code inbound message automation rules |
| Statistics | `/stats` | Persistent SQLite analytics, latency/error/rate-limit KPIs, message volume chart |
| Tools | `/tools` | Run MCP tools from the browser |
| Skills | `/skills` | Bundled skill previews |
| Apps | `/apps` | Fleet app links |
| Settings | `/settings` | Token, sampling, rate limit display |
| Help | `/help` | In-app help |

Launch full stack: double-click `mcp-central-docs/starts/discord-start.bat`
(or repo-root `start.bat`) and approve one UAC prompt — restarts the
`discord-mcp` NSSM backend with fresh-PID proof, recycles vite, verifies
health on :10756/:10757. Never taskkill the service child.

## REST API

**Base:** http://127.0.0.1:10756 · OpenAPI: http://127.0.0.1:10756/docs

### Core

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health`, `/api/health`, `/api/v1/health` | Standard fleet health (`version`, `git_sha`, `uptime_seconds`, `shutting_down`, `token_set`, sampling) |
| GET | `/api/v1/diagnostics` | Structured runtime diagnostics for native/CUA smoke checks |
| GET | `/api/v1/meta` | Tools, prompts, resources, skills |
| POST | `/api/shutdown` | Orderly exit (200 + 500ms delayed exit for NSSM) |
| GET | `/api/v1/skills` | Skill previews |
| POST | `/api/v1/agentic` | Agentic workflow (HTTP) |
| GET | `/api/v1/providers` | Sampling provider info |

### Fleet Notify Bus, DevCraft Bridge & Memops Distiller

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/v1/notify` | Dispatch severity embed with topic/repo routing and `dedupe_key` thread grouping |
| GET / POST / DELETE | `/api/v1/notify/routes` | Manage `topic:*` / `repo:*` / `default` channel routes in SQLite |
| GET | `/api/v1/notify/history` | Recent fleet notification dispatches |
| GET | `/api/v1/devcraft/status` | Live DevCraft cockpit telemetry (`devcraft-mcp.exe`) |
| POST | `/api/v1/devcraft/digest` | Post DevCraft morning KPI digest embed |
| POST | `/api/v1/devcraft/sync-channels` | Auto-map guild channels to local `D:\Dev\repos` checkouts |
| GET / POST | `/api/v1/devcraft/approvals` | List or create phone-in-the-loop approval cards |
| POST | `/api/v1/devcraft/approvals/{id}/resolve` | Approve or reject a pending remote approval |
| POST | `/api/v1/distill/memops` | Summarize channel/thread with Ollama and save to `advanced-memory-mcp` (`:10705`) |
| POST | `/api/v1/reactions/trigger` | Invoke emoji workflow (approvals, Memops distill, DevCraft todo, RAG bookmark) |
| PATCH | `/api/v1/threads/{thread_id}` | Archive or lock a Discord thread |
| POST | `/api/v1/channels/{channel_id}/forum-posts` | Create a new post in a Forum channel |
| GET / POST | `/api/v1/channels/{channel_id}/messages/{message_id}/reactions` | Add or list emoji reactions |

### Servers & channels

| Method | Path |
|--------|------|
| GET | `/api/v1/guilds` |
| GET | `/api/v1/guilds/{guild_id}/channels` (includes `parent_id`) |
| GET | `/api/v1/guilds/{guild_id}/stats` |
| GET | `/api/v1/guilds/{guild_id}/invites` |
| GET | `/api/v1/guilds/{guild_id}/members` |
| GET | `/api/v1/guilds/{guild_id}/recent` (latest per active channel: `limit_channels`, `per_channel`, `offset`) |
| PATCH | `/api/v1/guilds/{guild_id}` (rename, description) |
| GET | `/api/v1/channels/{channel_id}` (includes `permission_overwrites`) |
| PATCH | `/api/v1/channels/{channel_id}` (rename, topic, move to category, position, nsfw, slowmode) |
| PUT | `/api/v1/channels/{channel_id}/permissions/{overwrite_id}` (`allow`/`deny` bitfields or flag names, `overwrite_type`) |
| DELETE | `/api/v1/channels/{channel_id}/permissions/{overwrite_id}` |

### Messages & DMs

| Method | Path |
|--------|------|
| GET | `/api/v1/channels/{channel_id}/messages` |
| GET | `/api/v1/channels/{channel_id}/threads` |
| POST | `/api/v1/channels/{channel_id}/threads` (create thread, optional `message_id`) |
| POST | `/api/v1/channels/{channel_id}/messages` |
| PATCH | `/api/v1/channels/{channel_id}/messages/{message_id}` |
| DELETE | `/api/v1/channels/{channel_id}/messages/{message_id}` |
| GET | `/api/v1/channels/{channel_id}/pins` |
| PUT | `/api/v1/channels/{channel_id}/pins/{message_id}` |
| DELETE | `/api/v1/channels/{channel_id}/pins/{message_id}` |
| POST | `/api/v1/dm` |

### Moderation, roles, webhooks, assets

Routes under `/api/v1/guilds/…` and `/api/v1/channels/…` for bans, kicks, timeouts, roles, webhooks, emojis, stickers, and audit logs — mirror the portmanteau operations. See OpenAPI `/docs` for the full list.

### RAG

| Method | Path |
|--------|------|
| POST | `/api/v1/rag/query` |

## MCP HTTP

Streamable HTTP endpoint for remote MCP clients:

- **URL:** http://127.0.0.1:10756/mcp
- **Discovery:** `GET /api/v1/meta`

Stdio mode (IDE hosts): `uv run python -m discord_mcp.server --mode stdio`

Dual mode (default via `start.ps1`): REST + `/mcp` on port 10756.
