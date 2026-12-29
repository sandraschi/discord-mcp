# discord-mcp BUILD_LOG

Running record for NSIS / packaging builds (fleet gate requirement).

## 2026-10-08 — v0.3.0 release prep (gap-fill A–D + launcher)

**Pre-build audit (TAURI_PRODUCTION_PITFALLS §§A–J, abridged):**
- Pipeline unchanged since last good build (2026-08-25 installer). Delta is
  app code only (Python routes, webapp pages) — no Tauri config, spec, or
  Rust changes. Full A–J re-audit not required; delta risks checked:
- Spec `discord-mcp-backend.spec`: thin (`uvicorn.logging`, `_strptime`
  only, `upx=False`). No `joserfc` hiddenimport — accepted: PyInstaller
  resolves it statically, and the 08-25 build with this spec works.
- Dual Tauri trees exist (`src-tauri/` + `native/`); canonical pipeline is
  `native/` via `just build-native`. Untouched.
- KNOWN SKEW (not fixed this round): Tauri bundle version `0.1.0` vs
  pyproject `0.3.0`. Installer filename says 0.1.0, mcpb says v0.3.0.
  Recommend aligning `native/tauri.conf.json` version before next build
  (requires rebuild — version is baked into the bundle).

**Builds (all green, no failures, no regressions):**
- `scripts\mcpb-pack.ps1` → `dist/discord-mcp-v0.3.0.mcpb` (1,048,809 B,
  309 files). Gate note: prompts are runt (system 743 / user 1020 words,
  examples 1 object vs 3-4-100 spec) — functional bundle, expansion pending.
- `just build-native` → `native\target\release\bundle\nsis\Discord MCP_0.1.0_x64-setup.exe`
  (322,719,515 B), staged to `dist\` by the pipeline itself. Rust release
  compiled 2m09s, makensis clean.
- `sync-tauri-starts.ps1`: 69/69 valid, README refreshed —
  `D:\Dev\Tauri starts\discord-mcp-setup.lnk` now serves the fresh build.

**Verify:** `tsc --noEmit` clean, `ruff` clean, `pytest` 90 passed.
**Not done (v0.3.0 round):** live browser click-through (needs backend restart via
start.bat); CUA NSIS smoke (`just cua-nsis-test`); version alignment.

## 2026-10-08 — torch-free rebuild (RAG Ollama cut)
- `just build-native` green (Rust cached 1m06s, makensis clean).
- Installer `Discord MCP_0.1.0_x64-setup.exe`: **322.7MB → 124.9MB (-61%)**.
  Frozen backend `discord-mcp-backend.exe`: 321.7MB → 123.2MB.
  (torch/scipy/sklearn/transformers/tokenizers pruned via uv sync.)
- Staged to `dist/` by the pipeline; Tauri link repointed via sync
  (69/69 valid, README refreshed). No failures, no regressions.

## 2026-12-29 - v0.4.0, published

- Published from tag v0.4.0 (69e6b4f). The packages were built from 8cf9e76; the one commit between them changes only
  README.md and docs/DEVELOPMENT.md.
- `discord-mcp-0.4.0-setup.exe` 130,793,966 B, sha256 050d8780...; `discord-mcp-0.4.0.mcpb` 230,671 B, sha256 0dacbbce....
- Windows Sandbox: update from the 0.1.0-named installer, start, close, crash, restart, uninstall, 31 pages: 13/13 phases.
  The bundle answered over stdio from a clean unpack without the repo venv.
- Earlier runs that failed, with their causes:
  - bundle pack stopped at `.bak` files in `mcpb/`;
  - no `/api/v1/request-log`, which the smoke test needs to recognise the current backend;
  - bridge text "Online" was below the fold in the small sandbox window, now "Backend online" in the top bar;
  - one build stopped on purpose after a review found webhook tokens in the new app log.
- Not covered: a real bot token inside the installed app, and Claude Desktop itself opening the bundle.
- The pack script also makes `discord-mcp.mcpb` and `install.ps1`. Not attached: `install.ps1` was not tested.
