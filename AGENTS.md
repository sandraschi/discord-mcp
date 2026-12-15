# discord-mcp — Agent Guide

Fleet MCP server (Comms lane). See `justfile` for available recipes.

## Overview

FastMCP 3.2 Discord MCP server — 47+ portmanteau operations, sampling, agentic workflow, SOTA RAG with local LanceDB + FastEmbed/sentence-transformers, selective guild/channel depot archiving, and fleet webapp (ports 10756/10757).

## Standards

- FastMCP 3.2+ portmanteau tool pattern — `discord(operation=…)` dispatches internally (includes `rag_sweep`, `rag_query`, `rag_stats`, `depot_sync`, `depot_list`)
- Responses: structured dicts with `success`, `message`, domain-specific fields
- Dual transport: stdio (Cursor/Claude Desktop) + HTTP (`/mcp` on port 10756)
- RAG Operations Standard compliant: non-blocking asynchronous sweep jobs (`POST /api/rag/sweep`, `GET /api/rag/status/{job_id}`, `GET /api/rag/stats`) and local channel depot caching (`data/depot/guilds/{guild_id}/{channel_id}.jsonl`)
- See [mcp-central-docs](https://github.com/sandraschi/mcp-central-docs) for fleet-wide coding standards

## Key Files

- `README.md` — full documentation
- `pyproject.toml` — build config and entry points
- `docs/TECHNICAL.md` — architecture, env, Discord 429 behavior
- `CLAUDE.md` — Claude Code context (if present)

Install docs: follow mcp-central-docs/standards/AGENT_INSTALL_REFERENCE.md

## Quick Ref

```powershell
just test
just lint
just serve
```

## Session close (HARD — no dirty-tree handoffs)

End EVERY working session with zero `git status` dirt attributable to you:
finish and commit it, or revert it. Never leave WIP for "someone else"
— past sessions did exactly that and it cost a full incident review.
Update HANDOVER.md (root + mirror at
`mcp-central-docs/projects/discord-mcp/HANDOVER.md`) with: what changed,
how it was verified, what is still open, what was deliberately NOT done.
`.bak` files are gitignored — clean them when the work is accepted.

After ANY change to start procedures (start.ps1/bat, fleet-start.config.ps1,
engine, starts/ wrapper): re-verify the click-chain from
`mcp-central-docs/starts/discord-start.bat` to healthy ports, and keep the
fleet parsers green (launcher audit L0, manifest sync DryRun). That bat is
Sandra's entry point — it must work ALL the time, every time. No exceptions.


## Fleet rules: line endings and branches

- Line endings are LF only (UTF-8, no BOM); only `.bat` and `.cmd` keep CRLF. The repo's
  `.gitattributes` (`* text=auto eol=lf`) and `.editorconfig` enforce this; do not remove or
  loosen them. If a tool wrote CRLF, convert your own files back to LF before committing, and
  never commit a whole-file line-ending diff.
- One trunk: work on the default branch. Do not leave `agent/*`, feature or WIP branches behind.
  If a risky change needs isolation, use a short-lived branch or worktree, rebase it onto the
  trunk, merge it and delete it before you finish.
- Before pushing, `git fetch` and rebase onto the remote trunk. Never force-push the trunk.
- Full rules: `mcp-central-docs/templates/agent_kit/AGENTS.md` and
  `mcp-central-docs/standards/GIT_AND_GITHUB.md`.
