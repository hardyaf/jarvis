from app.services.discord.bot import (
    _extract_command_text,
    _format_router_result,
    _is_cancel_command,
    _looks_like_new_command,
)


def test_extract_command_text_with_prefix():
    assert _extract_command_text("!show groceries", "!", allow_unprefixed=False) == "show groceries"


def test_extract_command_text_with_unprefixed_channel_mode():
    assert (
        _extract_command_text("show groceries", "!", allow_unprefixed=True) == "show groceries"
    )


def test_extract_command_text_ignores_unprefixed_when_disabled():
    assert _extract_command_text("show groceries", "!", allow_unprefixed=False) is None


def test_format_router_result_needs_input():
    routed = {
        "tool": "calendar.add_calendar_event",
        "result": {
            "status": "needs_input",
            "message": "I need more detail.",
            "question": "When should it start?",
        },
    }
    response = _format_router_result("add calendar event", routed, "!", allow_unprefixed=False)
    assert "I need more detail." in response
    assert "When should it start?" in response


def test_format_router_result_list_batch_add():
    routed = {
        "tool": "lists.add_list_items_batch",
        "result": {
            "status": "ok",
            "list_name": "to-do",
            "count": 3,
            "items": ["finish taxes", "POA late fee", "quest diagnostics"],
        },
    }
    response = _format_router_result(
        "make a to-do list with items",
        routed,
        "!",
        allow_unprefixed=True,
    )
    assert "Added 3 item(s) to **to-do**." in response
    assert "finish taxes" in response


def test_format_router_result_list_remove():
    routed = {
        "tool": "lists.remove_list_item",
        "result": {
            "status": "ok",
            "list_name": "to-do",
            "item_text": "finish taxes",
            "removed_count": 1,
        },
    }
    response = _format_router_result(
        "remove finish taxes from to-do",
        routed,
        "!",
        allow_unprefixed=True,
    )
    assert "Removed `finish taxes` from **to-do** (1 item(s))." in response


def test_format_router_result_list_mark_done():
    routed = {
        "tool": "lists.mark_list_item_complete",
        "result": {
            "status": "ok",
            "list_name": "to-do",
            "item_text": "finish taxes",
            "matched_count": 1,
            "updated_count": 1,
        },
    }
    response = _format_router_result(
        "mark finish taxes as done in to-do",
        routed,
        "!",
        allow_unprefixed=True,
    )
    assert "Marked `finish taxes` as done in **to-do** (1 item(s))." in response


def test_format_router_result_list_clear():
    routed = {
        "tool": "lists.clear_list_items",
        "result": {
            "status": "ok",
            "list_name": "to-do",
            "removed_count": 2,
            "filter_status": "done",
        },
    }
    response = _format_router_result(
        "clear done items from to-do",
        routed,
        "!",
        allow_unprefixed=True,
    )
    assert "Cleared 2 done item(s) from **to-do**." in response


def test_format_router_result_list_delete():
    routed = {
        "tool": "lists.delete_list",
        "result": {
            "status": "ok",
            "list_name": "to-do",
            "removed_item_count": 3,
            "deleted_list": True,
        },
    }
    response = _format_router_result(
        "delete list to-do",
        routed,
        "!",
        allow_unprefixed=True,
    )
    assert "Deleted **to-do** and removed 3 item(s)." in response


def test_cancel_command_detection():
    assert _is_cancel_command("cancel")
    assert _is_cancel_command("Never mind")
    assert not _is_cancel_command("show groceries")


def test_new_command_detection():
    assert _looks_like_new_command("show groceries")
    assert _looks_like_new_command("add calendar event title: test")
    assert _looks_like_new_command("remove milk from groceries")
    assert _looks_like_new_command("delete list to-do")
    assert _looks_like_new_command("mark milk as done in groceries")
    assert _looks_like_new_command("clear groceries")
    assert not _looks_like_new_command("invite alex@example.com")
