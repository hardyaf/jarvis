from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from app.config import settings


INTENT_UNKNOWN = "unknown"
INTENT_LIST_ADD = "list_add"
INTENT_LIST_GET = "list_get"
INTENT_LIST_REMOVE = "list_remove"
INTENT_LIST_MARK_COMPLETE = "list_mark_complete"
INTENT_LIST_MARK_OPEN = "list_mark_open"
INTENT_LIST_CLEAR = "list_clear"
INTENT_CALENDAR_VIEW = "calendar_view"
INTENT_CALENDAR_ADD_EVENT = "calendar_add_event"
INTENT_RECIPE_LOOKUP = "recipe_lookup"


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _IntentRule:
    name: str
    priority: int
    patterns: tuple[re.Pattern[str], ...]


def _default_classifier_config() -> dict:
    return {
        "version": 1,
        "intents": {
            INTENT_CALENDAR_ADD_EVENT: {
                "priority": 100,
                "patterns": [
                    r"\b(add|create|make|schedule)\b.*\bcal(?:e|a)ndar\s+event\b",
                    r"\b(add|create|make|schedule)\b.*\b(event|meeting|appointment)\b.*\bcal(?:e|a)ndar\b",
                    r"\b(add|create|make|schedule)\b.*\b(event|meeting|appointment)\b.*\binvite\b",
                ],
            },
            INTENT_CALENDAR_VIEW: {
                "priority": 90,
                "patterns": [
                    r"\bmy day\b",
                    r"\b(view|show|get|display)\b.*\bcal(?:e|a)ndar\b",
                ],
            },
            INTENT_RECIPE_LOOKUP: {
                "priority": 80,
                "patterns": [
                    r"\brecipe\b.*\bwith\b",
                ],
            },
            INTENT_LIST_ADD: {
                "priority": 70,
                "patterns": [
                    r"\b(add|put)\b.*\b(to|on|onto|into|in)\b",
                    r"^add\b",
                ],
            },
            INTENT_LIST_GET: {
                "priority": 60,
                "patterns": [
                    r"^(show|get|display)\b.*\blist\b",
                    r"^(show|get|display)\b",
                ],
            },
            INTENT_LIST_REMOVE: {
                "priority": 65,
                "patterns": [
                    r"\b(remove|delete|drop)\b.*\b(from|off)\b",
                    r"^(remove|delete)\b",
                ],
            },
            INTENT_LIST_MARK_COMPLETE: {
                "priority": 68,
                "patterns": [
                    r"\bmark\b.*\b(done|complete|completed)\b",
                    r"\bmark\b.*\bas\s+(done|complete|completed)\b",
                ],
            },
            INTENT_LIST_MARK_OPEN: {
                "priority": 67,
                "patterns": [
                    r"\bmark\b.*\b(open|incomplete)\b",
                    r"^(undo|reopen)\b",
                ],
            },
            INTENT_LIST_CLEAR: {
                "priority": 66,
                "patterns": [
                    r"^(clear|empty)\b.*\b(groceries|shopping|todo|to-do|tasks?|list)\b",
                    r"^(clear|empty)\b.*\b(from|in)\b",
                ],
            },
        },
    }


def _normalize_classifier_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _load_classifier_yaml(path: str) -> dict | None:
    config_path = Path(path)
    if not config_path.exists():
        return None

    try:
        raw = config_path.read_text(encoding="utf-8").strip()
    except Exception as exc:
        logger.warning("Failed reading intent classifier YAML '%s': %s", path, exc)
        return None

    if not raw:
        return None

    try:
        loaded = yaml.safe_load(raw) or {}
    except Exception as exc:
        logger.warning("Failed parsing intent classifier YAML '%s': %s", path, exc)
        return None

    if not isinstance(loaded, dict):
        logger.warning("Intent classifier YAML '%s' must be a mapping.", path)
        return None

    intents = loaded.get("intents")
    if not isinstance(intents, dict):
        logger.warning("Intent classifier YAML '%s' missing 'intents' mapping.", path)
        return None

    return loaded


def _compile_intent_rules(config: dict) -> tuple[_IntentRule, ...]:
    intents = config.get("intents", {})
    if not isinstance(intents, dict):
        return tuple()

    compiled: list[_IntentRule] = []
    for name, payload in intents.items():
        if not isinstance(name, str):
            continue
        if not isinstance(payload, dict):
            continue

        raw_patterns = payload.get("patterns", [])
        if not isinstance(raw_patterns, list):
            continue

        patterns: list[re.Pattern[str]] = []
        for raw_pattern in raw_patterns:
            if not isinstance(raw_pattern, str) or not raw_pattern.strip():
                continue
            try:
                patterns.append(re.compile(raw_pattern, flags=re.IGNORECASE))
            except re.error as exc:
                logger.warning(
                    "Invalid regex pattern for intent '%s': %s (%s)",
                    name,
                    raw_pattern,
                    exc,
                )

        if not patterns:
            continue

        priority_raw = payload.get("priority", 0)
        try:
            priority = int(priority_raw)
        except (TypeError, ValueError):
            priority = 0

        compiled.append(_IntentRule(name=name.strip(), priority=priority, patterns=tuple(patterns)))

    compiled.sort(key=lambda item: item.priority, reverse=True)
    return tuple(compiled)


@lru_cache(maxsize=1)
def _get_intent_rules() -> tuple[_IntentRule, ...]:
    loaded = _load_classifier_yaml(settings.intent_classifier_path)
    if loaded is None:
        loaded = _default_classifier_config()

    compiled = _compile_intent_rules(loaded)
    if compiled:
        return compiled

    return _compile_intent_rules(_default_classifier_config())


def clear_task_intent_cache() -> None:
    _get_intent_rules.cache_clear()


def classify_task_intent(text: str) -> str:
    normalized = _normalize_classifier_text(text)
    if not normalized:
        return INTENT_UNKNOWN

    for rule in _get_intent_rules():
        for pattern in rule.patterns:
            if pattern.search(normalized):
                return rule.name

    return INTENT_UNKNOWN
