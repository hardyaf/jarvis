from app.tools.lists import service


def test_list_name_candidates_include_suffix_variant():
    candidates = service._list_name_candidates("to-do")
    assert candidates == ["to-do", "to-do list"]


def test_list_name_candidates_strip_suffix_variant():
    candidates = service._list_name_candidates("to-do list")
    assert candidates == ["to-do list", "to-do"]


def test_normalize_item_text_collapses_whitespace():
    assert service._normalize_item_text("  finish   taxes  ") == "finish taxes"
