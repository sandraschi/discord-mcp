"""What the installed desktop app needs: data that survives, its own port, model detection."""

import json
import re
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from discord_mcp import paths, server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def frozen(monkeypatch, tmp_path):
    app_data = tmp_path / "appdata"
    install = tmp_path / "install" / "resources"
    app_data.mkdir()
    install.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(install / "discord-mcp-backend.exe"))
    monkeypatch.chdir(app_data)
    return app_data, install


def test_installed_app_keeps_data_in_its_own_folder(frozen):
    app_data, _ = frozen
    assert paths.data_dir() == app_data / "data"


def test_from_source_data_stays_in_the_repo(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert paths.data_dir() == ROOT / "data"


def test_first_start_takes_the_0_3_0_files_along(frozen, monkeypatch, tmp_path):
    _, install = frozen
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    (install / ".env").write_text("DISCORD_SAMPLING_MODEL=old\n", encoding="utf-8")
    (install / "rules.json").write_text("[1]", encoding="utf-8")
    (install / "data" / "discord_lancedb").mkdir(parents=True)
    folder = paths.enter_app_folder()
    assert Path.cwd() == folder == tmp_path / "local" / "ai.fleet.discord-mcp"
    assert (folder / "rules.json").read_text(encoding="utf-8") == "[1]"
    assert (folder / "data" / "discord_lancedb").is_dir()

    (folder / "rules.json").write_text("[2]", encoding="utf-8")
    paths.enter_app_folder()
    assert (folder / "rules.json").read_text(encoding="utf-8") == "[2]"

    monkeypatch.setenv("DISCORD_SAMPLING_MODEL", "old")
    assert server._update_dotenv({"DISCORD_SAMPLING_MODEL": "new"})
    assert (folder / ".env").read_text(encoding="utf-8") == "DISCORD_SAMPLING_MODEL=new\n"
    assert (install / ".env").read_text(encoding="utf-8") == "DISCORD_SAMPLING_MODEL=old\n"


async def test_webhook_addresses_are_not_logged(monkeypatch, caplog):
    from discord_mcp import message_watcher, slack_bridge

    address = "https://hooks.example/services/T0/SECRET"
    monkeypatch.setattr(httpx, "AsyncClient", _fake_client(lambda request: httpx.Response(500)))
    monkeypatch.setattr(
        slack_bridge, "_load_mappings", lambda: [{"discord_channel_id": "1", "slack_webhook_url": address}]
    )
    # caplog.set_level would change the level under test, so only the handler is opened up.
    caplog.handler.setLevel(0)
    await slack_bridge.forward_to_slack("1", {"content": "x"})
    await message_watcher._fire_webhook(address, {"id": "1"})
    assert "returned" in caplog.text
    assert "SECRET" not in caplog.text


def test_health_reports_the_real_port(monkeypatch):
    monkeypatch.setattr(server, "_HTTP_PORT", 11357)
    client = TestClient(server.app)
    assert client.get("/api/v1/health").json()["port"] == 11357


def _fake_client(handler):
    transport = httpx.MockTransport(handler)
    real = httpx.AsyncClient
    return lambda **kw: real(transport=transport, **kw)


def test_local_models_are_found_by_the_backend(monkeypatch):
    def handler(request):
        if request.url.port == 11434:
            return httpx.Response(200, json={"models": [{"name": "llama3.2"}]})
        if request.url.port == 1234:
            return httpx.Response(200, json={"data": [{"id": "qwen"}]})
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "AsyncClient", _fake_client(handler))
    client = TestClient(server.app)
    engines = {e["name"]: e for e in client.get("/api/v1/local-llms").json()["engines"]}
    assert engines["Ollama"] == {"name": "Ollama", "available": True, "models": ["llama3.2"]}
    assert engines["LM Studio"]["models"] == ["qwen"]
    assert engines["vLLM"] == {"name": "vLLM", "available": False, "models": []}


def test_versions_agree():
    from discord_mcp import __version__

    toml = lambda p: re.search(r'^version = "([^"]+)"', (ROOT / p).read_text(encoding="utf-8"), re.M).group(1)  # noqa: E731
    found = {p: toml(p) for p in ("pyproject.toml", "mcpb/pyproject.toml", "native/Cargo.toml")}
    for p in ("manifest.json", "mcpb/manifest.json", "native/tauri.conf.json", "glama.json"):
        found[p] = json.loads((ROOT / p).read_text(encoding="utf-8-sig"))["version"]
    assert set(found.values()) == {__version__}, found


def test_installed_app_has_its_own_port_everywhere():
    rust = re.search(r"BACKEND_PORT: u16 = (\d+)", (ROOT / "native/src/backend.rs").read_text(encoding="utf-8")).group(
        1
    )
    cua = json.loads((ROOT / "scripts/cua-nsis-config.json").read_text(encoding="utf-8"))["backend_port"]
    api = (ROOT / "webapp/src/lib/api.ts").read_text(encoding="utf-8")
    assert rust != "10756"
    assert str(cua) == rust
    assert f"http://127.0.0.1:{rust}" in api


def test_no_page_calls_the_backend_with_a_relative_address():
    bad = [
        f"{p.name}: {line.strip()}"
        for p in (ROOT / "webapp/src").rglob("*.ts*")
        if p.suffix in {".ts", ".tsx"}
        for line in p.read_text(encoding="utf-8").splitlines()
        if re.search(r"fetch\(\s*[`'\"]/api/", line)
    ]
    assert bad == []


def test_clients_see_the_real_version():
    from discord_mcp import __version__

    assert server.mcp.version == __version__


def test_example_prompts_use_real_tools_and_operations():
    source = (ROOT / "src/discord_mcp/portmanteau.py").read_text(encoding="utf-8")
    known = set(re.findall(r'op_lower == "(\w+)"', source))
    examples = json.loads((ROOT / "assets/prompts/examples.json").read_text(encoding="utf-8"))
    assert {e["tool"] for e in examples} == {"discord_tool"}
    used = {e["input"]["operation"] for e in examples}
    assert used <= known, used - known


def test_request_log_counts_page_requests():
    client = TestClient(server.app)
    before = client.get("/api/v1/request-log").json()["count"]
    client.get("/api/v1/health")
    after = client.get("/api/v1/request-log").json()
    assert after["count"] == before + 1
    assert after["requests"][-1]["path"] == "/api/v1/health"
