# Installing discord-mcp

## Prerequisites

For Options B, C and D, install these if you don't have them:

| Tool | Purpose | Install (Windows) |
|------|---------|-------------------|
| Git | Clone repo (Options C/D) | `winget install Git.Git` |
| uv | Python deps | `winget install astral-sh.uv` |
| Node.js | Webapp (Options C/D) | `winget install OpenJS.NodeJS` |
| just | Fleet recipes (optional) | `winget install Casey.Just` |

> macOS: `brew install uv git node just` · Linux: use your distro or [uv](https://docs.astral.sh/uv/) installer

You also need a **Discord bot token** — see [docs/CONFIGURATION.md](docs/CONFIGURATION.md#discord-bot-token).

---

## Option A - Ready-made download (Windows)

### Windows app

1. Go to [Releases](https://github.com/sandraschi/discord-mcp/releases/latest), download `discord-mcp-0.4.0-setup.exe` and run it.
   The installer is unsigned, so Windows SmartScreen may warn you: click **More info**, then **Run anyway**.
2. Start **Discord MCP** from the Start menu. The first start can take up to a minute.
3. Open **Settings**, paste your bot token and save.

The app needs the Microsoft WebView2 runtime, which Windows 11 and up-to-date Windows 10 already have
(otherwise: `winget install Microsoft.EdgeWebView2Runtime`). It keeps its settings and data in `%LOCALAPPDATA%\ai.fleet.discord-mcp`
and uses port **11357**, so it can run next to a copy started from source.

### Claude Desktop

1. Install uv: `winget install astral-sh.uv`
2. Download `discord-mcp-0.4.0.mcpb` from [Releases](https://github.com/sandraschi/discord-mcp/releases/latest) and drag it onto Claude Desktop.
3. Enter your bot token when asked. The first start downloads the Python packages and can take a few minutes.

---

## Option B — Fastest from source

```powershell
git clone https://github.com/sandraschi/discord-mcp
cd discord-mcp
copy .env.example .env
# Edit .env — set DISCORD_TOKEN
.\start.ps1
```

Opens dashboard **http://127.0.0.1:10757** · backend **http://127.0.0.1:10756**.

---

## Option C — Manual from source

```powershell
git clone https://github.com/sandraschi/discord-mcp
cd discord-mcp
uv sync --all-extras
Set-Location webapp
npm install
Set-Location ..
copy .env.example .env
# Edit .env — set DISCORD_TOKEN
.\start.ps1
```

**Stdio only** (no webapp):

```powershell
uv run python -m discord_mcp.server --mode stdio
```

Add to Claude Desktop (`%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "discord-mcp": {
      "command": "uv",
      "args": ["--directory", "C:\\path\\to\\discord-mcp", "run", "python", "-m", "discord_mcp.server", "--mode", "stdio"],
      "env": {
        "DISCORD_TOKEN": "your_bot_token_here",
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

Cursor wiring: [docs/CURSOR-MCP.md](docs/CURSOR-MCP.md)

---

## Option D — Developer mode

Uses `just` for bootstrap, lint, test, and serve:

```powershell
winget install Casey.Just
git clone https://github.com/sandraschi/discord-mcp
cd discord-mcp
just bootstrap
just serve
```

Full dev guide: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)

---

## Verify installation

1. Open **http://127.0.0.1:10757/dashboard** — health indicator should show backend connected.
2. Or: `GET http://127.0.0.1:10756/api/v1/health` → `"status": "ok"`, `"token_set": true`.
3. In your MCP host, ask: **List Discord guilds this bot can see.**

---

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

| Issue | Fix |
|-------|-----|
| `just` not found | `winget install Casey.Just` or use Option B/C without just |
| Port conflict | Stop other service on 10756/10757 |
| Token errors | [CONFIGURATION.md](docs/CONFIGURATION.md) |

---

*Feature overview: [README.md](README.md)*
