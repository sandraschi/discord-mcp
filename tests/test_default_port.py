"""HTTP port default: fleet-wide MCP_PORT, else 10756."""

from discord_mcp.server import default_port


def test_default():
    assert default_port({}) == 10756


def test_mcp_port():
    assert default_port({"MCP_PORT": "39812"}) == 39812
