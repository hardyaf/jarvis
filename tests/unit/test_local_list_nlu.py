from app.services.nlu.local_list_nlu import _normalize_nlu_output


def test_normalize_list_nlu_output_with_items_list():
    data = _normalize_nlu_output(
        {
            "intent": "list_add",
            "list_name": "to-do",
            "items": ["finish taxes", "  ", "quest diagnostics"],
        }
    )
    assert data["intent"] == "list_add"
    assert data["list_name"] == "to-do"
    assert data["items"] == ["finish taxes", "quest diagnostics"]


def test_normalize_list_nlu_output_with_string_items():
    data = _normalize_nlu_output(
        {
            "intent": "list_add",
            "list_name": "to-do",
            "items": "finish taxes\nPOA late fee;quest diagnostics",
        }
    )
    assert data["items"] == ["finish taxes", "POA late fee", "quest diagnostics"]


def test_normalize_list_nlu_output_ignores_stringified_array_item_text_duplicate():
    data = _normalize_nlu_output(
        {
            "intent": "list_add",
            "list_name": "to-do",
            "item_text": "['finish taxes', 'POA late fee', 'quest diagnostics']",
            "items": ["finish taxes", "POA late fee", "quest diagnostics"],
        }
    )
    assert data["items"] == ["finish taxes", "POA late fee", "quest diagnostics"]
    assert "item_text" not in data


def test_normalize_list_nlu_output_list_remove_intent():
    data = _normalize_nlu_output(
        {
            "intent": "list_remove",
            "list_name": "to-do",
            "item_text": "finish taxes",
        }
    )
    assert data["intent"] == "list_remove"
    assert data["list_name"] == "to-do"
    assert data["item_text"] == "finish taxes"


def test_normalize_list_nlu_output_list_mark_complete_intent():
    data = _normalize_nlu_output(
        {
            "intent": "list_mark_complete",
            "list_name": "to-do",
            "item_text": "finish taxes",
        }
    )
    assert data["intent"] == "list_mark_complete"
    assert data["list_name"] == "to-do"
    assert data["item_text"] == "finish taxes"


def test_normalize_list_nlu_output_list_clear_intent():
    data = _normalize_nlu_output(
        {
            "intent": "list_clear",
            "list_name": "to-do",
        }
    )
    assert data["intent"] == "list_clear"
    assert data["list_name"] == "to-do"
