import json
import logging
from pathlib import Path
from typing import Any

from .agentic import _assign_role, _send_message

logger = logging.getLogger(__name__)

RULES_FILE = Path.cwd() / "rules.json"


def _load_rules(strict: bool = False) -> list[dict[str, Any]]:
    """strict: raise when the file is damaged. The page must not take it for an empty list and save over it."""
    if not RULES_FILE.is_file():
        return []
    try:
        return json.loads(RULES_FILE.read_text(encoding="utf-8-sig"))
    except Exception as e:
        logger.error("Failed to load rules: %s", e)
        if strict:
            raise
        return []


def _save_rules(rules: list[dict[str, Any]]) -> bool:
    try:
        RULES_FILE.write_text(json.dumps(rules, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        logger.error("Failed to save rules: %s", e)
        return False


async def evaluate_rules(message: dict[str, Any]) -> None:
    rules = _load_rules()
    for rule in rules:
        if not rule.get("active", True):
            continue

        # 1. Trigger
        trigger = rule.get("trigger", "on_message")
        if trigger != "on_message":
            continue

        # 2. Condition
        condition_type = rule.get("condition_type", "contains")  # contains, author, channel
        condition_value = rule.get("condition_value", "")
        content = message.get("content", "")
        author = message.get("author", "")
        channel_id = message.get("channel_id", "")

        matched = False
        if condition_type == "contains":
            matched = condition_value.lower() in content.lower()
        elif condition_type == "author":
            matched = condition_value.lower() == author.lower()
        elif condition_type == "channel":
            matched = condition_value == channel_id

        if not matched:
            continue

        # 3. Action
        action_type = rule.get("action_type", "reply")  # reply, assign_role, webhook
        action_value = rule.get("action_value", "")

        logger.info("Executing automation rule '%s' (type=%s)", rule.get("name"), action_type)

        try:
            if action_type == "reply":
                await _send_message(channel_id=channel_id, content=action_value)
            elif action_type == "assign_role":
                # "role_id", or "guild_id,role_id" for poll mode, where messages carry no guild
                rule_guild, _, role_id = action_value.rpartition(",")
                guild_id = message.get("guild_id") or rule_guild.strip()
                user_id = message.get("author_id", "")
                if guild_id and user_id and role_id.strip():
                    result = await _assign_role(guild_id=guild_id, user_id=user_id, role_id=role_id.strip())
                    logger.info("Rule '%s': %s", rule.get("name"), result)
                else:
                    logger.warning("Rule '%s' skipped: guild, user or role id missing", rule.get("name"))
            elif action_type == "webhook":
                import httpx

                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.post(action_value, json={"rule_triggered": rule.get("name"), "message": message})
        except Exception as e:
            logger.error("Rule execution failed: %s", e)
