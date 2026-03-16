from pathlib import Path

import pytest

from app.config import settings
from app.core.function_intent_classifier import (
    CATEGORY_CALENDAR,
    CATEGORY_LIST,
    classify_function_category_and_intent,
    clear_function_intent_cache,
)
from app.core.task_classifier import (
    INTENT_CALENDAR_VIEW,
    INTENT_LIST_ADD,
    INTENT_LIST_MARK_COMPLETE,
    INTENT_LIST_REMOVE,
)


FIXTURES = Path("tests/fixtures/permissions")


@pytest.fixture(autouse=True)
def clear_cache_between_tests():
    clear_function_intent_cache()
    yield
    clear_function_intent_cache()


def test_classify_calendar_view_from_default_json():
    category, intent = classify_function_category_and_intent(
        "display alex calendar for the week"
    )
    assert category == CATEGORY_CALENDAR
    assert intent == INTENT_CALENDAR_VIEW


def test_classify_list_add_from_default_json():
    category, intent = classify_function_category_and_intent("add milk to groceries")
    assert category == CATEGORY_LIST
    assert intent == INTENT_LIST_ADD


def test_classify_list_remove_from_default_json():
    category, intent = classify_function_category_and_intent("remove milk from groceries")
    assert category == CATEGORY_LIST
    assert intent == INTENT_LIST_REMOVE


def test_classify_list_mark_complete_from_default_json():
    category, intent = classify_function_category_and_intent("mark milk as done in groceries")
    assert category == CATEGORY_LIST
    assert intent == INTENT_LIST_MARK_COMPLETE


def test_classifier_uses_default_when_json_missing(monkeypatch):
    monkeypatch.setattr(settings, "function_intents_path", str(FIXTURES / "missing_functions.json"))
    clear_function_intent_cache()

    category, intent = classify_function_category_and_intent("show me my calendar")
    assert category == CATEGORY_CALENDAR
    assert intent == INTENT_CALENDAR_VIEW
