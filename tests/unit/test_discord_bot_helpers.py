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


def test_cancel_command_detection():
    assert _is_cancel_command("cancel")
    assert _is_cancel_command("Never mind")
    assert not _is_cancel_command("show groceries")


def test_new_command_detection():
    assert _looks_like_new_command("show groceries")
    assert _looks_like_new_command("add calendar event title: test")
    assert not _looks_like_new_command("invite alex@example.com")
