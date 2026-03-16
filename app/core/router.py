import re

from app.core.function_intent_classifier import (
    classify_function_category_and_intent,
)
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
    classify_task_intent,
)
from app.schemas.api import AskRequest
from app.services.nlu.local_intent_nlu import infer_family_intent_via_local_nlu
from app.services.nlu.local_calendar_nlu import extract_calendar_fields_via_local_nlu
from app.services.nlu.local_list_nlu import extract_list_fields_via_local_nlu
from app.tools.lists.service import (
    add_list_item,
    clear_list_items,
    delete_list,
    get_list_items,
    mark_list_item_complete,
    mark_list_item_open,
    remove_list_item,
)
from app.tools.calendar.service import add_calendar_event, get_calendar_summary, get_calendar_view
from app.tools.recipes.service import find_recipes_by_ingredients


def _normalize_spoken_command(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text.strip())
    if not normalized:
        return ""

    normalized = re.sub(r"[.!?]+$", "", normalized).strip()

    changed = True
    while changed and normalized:
        before = normalized
        normalized = re.sub(
            r"^(?:hey\s+)?jarvis[,:]?\s*",
            "",
            normalized,
            flags=re.IGNORECASE,
        ).strip()
        normalized = re.sub(r"^(?:please\s+)+", "", normalized, flags=re.IGNORECASE).strip()
        normalized = re.sub(
            r"^(?:can|could|would)\s+you\s+",
            "",
            normalized,
            flags=re.IGNORECASE,
        ).strip()
        normalized = re.sub(r"^do\s+", "", normalized, flags=re.IGNORECASE).strip()
        changed = normalized != before

    normalized = re.sub(r"\s+please$", "", normalized, flags=re.IGNORECASE).strip()
    normalized = re.sub(r"\s+", " ", normalized).strip()

    def _extract_calendar_person_and_details(raw_tail: str) -> tuple[str | None, str]:
        tail = re.sub(r"\s+", " ", raw_tail.strip())
        if not tail:
            return None, ""

        matches = list(
            re.finditer(
                r"(?:on|to|in|for)\s+(?:the\s+)?(.+?)\s+cal(?:e|a)ndar",
                tail,
                flags=re.IGNORECASE,
            )
        )
        if not matches:
            return None, tail

        match = matches[-1]
        person_name = match.group(1).strip()
        details = f"{tail[:match.start()]} {tail[match.end():]}".strip()
        details = re.sub(r"\s+", " ", details).strip(" ;,")
        moved_lead_details = False

        nested_match = re.match(
            r"^(.*?)(?:\b(?:on|to|in|for)\b)\s+(.+)$",
            person_name,
            flags=re.IGNORECASE,
        )
        if nested_match:
            lead_details = nested_match.group(1).strip(" ;,")
            nested_person = nested_match.group(2).strip(" ;,")
            if nested_person:
                person_name = nested_person
                if lead_details:
                    moved_lead_details = True
                    details = f"{lead_details} {details}".strip()
                    details = re.sub(r"\s+", " ", details).strip(" ;,")
        if not moved_lead_details:
            details = re.sub(r"^(?:on|to|in|for)\s+", "", details, flags=re.IGNORECASE).strip()
        return person_name or None, details

    calendar_event_alias = re.match(
        r"^(?:add|create|make|schedule)\s+(?:an?\s+)?cal(?:e|a)ndar\s+event\b(.*)$",
        normalized,
        flags=re.IGNORECASE,
    )
    if calendar_event_alias:
        tail = calendar_event_alias.group(1).strip()
        person_name, details = _extract_calendar_person_and_details(tail)
        if person_name and details:
            return f"add calendar event person: {person_name}; {details}"
        if person_name:
            return f"add calendar event person: {person_name}"
        if tail:
            return f"add calendar event {tail}"
        return "add calendar event"

    event_on_calendar_alias = re.match(
        r"^(?:add|create|make|schedule)\s+(?:an?\s+)?event\b(.*)$",
        normalized,
        flags=re.IGNORECASE,
    )
    if event_on_calendar_alias and "cal" in normalized.lower():
        tail = event_on_calendar_alias.group(1).strip()
        person_name, details = _extract_calendar_person_and_details(tail)
        if person_name and details:
            return f"add calendar event person: {person_name}; {details}"
        if person_name:
            return f"add calendar event person: {person_name}"
        if tail:
            return f"add calendar event {tail}"
        return "add calendar event"

    add_to_list_alias = re.match(
        r"^(?:add|put)\s+(.+?)\s+(?:to|on|onto|into|in)\s+(?:my\s+)?(.+?)(?:\s+list)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if add_to_list_alias:
        item_text = add_to_list_alias.group(1).strip()
        list_name = add_to_list_alias.group(2).strip()
        if item_text and list_name:
            return f"add {item_text} to {list_name}"

    whats_on_list_alias = re.match(
        r"^what(?:'s| is)\s+on\s+(?:my\s+)?(.+?)(?:\s+list)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if whats_on_list_alias:
        list_name = whats_on_list_alias.group(1).strip()
        if list_name:
            return f"show {list_name}"

    show_alias = re.match(
        r"^(?:show|get|view|display)\s+(?:me\s+)?(?:my\s+)?(?:list\s+)?(.+?)(?:\s+list)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if show_alias:
        target = show_alias.group(1).strip()
        if target:
            if "calendar" in target.lower():
                calendar_for = re.match(
                    r"^(?:the\s+)?cal(?:e|a)ndar\s+for\s+(.+)$",
                    target,
                    flags=re.IGNORECASE,
                )
                if calendar_for:
                    person_name = calendar_for.group(1).strip()
                    if person_name:
                        return f"view {person_name} calendar"
                return f"view {target}"
            return f"show {target}"

    return normalized


def _coerce_calendar_add_command(text: str) -> str:
    normalized = text.strip()
    if not normalized:
        return "add calendar event"

    if re.match(r"^add\s+cal(?:e|a)ndar\s+event\b", normalized, flags=re.IGNORECASE):
        return normalized

    event_phrase = re.match(
        r"^(?:add|create|make|schedule)\s+(?:an?\s+)?event\b\s*(.*)$",
        normalized,
        flags=re.IGNORECASE,
    )
    if event_phrase:
        tail = event_phrase.group(1).strip()
        if tail:
            return f"add calendar event {tail}"
        return "add calendar event"

    calendar_event_phrase = re.match(
        r"^(?:add|create|make|schedule)\s+(?:an?\s+)?cal(?:e|a)ndar\s+event\b\s*(.*)$",
        normalized,
        flags=re.IGNORECASE,
    )
    if calendar_event_phrase:
        tail = calendar_event_phrase.group(1).strip()
        if tail:
            return f"add calendar event {tail}"
        return "add calendar event"

    return f"add calendar event {normalized}"


def _needs_input(message: str, question: str, missing_fields: list[str] | None = None) -> dict:
    return {
        "status": "needs_input",
        "message": message,
        "question": question,
        "missing_fields": missing_fields or [],
    }


def _list_needs_input(
    pending_action: str,
    message: str,
    question: str,
    missing_fields: list[str] | None = None,
    collected: dict | None = None,
) -> dict:
    response = _needs_input(message, question, missing_fields)
    response["pending_action"] = pending_action
    response["collected"] = collected or {}
    return response


def _family_disambiguation_response(original_text: str, attempts: int = 1) -> dict:
    response = _needs_input(
        "I can help with list or calendar commands, but I need one quick clarification.",
        "Should I treat this as a `list` request or a `calendar` request?",
        ["category"],
    )
    response["pending_action"] = "intent.disambiguation"
    response["collected"] = {
        "original_text": original_text,
        "attempts": attempts,
    }
    return response


def _looks_like_family_command(text: str) -> bool:
    normalized = text.strip().lower()
    if not normalized:
        return False
    return bool(
        re.search(
            r"\b(list|cal(?:e|a)ndar|groceries|shopping|todo|to-do|my day|"
            r"add|put|show|get|view|display|remove|delete|drop|"
            r"mark|complete|completed|done|undo|reopen|clear|empty|"
            r"schedule|event|appointment|meeting)\b",
            normalized,
        )
    )


def _normalize_list_items(raw_items) -> list[str]:
    if isinstance(raw_items, list):
        return [str(item).strip() for item in raw_items if str(item).strip()]
    if isinstance(raw_items, str):
        return [piece.strip() for piece in re.split(r"\n|,|;", raw_items) if piece.strip()]
    return []


def _try_list_qwen_fallback(raw_text: str, normalized_text: str, task_intent: str) -> dict | None:
    nlu_data = extract_list_fields_via_local_nlu(
        raw_text,
        context={
            "stage": "list.command_fallback",
            "task_intent": task_intent,
            "normalized_text": normalized_text,
        },
    )
    if not isinstance(nlu_data, dict):
        return None

    inferred_intent = str(nlu_data.get("intent") or "").strip().lower()
    list_name = _clean_text(nlu_data.get("list_name"))
    items = _normalize_list_items(nlu_data.get("items"))
    single_item = _clean_text(nlu_data.get("item_text"))
    if single_item:
        items.append(single_item)

    # Dedupe while preserving order.
    deduped_items: list[str] = []
    seen_items: set[str] = set()
    for item in items:
        key = item.lower()
        if key in seen_items:
            continue
        seen_items.add(key)
        deduped_items.append(item)
    items = deduped_items

    if inferred_intent == INTENT_LIST_GET:
        if not list_name:
            return {
                "route": "direct_tool",
                "tool": "lists.get_list_items",
                "result": _list_needs_input(
                    "lists.get_list_items",
                    "I can show a list, but I need the list name.",
                    "Which list do you want to see?",
                    ["list_name"],
                ),
            }
        return {
            "route": "direct_tool",
            "tool": "lists.get_list_items",
            "result": get_list_items(list_name),
        }

    if inferred_intent == INTENT_LIST_ADD:
        if not list_name and items:
            return {
                "route": "direct_tool",
                "tool": "lists.add_list_item",
                "result": _list_needs_input(
                    "lists.add_list_items_batch",
                    "I can add those items, but I still need the list name.",
                    "Which list should I add them to?",
                    ["list_name"],
                    {"items": items},
                ),
            }
        if list_name and not items:
            return {
                "route": "direct_tool",
                "tool": "lists.add_list_item",
                "result": _list_needs_input(
                    "lists.add_list_item",
                    "I can add to that list, but I still need the item text.",
                    f"What should I add to `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        if list_name and items:
            added = [add_list_item(list_name, item_text) for item_text in items]
            return {
                "route": "direct_tool",
                "tool": "lists.add_list_items_batch",
                "result": {
                    "status": "ok",
                    "list_name": list_name,
                    "count": len(added),
                    "items": [entry.get("item_text") for entry in added],
                },
            }

    if inferred_intent == INTENT_LIST_REMOVE:
        item_to_remove = items[0] if items else single_item
        if not list_name and item_to_remove:
            return {
                "route": "direct_tool",
                "tool": "lists.remove_list_item",
                "result": _list_needs_input(
                    "lists.remove_list_item",
                    "I can remove that item, but I still need the list name.",
                    "Which list should I remove it from?",
                    ["list_name"],
                    {"item": item_to_remove},
                ),
            }
        if list_name and not item_to_remove:
            return {
                "route": "direct_tool",
                "tool": "lists.remove_list_item",
                "result": _list_needs_input(
                    "lists.remove_list_item",
                    "I can remove from that list, but I still need the item text.",
                    f"What should I remove from `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        if list_name and item_to_remove:
            return {
                "route": "direct_tool",
                "tool": "lists.remove_list_item",
                "result": remove_list_item(list_name, item_to_remove),
            }

    if inferred_intent == INTENT_LIST_MARK_COMPLETE:
        item_to_mark = items[0] if items else single_item
        if not list_name and item_to_mark:
            return {
                "route": "direct_tool",
                "tool": "lists.mark_list_item_complete",
                "result": _list_needs_input(
                    "lists.mark_list_item_complete",
                    "I can mark that item as done, but I still need the list name.",
                    "Which list is it in?",
                    ["list_name"],
                    {"item": item_to_mark},
                ),
            }
        if list_name and not item_to_mark:
            return {
                "route": "direct_tool",
                "tool": "lists.mark_list_item_complete",
                "result": _list_needs_input(
                    "lists.mark_list_item_complete",
                    "I can mark an item as done, but I still need the item text.",
                    f"What should I mark as done in `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        if list_name and item_to_mark:
            return {
                "route": "direct_tool",
                "tool": "lists.mark_list_item_complete",
                "result": mark_list_item_complete(list_name, item_to_mark),
            }

    if inferred_intent == INTENT_LIST_MARK_OPEN:
        item_to_mark = items[0] if items else single_item
        if not list_name and item_to_mark:
            return {
                "route": "direct_tool",
                "tool": "lists.mark_list_item_open",
                "result": _list_needs_input(
                    "lists.mark_list_item_open",
                    "I can mark that item as open, but I still need the list name.",
                    "Which list is it in?",
                    ["list_name"],
                    {"item": item_to_mark},
                ),
            }
        if list_name and not item_to_mark:
            return {
                "route": "direct_tool",
                "tool": "lists.mark_list_item_open",
                "result": _list_needs_input(
                    "lists.mark_list_item_open",
                    "I can mark an item as open, but I still need the item text.",
                    f"What should I reopen in `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        if list_name and item_to_mark:
            return {
                "route": "direct_tool",
                "tool": "lists.mark_list_item_open",
                "result": mark_list_item_open(list_name, item_to_mark),
            }

    if inferred_intent == INTENT_LIST_CLEAR:
        if not list_name:
            return {
                "route": "direct_tool",
                "tool": "lists.clear_list_items",
                "result": _list_needs_input(
                    "lists.clear_list_items",
                    "I can clear a list, but I still need the list name.",
                    "Which list should I clear?",
                    ["list_name"],
                ),
            }
        return {
            "route": "direct_tool",
            "tool": "lists.clear_list_items",
            "result": clear_list_items(list_name),
        }

    if inferred_intent == "list_delete":
        if not list_name:
            return {
                "route": "direct_tool",
                "tool": "lists.delete_list",
                "result": _list_needs_input(
                    "lists.delete_list",
                    "I can delete a list, but I still need the list name.",
                    "Which list should I delete?",
                    ["list_name"],
                ),
            }
        return {
            "route": "direct_tool",
            "tool": "lists.delete_list",
            "result": delete_list(list_name),
        }

    return None


def _calendar_required_fields() -> list[str]:
    return ["title", "subject", "invitees", "start_at", "person_name"]


def _calendar_missing_response(data: dict) -> dict:
    missing_fields = [
        field for field in _calendar_required_fields() if not _calendar_has_value(field, data.get(field))
    ]
    prompts = {
        "title": "What should the event title be?",
        "subject": "What should I put in the event description/subject?",
        "invitees": "Who should be invited? (comma-separated emails or names)",
        "start_at": "When should it start? (for example `2026-03-17 7pm`)",
        "person_name": "Which calendar should I add it to? (for example `Alex` or `Natasha`)",
    }
    question = " ".join(prompts[field] for field in missing_fields if field in prompts)
    response = _needs_input(
        "I can create that calendar event, but I still need a few details.",
        question,
        missing_fields,
    )
    response["pending_action"] = "calendar.add_calendar_event"
    response["collected"] = {
        "title": data.get("title"),
        "subject": data.get("subject"),
        "invitees": list(data.get("invitees", [])) if isinstance(data.get("invitees"), list) else [],
        "start_at": data.get("start_at"),
        "end_at": data.get("end_at"),
        "person_name": data.get("person_name"),
    }
    return response


def _calendar_has_value(field: str, value) -> bool:
    if field == "invitees":
        return isinstance(value, list) and len([x for x in value if str(x).strip()]) > 0
    return bool(str(value).strip()) if value is not None else False


def _normalize_calendar_data(data: dict) -> dict:
    normalized = {
        "title": _clean_text(data.get("title")),
        "subject": _clean_text(data.get("subject")),
        "start_at": _clean_text(data.get("start_at")),
        "end_at": _clean_text(data.get("end_at")),
        "person_name": _clean_text(data.get("person_name")),
    }

    invitees_value = data.get("invitees")
    if isinstance(invitees_value, list):
        normalized["invitees"] = [str(x).strip() for x in invitees_value if str(x).strip()]
    elif isinstance(invitees_value, str):
        split_value = invitees_value.replace(" and ", ",")
        normalized["invitees"] = [x.strip() for x in split_value.split(",") if x.strip()]
    else:
        normalized["invitees"] = []

    return normalized


def _merge_calendar_data(base: dict, updates: dict) -> dict:
    merged = dict(base)
    if not updates:
        return merged

    for field in ("title", "subject", "start_at", "end_at", "person_name"):
        value = updates.get(field)
        if value:
            if field == "person_name":
                current = _clean_text(merged.get("person_name"))
                # Keep an already-solid person binding from deterministic parsing.
                if current and not _person_name_needs_semantic_resolution(current):
                    continue
            merged[field] = value

    if updates.get("invitees"):
        merged["invitees"] = updates["invitees"]

    return merged


def _clean_text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _extract_meridiem_response(text: str) -> str | None:
    lowered = text.strip().lower()
    has_am = bool(re.search(r"\b(a\.?m\.?|morning)\b", lowered))
    has_pm = bool(re.search(r"\b(p\.?m\.?|evening|night)\b", lowered))
    if has_am and not has_pm:
        return "am"
    if has_pm and not has_am:
        return "pm"
    return None


def _append_meridiem_to_time(raw_value: str, meridiem: str) -> str:
    value = raw_value.strip()
    if re.search(r"\b(a\.?m\.?|p\.?m\.?)\b", value, flags=re.IGNORECASE):
        return value
    return f"{value} {meridiem.lower()}"


def _looks_like_calendar_datetime_reply(text: str, field_name: str) -> bool:
    value = text.strip().lower()
    if not value:
        return False

    if field_name == "end_at":
        if re.search(
            r"\b(\d+(?:\.\d+)?)\s*(hours?|hrs?|hr|h|minutes?|mins?|min|m)\b",
            value,
        ):
            return True
        if re.search(r"\b(half an hour|half hour|quarter hour)\b", value):
            return True

    if re.search(
        r"\b(today|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|"
        r"saturday|sunday|week|noon|midnight|morning|afternoon|evening|night)\b",
        value,
    ):
        return True

    if re.search(
        r"\b\d{1,2}(?::\d{2})?\s*(a\.?\s*m\.?|p\.?\s*m\.?|am|pm)?\b",
        value,
    ):
        return True

    if re.search(r"\b\d{4}-\d{1,2}-\d{1,2}\b", value):
        return True

    if re.search(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\b", value):
        return True

    return False


def _extract_calendar_fields(text: str) -> dict:
    extracted: dict[str, str] = {}
    body = text.strip()
    if not body:
        return extracted

    # First pass: split clauses by ';' and commas.
    for segment in [part.strip() for part in re.split(r"\s*[;,]\s*", body) if part.strip()]:
        kv = re.match(
            r"^(title|subject|description|invitees?|invite|person|for|when|start(?:_at|\s+at)?|end(?:_at|\s+at)?|until)\s*:?(.+)$",
            segment,
            flags=re.IGNORECASE,
        )
        if not kv:
            continue
        raw_key = kv.group(1).strip().lower()
        value = kv.group(2).strip()
        key = _normalize_calendar_key(raw_key)
        if key and value:
            if key == "person_name":
                if raw_key in {"for"} and "person_name" in extracted:
                    continue
                if raw_key in {"for"} and _person_name_needs_semantic_resolution(value):
                    continue
            extracted[key] = value

    # Second pass: handle inline key:value sequences without separators.
    key_matches = list(
        re.finditer(
            r"(?i)\b(title|subject|description|invitees?|invite|person|for|when|start(?:_at|\s+at)?|end(?:_at|\s+at)?|until)\b\s*:?\s*",
            body,
        )
    )
    for idx, match in enumerate(key_matches):
        raw_key = match.group(1).strip().lower()
        key = _normalize_calendar_key(raw_key)
        if not key:
            continue
        if key == "person_name" and key in extracted:
            continue
        start = match.end()
        end = key_matches[idx + 1].start() if idx + 1 < len(key_matches) else len(body)
        value = body[start:end].strip(" ;,")
        if value:
            if key == "person_name":
                if raw_key in {"for"} and "person_name" in extracted:
                    continue
                if raw_key in {"for"} and _person_name_needs_semantic_resolution(value):
                    continue
            extracted[key] = value

    return extracted


def _normalize_calendar_key(raw_key: str) -> str | None:
    key = re.sub(r"\s+", " ", raw_key.strip().lower())
    if key in {"title"}:
        return "title"
    if key in {"subject", "description"}:
        return "subject"
    if key in {"invitee", "invitees", "invite"}:
        return "invitees"
    if key in {"person", "for"}:
        return "person_name"
    if key in {"start", "start_at", "start at", "when"}:
        return "start_at"
    if key in {"end", "end_at", "end at", "until"}:
        return "end_at"
    return None


def _person_name_needs_semantic_resolution(person_name: str | None) -> bool:
    value = _clean_text(person_name)
    if not value:
        return False

    lowered = value.lower()
    if "calendar" in lowered:
        return True

    if lowered in {"jarvis", "jarvis bot", "jarvis_bot", "assistant", "bot"}:
        return True

    if re.search(
        r"\b(today|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|"
        r"saturday|sunday|week|morning|afternoon|evening|night)\b",
        lowered,
    ):
        return True

    if re.search(r"\b\d{1,2}(:\d{2})?\s*(a\.?m\.?|p\.?m\.?)?\b", lowered):
        return True

    return False


def _parse_add_to_list_command(text: str) -> tuple[str, str] | None:
    match = re.match(r"^add\s+(.+?)\s+to\s+(.+)$", text.strip(), flags=re.IGNORECASE)
    if not match:
        return None

    item_text = match.group(1).strip()
    list_name = match.group(2).strip()
    if not item_text or not list_name:
        return None

    return item_text, list_name


def _clean_parsed_list_name(raw_name: str) -> str:
    cleaned = raw_name.strip().strip(" ,;")
    cleaned = re.sub(r"^(?:my)\s+", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"\s+list$", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def _parse_add_to_list_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if not re.match(r"^add\b", stripped, flags=re.IGNORECASE):
        return None
    if re.match(r"^add\s+cal(?:e|a)ndar\s+event\b", stripped, flags=re.IGNORECASE):
        return None

    body = re.sub(r"^add\b", "", stripped, flags=re.IGNORECASE).strip()
    if not body:
        return _list_needs_input(
            "lists.add_list_item",
            "I can add items to a list, but I need more detail.",
            "What item should I add, and which list should it go to?",
            ["item", "list_name"],
        )

    parts = re.split(r"\s+to\s+", body, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1:
        item_text = parts[0].strip()
        if not item_text:
            return _list_needs_input(
                "lists.add_list_item",
                "I can add items to a list, but I need more detail.",
                "What item should I add?",
                ["item"],
            )
        return _list_needs_input(
            "lists.add_list_item",
            "I can add that item, but I still need the list name.",
            f"Which list should I add `{item_text}` to?",
            ["list_name"],
            {"item": item_text},
        )

    item_text = parts[0].strip()
    list_name = _clean_parsed_list_name(parts[1])
    missing_fields: list[str] = []
    if not item_text:
        missing_fields.append("item")
    if not list_name:
        missing_fields.append("list_name")

    if missing_fields:
        if missing_fields == ["list_name"]:
            return _list_needs_input(
                "lists.add_list_item",
                "I can add that item, but I still need the list name.",
                f"Which list should I add `{item_text}` to?",
                missing_fields,
                {"item": item_text},
            )
        if missing_fields == ["item"]:
            return _list_needs_input(
                "lists.add_list_item",
                "I can add to that list, but I still need the item text.",
                f"What should I add to `{list_name}`?",
                missing_fields,
                {"list_name": list_name},
            )
        return _list_needs_input(
            "lists.add_list_item",
            "I can add items to a list, but I need more detail.",
            "What item should I add, and which list should it go to?",
            missing_fields,
            {"item": item_text, "list_name": list_name},
        )

    return None


def _parse_remove_from_list_command(text: str) -> tuple[str, str] | None:
    match = re.match(
        r"^(?:remove|delete)\s+(.+?)\s+(?:from|off)\s+(.+?)(?:\s+list)?$",
        text.strip(),
        flags=re.IGNORECASE,
    )
    if not match:
        return None

    item_text = match.group(1).strip()
    list_name = _clean_parsed_list_name(match.group(2))
    if not item_text or not list_name:
        return None

    return item_text, list_name


def _parse_remove_from_list_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if not re.match(r"^(?:remove|delete)\b", stripped, flags=re.IGNORECASE):
        return None

    body = re.sub(r"^(?:remove|delete)\b", "", stripped, flags=re.IGNORECASE).strip()
    if not body:
        return _list_needs_input(
            "lists.remove_list_item",
            "I can remove items from a list, but I need more detail.",
            "What item should I remove, and which list should I remove it from?",
            ["item", "list_name"],
        )

    parts = re.split(r"\s+(?:from|off)\s+", body, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1:
        item_text = parts[0].strip()
        if not item_text:
            return _list_needs_input(
                "lists.remove_list_item",
                "I can remove items from a list, but I need more detail.",
                "What item should I remove?",
                ["item"],
            )
        return _list_needs_input(
            "lists.remove_list_item",
            "I can remove that item, but I still need the list name.",
            f"Which list should I remove `{item_text}` from?",
            ["list_name"],
            {"item": item_text},
        )

    item_text = parts[0].strip()
    list_name = _clean_parsed_list_name(parts[1])
    missing_fields: list[str] = []
    if not item_text:
        missing_fields.append("item")
    if not list_name:
        missing_fields.append("list_name")

    if missing_fields:
        if missing_fields == ["list_name"]:
            return _list_needs_input(
                "lists.remove_list_item",
                "I can remove that item, but I still need the list name.",
                f"Which list should I remove `{item_text}` from?",
                missing_fields,
                {"item": item_text},
            )
        if missing_fields == ["item"]:
            return _list_needs_input(
                "lists.remove_list_item",
                "I can remove from that list, but I still need the item text.",
                f"What should I remove from `{list_name}`?",
                missing_fields,
                {"list_name": list_name},
            )
        return _list_needs_input(
            "lists.remove_list_item",
            "I can remove items from a list, but I need more detail.",
            "What item should I remove, and which list should I remove it from?",
            missing_fields,
            {"item": item_text, "list_name": list_name},
        )

    return None


def _parse_mark_complete_command(text: str) -> tuple[str, str] | None:
    stripped = text.strip()
    patterns = [
        r"^mark\s+(.+?)\s+(?:as\s+)?(?:complete|completed|done)\s+(?:in|on|for)\s+(.+?)(?:\s+list)?$",
    ]
    for pattern in patterns:
        match = re.match(pattern, stripped, flags=re.IGNORECASE)
        if not match:
            continue
        item_text = match.group(1).strip()
        list_name = _clean_parsed_list_name(match.group(2))
        if item_text and list_name:
            return item_text, list_name
    return None


def _parse_mark_complete_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if not re.match(r"^mark\b", stripped, flags=re.IGNORECASE):
        return None
    if not re.search(r"\b(complete|completed|done)\b", stripped, flags=re.IGNORECASE):
        return None

    body = re.sub(r"^mark\b", "", stripped, flags=re.IGNORECASE).strip()
    parts = re.split(r"\s+(?:in|on|for)\s+", body, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1:
        item_text = re.sub(
            r"\b(?:as\s+)?(?:complete|completed|done)\b",
            "",
            parts[0],
            flags=re.IGNORECASE,
        ).strip()
        if not item_text:
            return _list_needs_input(
                "lists.mark_list_item_complete",
                "I can mark an item as done, but I need more detail.",
                "What should I mark as done, and which list is it in?",
                ["item", "list_name"],
            )
        return _list_needs_input(
            "lists.mark_list_item_complete",
            "I can mark that item as done, but I still need the list name.",
            f"Which list is `{item_text}` in?",
            ["list_name"],
            {"item": item_text},
        )

    item_text = re.sub(
        r"\b(?:as\s+)?(?:complete|completed|done)\b",
        "",
        parts[0],
        flags=re.IGNORECASE,
    ).strip()
    list_name = _clean_parsed_list_name(parts[1])
    missing_fields: list[str] = []
    if not item_text:
        missing_fields.append("item")
    if not list_name:
        missing_fields.append("list_name")
    if not missing_fields:
        return None
    if missing_fields == ["list_name"]:
        return _list_needs_input(
            "lists.mark_list_item_complete",
            "I can mark that item as done, but I still need the list name.",
            f"Which list is `{item_text}` in?",
            missing_fields,
            {"item": item_text},
        )
    if missing_fields == ["item"]:
        return _list_needs_input(
            "lists.mark_list_item_complete",
            "I can mark an item as done, but I still need the item text.",
            f"What should I mark as done in `{list_name}`?",
            missing_fields,
            {"list_name": list_name},
        )
    return _list_needs_input(
        "lists.mark_list_item_complete",
        "I can mark items as done, but I need more detail.",
        "What should I mark as done, and which list is it in?",
        missing_fields,
        {"item": item_text, "list_name": list_name},
    )


def _parse_mark_open_command(text: str) -> tuple[str, str] | None:
    stripped = text.strip()
    patterns = [
        r"^mark\s+(.+?)\s+(?:as\s+)?(?:open|incomplete)\s+(?:in|on|for)\s+(.+?)(?:\s+list)?$",
        r"^(?:undo|reopen)\s+(.+?)\s+(?:in|on|for)\s+(.+?)(?:\s+list)?$",
    ]
    for pattern in patterns:
        match = re.match(pattern, stripped, flags=re.IGNORECASE)
        if not match:
            continue
        item_text = match.group(1).strip()
        list_name = _clean_parsed_list_name(match.group(2))
        if item_text and list_name:
            return item_text, list_name
    return None


def _parse_mark_open_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if not (
        re.match(r"^mark\b", stripped, flags=re.IGNORECASE)
        or re.match(r"^(undo|reopen)\b", stripped, flags=re.IGNORECASE)
    ):
        return None
    if not re.search(r"\b(open|incomplete|undo|reopen)\b", stripped, flags=re.IGNORECASE):
        return None

    body = re.sub(r"^(?:mark|undo|reopen)\b", "", stripped, flags=re.IGNORECASE).strip()
    parts = re.split(r"\s+(?:in|on|for)\s+", body, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1:
        item_text = re.sub(
            r"\b(?:as\s+)?(?:open|incomplete)\b",
            "",
            parts[0],
            flags=re.IGNORECASE,
        ).strip()
        if not item_text:
            return _list_needs_input(
                "lists.mark_list_item_open",
                "I can mark an item as open, but I need more detail.",
                "What should I reopen, and which list is it in?",
                ["item", "list_name"],
            )
        return _list_needs_input(
            "lists.mark_list_item_open",
            "I can mark that item as open, but I still need the list name.",
            f"Which list is `{item_text}` in?",
            ["list_name"],
            {"item": item_text},
        )

    item_text = re.sub(
        r"\b(?:as\s+)?(?:open|incomplete)\b",
        "",
        parts[0],
        flags=re.IGNORECASE,
    ).strip()
    list_name = parts[1].strip()
    missing_fields: list[str] = []
    if not item_text:
        missing_fields.append("item")
    if not list_name:
        missing_fields.append("list_name")
    if not missing_fields:
        return None
    if missing_fields == ["list_name"]:
        return _list_needs_input(
            "lists.mark_list_item_open",
            "I can mark that item as open, but I still need the list name.",
            f"Which list is `{item_text}` in?",
            missing_fields,
            {"item": item_text},
        )
    if missing_fields == ["item"]:
        return _list_needs_input(
            "lists.mark_list_item_open",
            "I can mark an item as open, but I still need the item text.",
            f"What should I reopen in `{list_name}`?",
            missing_fields,
            {"list_name": list_name},
        )
    return _list_needs_input(
        "lists.mark_list_item_open",
        "I can mark items as open, but I need more detail.",
        "What should I reopen, and which list is it in?",
        missing_fields,
        {"item": item_text, "list_name": list_name},
    )


def _parse_clear_list_command(text: str) -> tuple[str, str | None] | None:
    stripped = text.strip()

    completed_match = re.match(
        r"^(?:clear|empty)\s+(?:completed|done)\s+(?:items\s+)?(?:from|in)\s+(.+?)(?:\s+list)?$",
        stripped,
        flags=re.IGNORECASE,
    )
    if completed_match:
        list_name = _clean_parsed_list_name(completed_match.group(1))
        if list_name:
            return list_name, "done"

    open_match = re.match(
        r"^(?:clear|empty)\s+(?:open|incomplete)\s+(?:items\s+)?(?:from|in)\s+(.+?)(?:\s+list)?$",
        stripped,
        flags=re.IGNORECASE,
    )
    if open_match:
        list_name = _clean_parsed_list_name(open_match.group(1))
        if list_name:
            return list_name, "open"

    all_match = re.match(
        r"^(?:clear|empty)\s+(?:my\s+)?(?:list\s+)?(.+?)(?:\s+list)?$",
        stripped,
        flags=re.IGNORECASE,
    )
    if not all_match:
        return None

    list_name = _clean_parsed_list_name(all_match.group(1))
    if not list_name or list_name.lower() in {"list", "my"}:
        return None
    return list_name, None


def _parse_clear_list_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if not re.match(r"^(?:clear|empty)\b", stripped, flags=re.IGNORECASE):
        return None
    if re.match(r"^(?:clear|empty)\s*(?:list)?\s*$", stripped, flags=re.IGNORECASE):
        return _list_needs_input(
            "lists.clear_list_items",
            "I can clear a list, but I still need the list name.",
            "Which list should I clear?",
            ["list_name"],
        )
    return None


def _parse_delete_list_command(text: str) -> str | None:
    stripped = text.strip()
    patterns = [
        r"^(?:delete|remove|drop)\s+(?:my\s+)?(?:entire\s+|whole\s+)?list\s+(.+?)(?:\s+list)?$",
        r"^(?:delete|remove|drop)\s+(?:my\s+)?(.+?)\s+list$",
    ]
    for pattern in patterns:
        match = re.match(pattern, stripped, flags=re.IGNORECASE)
        if not match:
            continue
        candidate = match.group(1).strip()
        if re.search(r"\b(from|off)\b", candidate, flags=re.IGNORECASE):
            continue
        list_name = _clean_parsed_list_name(candidate)
        if list_name and list_name.lower() not in {"list", "my"}:
            return list_name
    return None


def _parse_delete_list_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if re.match(
        r"^(?:delete|remove|drop)\s+(?:my\s+)?(?:entire\s+|whole\s+)?list\s*$",
        stripped,
        flags=re.IGNORECASE,
    ):
        return _list_needs_input(
            "lists.delete_list",
            "I can delete a list, but I still need the list name.",
            "Which list should I delete?",
            ["list_name"],
        )
    return None


def _parse_show_list_command(text: str) -> str | None:
    match = re.match(
        r"^(?:show|get|display)\s+(?:list\s+)?(.+?)(?:\s+list)?$",
        text.strip(),
        flags=re.IGNORECASE,
    )
    if not match:
        return None

    list_name = match.group(1).strip()
    if not list_name:
        return None

    return list_name


def _parse_show_list_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if re.match(r"^(?:show|get|display)(?:\s+list)?\s*$", stripped, flags=re.IGNORECASE):
        return _list_needs_input(
            "lists.get_list_items",
            "I can show a list, but I need the list name.",
            "Which list do you want to see?",
            ["list_name"],
        )
    return None


def _normalize_calendar_window(raw_window: str) -> str:
    lowered = raw_window.strip().lower()
    if lowered in {"week", "weekly"}:
        return "weekly"
    if lowered in {"day", "daily"}:
        return "daily"
    return lowered


def _clean_calendar_view_person(raw_person: str | None) -> str | None:
    if raw_person is None:
        return None
    person_name = raw_person.strip()
    if not person_name:
        return None
    person_name = re.sub(r"\s+for\s+me$", "", person_name, flags=re.IGNORECASE).strip()
    person_name = person_name.strip(" ,;")
    return person_name or None


def _parse_calendar_view_command(text: str) -> tuple[str, str | None] | None:
    normalized = text.strip()

    # Pattern 1: view weekly calendar [for Alex]
    window_first = re.match(
        r"^(?:view|show|get|display)\s+(daily|day|weekly|week)\s+cal(?:e|a)ndar(?:\s+for\s+(.+?))?(?:\s+for\s+me)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if window_first:
        window = _normalize_calendar_window(window_first.group(1))
        person_name = _clean_calendar_view_person(window_first.group(2))
        return window, person_name

    # Pattern 2: view Alex daily calendar
    person_then_window = re.match(
        r"^(?:view|show|get|display)\s+(.+?)\s+(daily|day|weekly|week)\s+cal(?:e|a)ndar(?:\s+for\s+me)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if person_then_window:
        person_name = _clean_calendar_view_person(person_then_window.group(1))
        window = _normalize_calendar_window(person_then_window.group(2))
        return window, person_name

    # Pattern 3: view Alex calendar for the week
    person_calendar_for_window = re.match(
        r"^(?:view|show|get|display)\s+(.+?)\s+cal(?:e|a)ndar\s+for\s+(?:the\s+)?(daily|day|weekly|week)(?:\s+for\s+me)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if person_calendar_for_window:
        person_name = _clean_calendar_view_person(person_calendar_for_window.group(1))
        window = _normalize_calendar_window(person_calendar_for_window.group(2))
        return window, person_name

    # Pattern 4: view Alex calendar (defaults to weekly)
    person_only = re.match(
        r"^(?:view|show|get|display)\s+(.+?)\s+cal(?:e|a)ndar(?:\s+for\s+me)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if person_only:
        person_name = _clean_calendar_view_person(person_only.group(1))
        if not person_name:
            return None
        if person_name.lower() in {"daily", "weekly"}:
            return None
        return "weekly", person_name

    # Pattern 5: view calendar for Alex (defaults to weekly)
    calendar_for_person = re.match(
        r"^(?:view|show|get|display)\s+(?:the\s+)?cal(?:e|a)ndar\s+for\s+(.+?)(?:\s+for\s+me)?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if calendar_for_person:
        person_name = _clean_calendar_view_person(calendar_for_person.group(1))
        if person_name:
            return "weekly", person_name

    return None


def _parse_calendar_view_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if re.match(r"^(?:view|show|get|display)\s+cal(?:e|a)ndar$", stripped, flags=re.IGNORECASE):
        return _needs_input(
            "I can pull calendar data, but I need the view window.",
            "Do you want `daily` or `weekly` calendar? You can also add a person name.",
            ["window"],
        )
    return None


def _parse_add_calendar_event_command(
    text: str,
    default_person_name: str | None = None,
    nlu_source_text: str | None = None,
) -> dict | None:
    base = re.match(r"^add\s+cal(?:e|a)ndar\s+event\s+(.+)$", text.strip(), flags=re.IGNORECASE)
    if not base:
        return None

    body = base.group(1).strip()
    if body.lower().startswith("with "):
        body = body[5:].strip()

    parsed = _normalize_calendar_data(_extract_calendar_fields(body))
    if not parsed.get("person_name") and default_person_name and default_person_name.strip():
        parsed["person_name"] = default_person_name.strip()
    if _person_name_needs_semantic_resolution(parsed.get("person_name")):
        parsed["person_name"] = None

    missing_fields = [
        field for field in _calendar_required_fields() if not _calendar_has_value(field, parsed.get(field))
    ]
    if missing_fields:
        source_text = (nlu_source_text or body).strip() or body
        nlu_data = extract_calendar_fields_via_local_nlu(
            source_text,
            context={
                "intent": "calendar.add_calendar_event",
                "missing_fields": missing_fields,
            },
        )
        if isinstance(nlu_data, dict):
            parsed = _merge_calendar_data(parsed, _normalize_calendar_data(nlu_data))
            if _person_name_needs_semantic_resolution(parsed.get("person_name")):
                parsed["person_name"] = None

    missing_fields = [
        field for field in _calendar_required_fields() if not _calendar_has_value(field, parsed.get(field))
    ]
    if missing_fields:
        return _calendar_missing_response(parsed)
    return parsed


def _continue_calendar_add_event_from_context(
    text: str,
    context: dict,
    payload_person_name: str | None,
) -> dict:
    collected = context.get("collected") if isinstance(context.get("collected"), dict) else {}
    normalized_collected = _normalize_calendar_data(collected)
    updates = _normalize_calendar_data(_extract_calendar_fields(text))
    missing_before = context.get("missing_fields") if isinstance(context.get("missing_fields"), list) else []
    ambiguous_time_field = _clean_text(context.get("ambiguous_time_field"))
    ambiguous_time_value = _clean_text(context.get("ambiguous_time_value"))
    if ambiguous_time_field not in {"start_at", "end_at"}:
        ambiguous_time_field = None
    if ambiguous_time_field and not ambiguous_time_value:
        ambiguous_time_value = _clean_text(normalized_collected.get(ambiguous_time_field))

    # Prefer explicit AM/PM follow-up handling before NLU so short replies like
    # "PM" do not get rewritten back into the original ambiguous phrase.
    if ambiguous_time_field and ambiguous_time_value:
        meridiem = _extract_meridiem_response(text)
        if meridiem:
            updates[ambiguous_time_field] = _append_meridiem_to_time(ambiguous_time_value, meridiem)

    single_missing_field: str | None = None
    if isinstance(missing_before, list) and len(missing_before) == 1:
        single_missing_field = str(missing_before[0]).strip()

    if not _has_calendar_updates(updates) and single_missing_field:
        if single_missing_field in {"title", "subject", "person_name"}:
            updates[single_missing_field] = _clean_text(text)
        elif single_missing_field == "invitees":
            updates["invitees"] = _normalize_calendar_data({"invitees": text}).get("invitees", [])
        elif single_missing_field in {"start_at", "end_at"} and _looks_like_calendar_datetime_reply(
            text,
            single_missing_field,
        ):
            updates[single_missing_field] = _clean_text(text)

    if not _has_calendar_updates(updates):
        nlu_data = extract_calendar_fields_via_local_nlu(
            text,
            context={
                "intent": "calendar.add_calendar_event.followup",
                "missing_fields": missing_before,
                "collected": normalized_collected,
            },
        )
        if isinstance(nlu_data, dict):
            updates = _merge_calendar_data(updates, _normalize_calendar_data(nlu_data))

    if (
        not _has_calendar_updates(updates)
        and single_missing_field is not None
    ):
        fallback_field = single_missing_field
        if fallback_field in {"title", "subject", "start_at", "end_at", "person_name"}:
            updates[fallback_field] = _clean_text(text)
        elif fallback_field == "invitees":
            updates["invitees"] = _normalize_calendar_data({"invitees": text}).get("invitees", [])

    merged = dict(normalized_collected)
    for field in ("title", "subject", "start_at", "end_at", "person_name"):
        value = updates.get(field)
        if value:
            merged[field] = value
    if updates.get("invitees"):
        merged["invitees"] = updates["invitees"]

    if not merged.get("person_name") and payload_person_name:
        merged["person_name"] = payload_person_name

    missing_fields = [
        field for field in _calendar_required_fields() if not _calendar_has_value(field, merged.get(field))
    ]
    if missing_fields:
        return _calendar_missing_response(merged)

    return add_calendar_event(
        title=merged["title"],
        subject=merged["subject"],
        invitees=merged["invitees"],
        start_at=merged["start_at"],
        end_at=merged.get("end_at"),
        person_name=merged.get("person_name"),
    )


def _has_calendar_updates(data: dict) -> bool:
    if data.get("invitees"):
        return True
    return any(data.get(field) for field in ("title", "subject", "start_at", "end_at", "person_name"))


def _looks_like_explicit_command_reply(text: str) -> bool:
    return bool(
        re.match(
            r"^(add|remove|delete|drop|mark|undo|reopen|clear|empty|show|get|display|view|help|commands)\b",
            text.strip(),
            flags=re.IGNORECASE,
        )
    )


def _continue_list_command_from_context(text: str, context: dict) -> dict | None:
    pending_action = _clean_text(context.get("pending_action"))
    if pending_action not in {
        "lists.add_list_item",
        "lists.add_list_items_batch",
        "lists.remove_list_item",
        "lists.mark_list_item_complete",
        "lists.mark_list_item_open",
        "lists.clear_list_items",
        "lists.get_list_items",
        "lists.delete_list",
    }:
        return None

    answer = text.strip()
    if answer and _looks_like_explicit_command_reply(answer):
        # User likely started a fresh command; let normal routing handle it.
        return None

    collected = context.get("collected") if isinstance(context.get("collected"), dict) else {}
    missing_raw = context.get("missing_fields") if isinstance(context.get("missing_fields"), list) else []
    missing_fields: list[str] = []
    for raw_field in missing_raw:
        field = str(raw_field or "").strip().lower()
        if field and field not in missing_fields:
            missing_fields.append(field)

    list_name = _clean_text(collected.get("list_name"))
    list_name = _clean_parsed_list_name(list_name) if list_name else None
    item_text = _clean_text(collected.get("item"))
    items = _normalize_list_items(collected.get("items"))

    filter_status = _clean_text(collected.get("filter_status"))
    filter_status = filter_status.lower() if filter_status else None
    if filter_status not in {None, "open", "done"}:
        filter_status = None

    if pending_action == "lists.add_list_item":
        parsed_add = _parse_add_to_list_command(answer) if answer else None
        if not parsed_add and answer:
            parsed_add = _parse_add_to_list_command(f"add {answer}")
        if parsed_add:
            item_text, list_name = parsed_add
            list_name = _clean_parsed_list_name(list_name)
        if "item" in missing_fields and not item_text and answer:
            item_text = answer
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if item_text and list_name:
            return {"tool": "lists.add_list_item", "result": add_list_item(list_name, item_text)}
        if item_text and not list_name:
            return {
                "tool": "lists.add_list_item",
                "result": _list_needs_input(
                    "lists.add_list_item",
                    "I can add that item, but I still need the list name.",
                    f"Which list should I add `{item_text}` to?",
                    ["list_name"],
                    {"item": item_text},
                ),
            }
        if list_name and not item_text:
            return {
                "tool": "lists.add_list_item",
                "result": _list_needs_input(
                    "lists.add_list_item",
                    "I can add to that list, but I still need the item text.",
                    f"What should I add to `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        return {
            "tool": "lists.add_list_item",
            "result": _list_needs_input(
                "lists.add_list_item",
                "I can add items to a list, but I need more detail.",
                "What item should I add, and which list should it go to?",
                ["item", "list_name"],
            ),
        }

    if pending_action == "lists.add_list_items_batch":
        if not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if list_name and items:
            added = [add_list_item(list_name, item) for item in items]
            return {
                "tool": "lists.add_list_items_batch",
                "result": {
                    "status": "ok",
                    "list_name": list_name,
                    "count": len(added),
                    "items": [entry.get("item_text") for entry in added],
                },
            }
        if items:
            return {
                "tool": "lists.add_list_item",
                "result": _list_needs_input(
                    "lists.add_list_items_batch",
                    "I can add those items, but I still need the list name.",
                    "Which list should I add them to?",
                    ["list_name"],
                    {"items": items},
                ),
            }
        return {
            "tool": "lists.add_list_item",
            "result": _list_needs_input(
                "lists.add_list_items_batch",
                "I can add items to a list, but I need more detail.",
                "What item should I add, and which list should it go to?",
                ["item", "list_name"],
            ),
        }

    if pending_action == "lists.remove_list_item":
        parsed_remove = _parse_remove_from_list_command(answer) if answer else None
        if not parsed_remove and answer:
            parsed_remove = _parse_remove_from_list_command(f"remove {answer}")
        if parsed_remove:
            item_text, list_name = parsed_remove
            list_name = _clean_parsed_list_name(list_name)
        if "item" in missing_fields and not item_text and answer:
            item_text = answer
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if item_text and list_name:
            return {"tool": "lists.remove_list_item", "result": remove_list_item(list_name, item_text)}
        if item_text and not list_name:
            return {
                "tool": "lists.remove_list_item",
                "result": _list_needs_input(
                    "lists.remove_list_item",
                    "I can remove that item, but I still need the list name.",
                    f"Which list should I remove `{item_text}` from?",
                    ["list_name"],
                    {"item": item_text},
                ),
            }
        if list_name and not item_text:
            return {
                "tool": "lists.remove_list_item",
                "result": _list_needs_input(
                    "lists.remove_list_item",
                    "I can remove from that list, but I still need the item text.",
                    f"What should I remove from `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        return {
            "tool": "lists.remove_list_item",
            "result": _list_needs_input(
                "lists.remove_list_item",
                "I can remove items from a list, but I need more detail.",
                "What item should I remove, and which list should I remove it from?",
                ["item", "list_name"],
            ),
        }

    if pending_action == "lists.mark_list_item_complete":
        parsed_complete = _parse_mark_complete_command(answer) if answer else None
        if not parsed_complete and answer:
            parsed_complete = _parse_mark_complete_command(f"mark {answer}")
        if parsed_complete:
            item_text, list_name = parsed_complete
            list_name = _clean_parsed_list_name(list_name)
        if "item" in missing_fields and not item_text and answer:
            item_text = answer
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if item_text and list_name:
            return {
                "tool": "lists.mark_list_item_complete",
                "result": mark_list_item_complete(list_name, item_text),
            }
        if item_text and not list_name:
            return {
                "tool": "lists.mark_list_item_complete",
                "result": _list_needs_input(
                    "lists.mark_list_item_complete",
                    "I can mark that item as done, but I still need the list name.",
                    f"Which list is `{item_text}` in?",
                    ["list_name"],
                    {"item": item_text},
                ),
            }
        if list_name and not item_text:
            return {
                "tool": "lists.mark_list_item_complete",
                "result": _list_needs_input(
                    "lists.mark_list_item_complete",
                    "I can mark an item as done, but I still need the item text.",
                    f"What should I mark as done in `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        return {
            "tool": "lists.mark_list_item_complete",
            "result": _list_needs_input(
                "lists.mark_list_item_complete",
                "I can mark an item as done, but I need more detail.",
                "What should I mark as done, and which list is it in?",
                ["item", "list_name"],
            ),
        }

    if pending_action == "lists.mark_list_item_open":
        parsed_open = _parse_mark_open_command(answer) if answer else None
        if not parsed_open and answer:
            parsed_open = _parse_mark_open_command(f"undo {answer}")
        if parsed_open:
            item_text, list_name = parsed_open
            list_name = _clean_parsed_list_name(list_name)
        if "item" in missing_fields and not item_text and answer:
            item_text = answer
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if item_text and list_name:
            return {"tool": "lists.mark_list_item_open", "result": mark_list_item_open(list_name, item_text)}
        if item_text and not list_name:
            return {
                "tool": "lists.mark_list_item_open",
                "result": _list_needs_input(
                    "lists.mark_list_item_open",
                    "I can mark that item as open, but I still need the list name.",
                    f"Which list is `{item_text}` in?",
                    ["list_name"],
                    {"item": item_text},
                ),
            }
        if list_name and not item_text:
            return {
                "tool": "lists.mark_list_item_open",
                "result": _list_needs_input(
                    "lists.mark_list_item_open",
                    "I can mark an item as open, but I still need the item text.",
                    f"What should I reopen in `{list_name}`?",
                    ["item"],
                    {"list_name": list_name},
                ),
            }
        return {
            "tool": "lists.mark_list_item_open",
            "result": _list_needs_input(
                "lists.mark_list_item_open",
                "I can mark an item as open, but I need more detail.",
                "What should I reopen, and which list is it in?",
                ["item", "list_name"],
            ),
        }

    if pending_action == "lists.clear_list_items":
        parsed_clear = _parse_clear_list_command(answer) if answer else None
        if not parsed_clear and answer:
            parsed_clear = _parse_clear_list_command(f"clear {answer}")
        if parsed_clear:
            parsed_list_name, parsed_filter = parsed_clear
            list_name = _clean_parsed_list_name(parsed_list_name)
            if parsed_filter:
                filter_status = parsed_filter
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if list_name:
            return {"tool": "lists.clear_list_items", "result": clear_list_items(list_name, status=filter_status)}
        return {
            "tool": "lists.clear_list_items",
            "result": _list_needs_input(
                "lists.clear_list_items",
                "I can clear a list, but I still need the list name.",
                "Which list should I clear?",
                ["list_name"],
                {"filter_status": filter_status} if filter_status else None,
            ),
        }

    if pending_action == "lists.get_list_items":
        parsed_show = _parse_show_list_command(answer) if answer else None
        if not parsed_show and answer:
            parsed_show = _parse_show_list_command(f"show {answer}")
        if parsed_show:
            list_name = _clean_parsed_list_name(parsed_show)
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if list_name:
            return {"tool": "lists.get_list_items", "result": get_list_items(list_name)}
        return {
            "tool": "lists.get_list_items",
            "result": _list_needs_input(
                "lists.get_list_items",
                "I can show a list, but I need the list name.",
                "Which list do you want to see?",
                ["list_name"],
            ),
        }

    if pending_action == "lists.delete_list":
        parsed_delete = _parse_delete_list_command(answer) if answer else None
        if not parsed_delete and answer:
            parsed_delete = _parse_delete_list_command(f"delete list {answer}")
        if parsed_delete:
            list_name = _clean_parsed_list_name(parsed_delete)
        if "list_name" in missing_fields and not list_name and answer:
            parsed_list_name = _clean_parsed_list_name(answer)
            list_name = parsed_list_name or None

        if list_name:
            return {"tool": "lists.delete_list", "result": delete_list(list_name)}
        return {
            "tool": "lists.delete_list",
            "result": _list_needs_input(
                "lists.delete_list",
                "I can delete a list, but I still need the list name.",
                "Which list should I delete?",
                ["list_name"],
            ),
        }

    return None


def route_request(payload: AskRequest, provider):
    raw_text = payload.text.strip()
    normalized_text = _normalize_spoken_command(raw_text)
    text = normalized_text.lower()
    context = payload.context or {}

    if context.get("pending_action") == "intent.disambiguation":
        collected = context.get("collected") if isinstance(context.get("collected"), dict) else {}
        original_text = _clean_text(collected.get("original_text")) or ""
        attempts_raw = collected.get("attempts", 1)
        try:
            attempts = int(attempts_raw)
        except (TypeError, ValueError):
            attempts = 1

        combined_text = f"{original_text}\nClarification: {raw_text}".strip()
        inferred = infer_family_intent_via_local_nlu(
            combined_text,
            context={
                "stage": "intent.disambiguation",
                "original_text": original_text,
                "clarification": raw_text,
            },
        )
        if isinstance(inferred, dict) and str(inferred.get("intent") or "").strip().lower() != INTENT_UNKNOWN:
            replay_text = _clean_text(inferred.get("rewritten_command")) or combined_text
            replay_payload = AskRequest(
                text=replay_text,
                task_type=payload.task_type,
                person_name=payload.person_name,
                context=None,
            )
            return route_request(replay_payload, provider)

        if attempts >= 2:
            response = provider.ask(task_type=payload.task_type, prompt=payload.text, context=context)
            return {"route": "provider", "provider": provider.name, "result": response}

        return {
            "route": "direct_tool",
            "tool": "intent.disambiguation",
            "result": _family_disambiguation_response(original_text or raw_text, attempts=attempts + 1),
        }

    pending_action = _clean_text(context.get("pending_action"))
    if pending_action and pending_action.startswith("lists."):
        list_followup = _continue_list_command_from_context(
            text=normalized_text,
            context=context,
        )
        if list_followup is not None:
            return {"route": "direct_tool", "tool": list_followup["tool"], "result": list_followup["result"]}

    if context.get("pending_action") == "calendar.add_calendar_event":
        result = _continue_calendar_add_event_from_context(
            text=normalized_text,
            context=context,
            payload_person_name=payload.person_name,
        )
        return {"route": "direct_tool", "tool": "calendar.add_calendar_event", "result": result}

    regex_category, regex_intent = classify_function_category_and_intent(normalized_text)
    task_intent = regex_intent if regex_intent != INTENT_UNKNOWN else classify_task_intent(normalized_text)

    if task_intent in {
        INTENT_UNKNOWN,
        INTENT_LIST_ADD,
        INTENT_LIST_GET,
        INTENT_LIST_REMOVE,
        INTENT_LIST_MARK_COMPLETE,
        INTENT_LIST_MARK_OPEN,
        INTENT_LIST_CLEAR,
        INTENT_CALENDAR_VIEW,
        INTENT_CALENDAR_ADD_EVENT,
    } and (
        regex_intent == INTENT_UNKNOWN
        or task_intent == INTENT_UNKNOWN
    ):
        inferred = infer_family_intent_via_local_nlu(
            raw_text,
            context={
                "stage": "intent.fallback",
                "regex_category": regex_category,
                "regex_intent": regex_intent,
                "normalized_text": normalized_text,
            },
        )
        if isinstance(inferred, dict):
            inferred_intent = str(inferred.get("intent") or "").strip().lower()
            rewritten = _clean_text(inferred.get("rewritten_command"))
            if rewritten:
                normalized_text = _normalize_spoken_command(rewritten)
                text = normalized_text.lower()
            if inferred_intent and inferred_intent != INTENT_UNKNOWN:
                task_intent = inferred_intent

    if task_intent == INTENT_CALENDAR_ADD_EVENT:
        calendar_command = _coerce_calendar_add_command(normalized_text)
        add_event = _parse_add_calendar_event_command(
            calendar_command,
            default_person_name=payload.person_name,
            nlu_source_text=raw_text,
        )
        if add_event is not None:
            if add_event.get("status") == "needs_input":
                return {"route": "direct_tool", "tool": "calendar.add_calendar_event", "result": add_event}

            result = add_calendar_event(
                title=add_event["title"],
                subject=add_event["subject"],
                invitees=add_event["invitees"],
                start_at=add_event["start_at"],
                end_at=add_event.get("end_at"),
                person_name=add_event.get("person_name") or payload.person_name,
            )
            return {"route": "direct_tool", "tool": "calendar.add_calendar_event", "result": result}

    if task_intent == INTENT_CALENDAR_VIEW:
        calendar_view = _parse_calendar_view_command(normalized_text)
        if calendar_view:
            window, parsed_person = calendar_view
            result = get_calendar_view(person_name=parsed_person or payload.person_name, window=window)
            return {"route": "direct_tool", "tool": "calendar.get_calendar_view", "result": result}

        missing_calendar_view = _parse_calendar_view_missing_details(normalized_text)
        if missing_calendar_view:
            return {
                "route": "direct_tool",
                "tool": "calendar.get_calendar_view",
                "result": missing_calendar_view,
            }

    add_command = _parse_add_to_list_command(normalized_text)
    if add_command:
        item_text, list_name = add_command
        result = add_list_item(list_name, item_text)
        return {"route": "direct_tool", "tool": "lists.add_list_item", "result": result}

    missing_add_list = _parse_add_to_list_missing_details(normalized_text)
    if missing_add_list:
        return {"route": "direct_tool", "tool": "lists.add_list_item", "result": missing_add_list}

    delete_list_name = _parse_delete_list_command(normalized_text)
    if delete_list_name:
        result = delete_list(delete_list_name)
        return {"route": "direct_tool", "tool": "lists.delete_list", "result": result}

    missing_delete_list = _parse_delete_list_missing_details(normalized_text)
    if missing_delete_list:
        return {"route": "direct_tool", "tool": "lists.delete_list", "result": missing_delete_list}

    remove_command = _parse_remove_from_list_command(normalized_text)
    if remove_command:
        item_text, list_name = remove_command
        result = remove_list_item(list_name, item_text)
        return {"route": "direct_tool", "tool": "lists.remove_list_item", "result": result}

    missing_remove_list = _parse_remove_from_list_missing_details(normalized_text)
    if missing_remove_list:
        return {"route": "direct_tool", "tool": "lists.remove_list_item", "result": missing_remove_list}

    mark_complete_command = _parse_mark_complete_command(normalized_text)
    if mark_complete_command:
        item_text, list_name = mark_complete_command
        result = mark_list_item_complete(list_name, item_text)
        return {"route": "direct_tool", "tool": "lists.mark_list_item_complete", "result": result}

    missing_mark_complete = _parse_mark_complete_missing_details(normalized_text)
    if missing_mark_complete:
        return {"route": "direct_tool", "tool": "lists.mark_list_item_complete", "result": missing_mark_complete}

    mark_open_command = _parse_mark_open_command(normalized_text)
    if mark_open_command:
        item_text, list_name = mark_open_command
        result = mark_list_item_open(list_name, item_text)
        return {"route": "direct_tool", "tool": "lists.mark_list_item_open", "result": result}

    missing_mark_open = _parse_mark_open_missing_details(normalized_text)
    if missing_mark_open:
        return {"route": "direct_tool", "tool": "lists.mark_list_item_open", "result": missing_mark_open}

    clear_command = _parse_clear_list_command(normalized_text)
    if clear_command:
        list_name, status_filter = clear_command
        result = clear_list_items(list_name, status=status_filter)
        return {"route": "direct_tool", "tool": "lists.clear_list_items", "result": result}

    missing_clear = _parse_clear_list_missing_details(normalized_text)
    if missing_clear:
        return {"route": "direct_tool", "tool": "lists.clear_list_items", "result": missing_clear}

    calendar_view = _parse_calendar_view_command(normalized_text)
    if calendar_view:
        window, parsed_person = calendar_view
        result = get_calendar_view(person_name=parsed_person or payload.person_name, window=window)
        return {"route": "direct_tool", "tool": "calendar.get_calendar_view", "result": result}

    missing_calendar_view = _parse_calendar_view_missing_details(normalized_text)
    if missing_calendar_view:
        return {
            "route": "direct_tool",
            "tool": "calendar.get_calendar_view",
            "result": missing_calendar_view,
        }

    add_event = _parse_add_calendar_event_command(
        normalized_text,
        default_person_name=payload.person_name,
        nlu_source_text=raw_text,
    )
    if add_event is not None:
        if add_event.get("status") == "needs_input":
            return {"route": "direct_tool", "tool": "calendar.add_calendar_event", "result": add_event}

        result = add_calendar_event(
            title=add_event["title"],
            subject=add_event["subject"],
            invitees=add_event["invitees"],
            start_at=add_event["start_at"],
            end_at=add_event.get("end_at"),
            person_name=add_event.get("person_name") or payload.person_name,
        )
        return {"route": "direct_tool", "tool": "calendar.add_calendar_event", "result": result}

    if "calendar" in text or "my day" in text:
        summary = get_calendar_summary(payload.person_name)
        return {"route": "direct_tool", "tool": "calendar.get_calendar_summary", "result": summary}

    if "recipe" in text and "with " in text:
        ingredient_text = text.split("with ", 1)[1]
        ingredients = [x.strip() for x in ingredient_text.split(",") if x.strip()]
        recipes = find_recipes_by_ingredients(ingredients)
        return {"route": "direct_tool", "tool": "recipes.find_recipes_by_ingredients", "result": recipes}

    list_name = _parse_show_list_command(normalized_text)
    if list_name:
        result = get_list_items(list_name)
        return {"route": "direct_tool", "tool": "lists.get_list_items", "result": result}

    missing_show_list = _parse_show_list_missing_details(normalized_text)
    if missing_show_list:
        return {"route": "direct_tool", "tool": "lists.get_list_items", "result": missing_show_list}

    # Last step in list handling chain: throw to local NLU/Qwen for semantic extraction.
    list_fallback = _try_list_qwen_fallback(raw_text, normalized_text, task_intent)
    if list_fallback is not None:
        return list_fallback

    if task_intent == INTENT_UNKNOWN and _looks_like_family_command(normalized_text):
        return {
            "route": "direct_tool",
            "tool": "intent.disambiguation",
            "result": _family_disambiguation_response(raw_text, attempts=1),
        }

    response = provider.ask(task_type=payload.task_type, prompt=payload.text, context=context)
    return {"route": "provider", "provider": provider.name, "result": response}
