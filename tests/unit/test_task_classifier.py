from pathlib import Path

import pytest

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
    classify_task_intent,
    clear_task_intent_cache,
)


FIXTURES = Path("tests/fixtures/permissions")


@pytest.fixture(autouse=True)
def clear_intent_cache_between_tests():
    clear_task_intent_cache()
    yield
    clear_task_intent_cache()


def test_classify_calendar_add_event():
    assert (
        classify_task_intent("Jarvis add a calendar event on Tuesday on Alex's calendar")
        == INTENT_CALENDAR_ADD_EVENT
    )
    assert (
        classify_task_intent("schedule an event on Alex's calendar for tomorrow")
        == INTENT_CALENDAR_ADD_EVENT
    )


def test_classify_calendar_view():
    assert classify_task_intent("show me Alex calendar") == INTENT_CALENDAR_VIEW


def test_classify_list_commands():
    assert classify_task_intent("add milk to groceries") == INTENT_LIST_ADD
    assert classify_task_intent("show groceries list") == INTENT_LIST_GET
    assert classify_task_intent("remove milk from groceries") == INTENT_LIST_REMOVE
    assert classify_task_intent("mark milk as done in groceries") == INTENT_LIST_MARK_COMPLETE
    assert classify_task_intent("undo milk in groceries") == INTENT_LIST_MARK_OPEN
    assert classify_task_intent("clear groceries list") == INTENT_LIST_CLEAR


def test_classifier_can_load_custom_yaml(monkeypatch):
    monkeypatch.setattr(
        settings,
        "intent_classifier_path",
        str(FIXTURES / "task_intents_custom.yaml"),
    )
    clear_task_intent_cache()

    assert classify_task_intent("stash apples in groceries") == INTENT_LIST_ADD
    assert classify_task_intent("book meeting on calendar") == INTENT_CALENDAR_ADD_EVENT
