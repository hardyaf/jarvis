from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import settings
from app.core.task_classifier import (
    INTENT_CALENDAR_ADD_EVENT,
    INTENT_CALENDAR_VIEW,
    INTENT_LIST_ADD,
    INTENT_LIST_CLEAR,
    INTENT_LIST_GET,
    INTENT_LIST_MARK_COMPLETE,
    INTENT_LIST_MARK_OPEN,
    INTENT_LIST_REMOVE,
    INTENT_UNKNOWN,
)


CATEGORY_UNKNOWN = "unknown"
CATEGORY_LIST = "list"
CATEGORY_CALENDAR = "calendar"


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _IntentRule:
    name: str
    priority: int
    patterns: tuple[re.Pattern[str], ...]


@dataclass(frozen=True)
class _CategoryRule:
    name: str
    priority: int
    patterns: tuple[re.Pattern[str], ...]
    intents: tuple[_IntentRule, ...]


def _default_function_config() -> dict:
    return {
        "version": 1,
        "categories": [
            {
                "name": CATEGORY_CALENDAR,
                "priority": 100,
                "patterns": [
                    r"\bcal(?:e|a)ndar\b",
                    r"\b(my day|schedule|appointment|meeting)\b",
                ],
                "intents": [
                    {
                        "name": INTENT_CALENDAR_ADD_EVENT,
                        "priority": 100,
                        "patterns": [
                            r"\b(add|create|make|schedule)\b.*\bcal(?:e|a)ndar\s+event\b",
                            r"\b(add|create|make|schedule)\b.*\b(event|meeting|appointment)\b.*\bcal(?:e|a)ndar\b",
                        ],
                    },
                    {
                        "name": INTENT_CALENDAR_VIEW,
                        "priority": 90,
                        "patterns": [
                            r"\b(my day)\b",
                            r"\b(view|show|get|display)\b.*\bcal(?:e|a)ndar\b",
                        ],
                    },
                ],
            },
            {
                "name": CATEGORY_LIST,
                "priority": 90,
                "patterns": [
                    r"\blist\b",
                    r"\b(groceries|shopping|todo|to-do|tasks?)\b",
                    r"\b(add|put|show|get|view|display|remove|delete|drop|mark|complete|done|undo|reopen|clear|empty)\b",
                ],
                "intents": [
                    {
                        "name": INTENT_LIST_ADD,
                        "priority": 100,
                        "patterns": [
                            r"\b(add|put)\b.*\b(to|on|onto|into|in)\b",
                            r"^add\b",
                        ],
                    },
                    {
                        "name": INTENT_LIST_GET,
                        "priority": 90,
                        "patterns": [
                            r"^(show|get|display)\b.*\blist\b",
                            r"^(show|get|display)\b",
                        ],
                    },
                    {
                        "name": INTENT_LIST_REMOVE,
                        "priority": 95,
                        "patterns": [
                            r"\b(remove|delete|drop)\b.*\b(from|off)\b",
                            r"^(remove|delete)\b",
                        ],
                    },
                    {
                        "name": INTENT_LIST_MARK_COMPLETE,
                        "priority": 94,
                        "patterns": [
                            r"\bmark\b.*\b(done|complete|completed)\b",
                            r"\bmark\b.*\bas\s+(done|complete|completed)\b",
                        ],
                    },
                    {
                        "name": INTENT_LIST_MARK_OPEN,
                        "priority": 93,
                        "patterns": [
                            r"\bmark\b.*\b(open|incomplete)\b",
                            r"^(undo|reopen)\b",
                        ],
                    },
                    {
                        "name": INTENT_LIST_CLEAR,
                        "priority": 92,
                        "patterns": [
                            r"^(clear|empty)\b.*\b(groceries|shopping|todo|to-do|tasks?|list)\b",
                            r"^(clear|empty)\b.*\b(from|in)\b",
                        ],
                    },
                ],
            },
        ],
    }


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _load_function_json(path: str) -> dict | None:
    config_path = Path(path)
    if not config_path.exists():
        return None

    try:
        raw = config_path.read_text(encoding="utf-8").strip()
    except Exception as exc:
        logger.warning("Failed reading function intent JSON '%s': %s", path, exc)
        return None

    if not raw:
        return None

    try:
        loaded = json.loads(raw)
    except Exception as exc:
        logger.warning("Failed parsing function intent JSON '%s': %s", path, exc)
        return None

    if not isinstance(loaded, dict):
        logger.warning("Function intent JSON '%s' must be a mapping.", path)
        return None

    categories = loaded.get("categories")
    if not isinstance(categories, list):
        logger.warning("Function intent JSON '%s' missing 'categories' list.", path)
        return None

    return loaded


