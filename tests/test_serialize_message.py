"""_serialize_message exposes the Discord author snowflake as author_id."""

from discord_mcp.portmanteau import _serialize_message


def test_serialize_message_includes_author_id():
    out = _serialize_message({"id": "1", "author": {"id": "42", "username": "sandra"}, "content": "x"})
    assert out["author_id"] == "42"


def test_serialize_message_author_id_none_when_author_missing():
    out = _serialize_message({"id": "1", "content": "x"})
    assert out["author_id"] is None
