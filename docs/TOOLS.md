# MCP Tool Reference

## Tools overview

| Tool | Purpose |
|------|---------|
| `discord_tool` | Core portmanteau -- all Discord REST operations via `operation=` |
| `discord_fleet_tool` | Fleet control plane, DevCraft bridge, Memops distiller, Forum/Thread/Reaction ops (15 ops) |
| `discord_help` | Multi-level help by category and topic |
| `discord_agentic_workflow` | High-level goal via sampling + tool calls (SEP-1577) |
| `show_guilds_card` / `show_guild_channels_card` / `show_messages_card` | Prefab UI in-chat cards |
| `start_message_watcher_tool` / `stop_message_watcher_tool` / `message_watcher_status_tool` | Inbound Gateway/poll comms watcher control |

## `discord(operation=…)`

Single entry point for **47 operations**. Returns `{"success": bool, …}` with operation-specific fields or `error` on failure.

### Discovery

| Operation | Key parameters |
|-----------|----------------|
| `list_guilds` | - |
| `list_channels` | `guild_id` (returns `parent_id` for hierarchy) |
| `get_channel` | `channel_id` |
| `update_channel` | `channel_id` + at least one of `name`, `topic`, `parent_id`, `position`, `nsfw`, `slowmode` |
| `update_guild` | `guild_id` + `name` and/or `description` |
| `list_members` | `guild_id`, `limit` (needs **GUILD_MEMBERS** intent) |
| `get_member` | `guild_id`, `user_id` |
| `get_guild_stats` | `guild_id` |
| `list_active_threads` | `channel_id` |
| `create_thread` | `channel_id`, `name`, optional `message_id` (thread from a message) |
| `recent` | `guild_id`, `max_channels` (1–25), `per_channel` (1–10), `channel_offset` — latest messages per recently-active channel (semaphore-capped, powers the Recents page) |
| `export_messages` | `channel_id`, `limit` — channel history as Notion/Obsidian-ready markdown |

### Messaging

| Operation | Key parameters |
|-----------|----------------|
| `send_message` | `channel_id`, `content` (max 2000 chars; over-limit rejected, never truncated) |
| `get_messages` | `channel_id`, `limit` |
| `edit_message` | `channel_id`, `message_id`, `content` |
| `delete_message` | `channel_id`, `message_id`, `reason` |
| `pin_message` | `channel_id`, `message_id` |
| `unpin_message` | `channel_id`, `message_id` |
| `get_pinned_messages` | `channel_id` |
| `create_dm` | `user_id` |

### Channels & invites

| Operation | Key parameters |
|-----------|----------------|
| `create_channel` | `guild_id`, `name`, `channel_type`, `parent_id` |
| `create_guild` | `name` (requires user OAuth2 — bot gets 403) |
| `create_invite` | `channel_id`, `max_age`, `max_uses` |
| `list_invites` | `guild_id` |
| `revoke_invite` | `invite_code` |

### Moderation

| Operation | Key parameters |
|-----------|----------------|
| `ban_member` | `guild_id`, `user_id`, `reason`, `delete_message_seconds` |
| `unban_member` | `guild_id`, `user_id`, `reason` |
| `kick_member` | `guild_id`, `user_id`, `reason` |
| `timeout_member` | `guild_id`, `user_id`, `communication_disabled_until`, `reason` |
| `list_bans` | `guild_id`, `limit` |
| `get_audit_log` | `guild_id`, `limit`, `action_type`, `user_id` |

### Roles

| Operation | Key parameters |
|-----------|----------------|
| `list_roles` | `guild_id` |
| `create_role` | `guild_id`, `name`, `permissions`, `color`, `hoist`, `mentionable` |
| `delete_role` | `guild_id`, `role_id` |
| `assign_role` | `guild_id`, `user_id`, `role_id` |
| `remove_role` | `guild_id`, `user_id`, `role_id` |
| `set_channel_permission` | `channel_id`, `overwrite_id`, `overwrite_type` (0=role, 1=member), `allow`/`deny` as comma flag names or bitfield |
| `delete_channel_permission` | `channel_id`, `overwrite_id` |

### Webhooks

| Operation | Key parameters |
|-----------|----------------|
| `list_webhooks` | `channel_id` |
| `create_webhook` | `channel_id`, `webhook_name` |
| `delete_webhook` | `webhook_id` |
| `send_webhook` | `webhook_id`, `webhook_token`, `content` |

### Server assets

| Operation | Key parameters |
|-----------|----------------|
| `list_emojis` | `guild_id` |
| `delete_emoji` | `guild_id`, `emoji_id`, `reason` |
| `list_stickers` | `guild_id` |

### RAG (LanceDB)

| Operation | Key parameters |
|-----------|----------------|
| `rag_ingest` | `channel_id`, `guild_name`, `channel_name`, `table_name`, `limit` |
| `rag_query` | `query_text`, `table_name`, `top_k` |

### Examples

```
discord(operation="list_guilds")
discord(operation="send_message", channel_id="123", content="Hello!")
discord(operation="ban_member", guild_id="456", user_id="789", reason="Spam")
discord(operation="get_audit_log", guild_id="456", limit=20)
discord(operation="rag_query", query_text="deployment decision", top_k=5)
```

## `discord_fleet_tool(operation=...)`

15 fleet, DevCraft, Memops, and extended Discord operations:

| Operation | Key parameters |
|-----------|----------------|
| `notify_fleet` | `title`, `body`, `severity` (`info`/`success`/`warning`/`error`/`critical`), `topic`, `repo`, `dedupe_key`, `channel_id`, `dry_run` |
| `list_notify_routes` | - |
| `set_notify_route` | `route_key` (`topic:*`, `repo:*`, `default`), `channel_id`, optional `title` (label) |
| `devcraft_status` | - |
| `devcraft_digest` | optional `channel_id`, `dry_run` |
| `sync_repo_channels` | `guild_id` (auto-maps guild channels to `D:\Dev\repos` checkouts) |
| `request_approval` | `title`, `action`, `body` (details), optional `channel_id` |
| `resolve_approval` | `approval_id`, `decision` (`approved`/`rejected`) |
| `distill_to_memops` | `channel_id`, optional `title`, `folder` (default `discord`), `limit`, `dry_run` |
| `trigger_reaction` | `emoji`, `channel_id`, `message_id`, `body` (content) |
| `create_thread` | `channel_id`, `name`, optional `message_id` |
| `archive_thread` | `thread_id` |
| `create_forum_post` | `channel_id`, `name`, `body` |
| `add_reaction` | `channel_id`, `message_id`, `emoji` |
| `list_reactions` | `channel_id`, `message_id`, `emoji`, `limit` |

## `discord_help`

```
discord_help(category="operations")
discord_help(category="moderation", topic="ban_member")
```

## `discord_agentic_workflow`

```
discord_agentic_workflow(goal="List servers and post a status ping to #general")
```

Returns a structured dict: `success`, `message`, `recommendations` (or error fields).

## Prompts

Registered MCP prompts:

- `discord_quick_start`
- `discord_diagnostics`
- `discord_moderation_playbook`
- `discord_rag_workflow`
- `discord_invite_operations`

## Skills

Bundled under `src/discord_mcp/skills/` — exposed as MCP resources (`skill://`):

| Skill | Focus |
|-------|-------|
| `discord-ops` | Safe discovery, messaging, invites, rate limits |
| `discord-rag` | Ingest and semantic search over channel history |

Listed in dashboard **Skills** and via `GET /api/v1/skills`.

## Resources

- `resource://discord-mcp/capabilities` — short capability summary for clients