def _compile_patterns(raw_patterns) -> tuple[re.Pattern[str], ...]:
    if not isinstance(raw_patterns, list):
        return tuple()
    patterns: list[re.Pattern[str]] = []
    for raw_pattern in raw_patterns:
        if not isinstance(raw_pattern, str) or not raw_pattern.strip():
            continue
        try:
            patterns.append(re.compile(raw_pattern, flags=re.IGNORECASE))
        except re.error as exc:
            logger.warning("Invalid function-intent regex pattern '%s': %s", raw_pattern, exc)
    return tuple(patterns)


def _compile_intents(raw_intents) -> tuple[_IntentRule, ...]:
    if not isinstance(raw_intents, list):
        return tuple()
    intents: list[_IntentRule] = []
    for payload in raw_intents:
        if not isinstance(payload, dict):
            continue
        name = str(payload.get("name") or "").strip()
        if not name:
            continue
        patterns = _compile_patterns(payload.get("patterns", []))
        if not patterns:
            continue
        try:
            priority = int(payload.get("priority", 0))
        except (TypeError, ValueError):
            priority = 0
        intents.append(_IntentRule(name=name, priority=priority, patterns=patterns))
    intents.sort(key=lambda item: item.priority, reverse=True)
    return tuple(intents)


def _compile_categories(config: dict) -> tuple[_CategoryRule, ...]:
    raw_categories = config.get("categories", [])
    if not isinstance(raw_categories, list):
        return tuple()

    categories: list[_CategoryRule] = []
    for payload in raw_categories:
        if not isinstance(payload, dict):
            continue
        name = str(payload.get("name") or "").strip()
        if not name:
            continue
        patterns = _compile_patterns(payload.get("patterns", []))
        intents = _compile_intents(payload.get("intents", []))
        if not patterns:
            continue
        try:
            priority = int(payload.get("priority", 0))
        except (TypeError, ValueError):
            priority = 0
        categories.append(
            _CategoryRule(
                name=name,
                priority=priority,
                patterns=patterns,
                intents=intents,
            )
        )
    categories.sort(key=lambda item: item.priority, reverse=True)
    return tuple(categories)


@lru_cache(maxsize=1)
def _get_category_rules() -> tuple[_CategoryRule, ...]:
    loaded = _load_function_json(settings.function_intents_path)
    if loaded is None:
        loaded = _default_function_config()
    compiled = _compile_categories(loaded)
    if compiled:
        return compiled
    return _compile_categories(_default_function_config())


def clear_function_intent_cache() -> None:
    _get_category_rules.cache_clear()


def classify_function_category_and_intent(text: str) -> tuple[str, str]:
    normalized = _normalize_text(text)
    if not normalized:
        return CATEGORY_UNKNOWN, INTENT_UNKNOWN

    for category_rule in _get_category_rules():
        for category_pattern in category_rule.patterns:
            if not category_pattern.search(normalized):
                continue
            for intent_rule in category_rule.intents:
                for intent_pattern in intent_rule.patterns:
                    if intent_pattern.search(normalized):
                        return category_rule.name, intent_rule.name
            return category_rule.name, INTENT_UNKNOWN

    return CATEGORY_UNKNOWN, INTENT_UNKNOWN
