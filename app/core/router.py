import re

from app.schemas.api import AskRequest
from app.services.nlu.local_calendar_nlu import extract_calendar_fields_via_local_nlu
from app.tools.lists.service import add_list_item, get_list_items
from app.tools.calendar.service import add_calendar_event, get_calendar_summary, get_calendar_view
from app.tools.recipes.service import find_recipes_by_ingredients


def _needs_input(message: str, question: str, missing_fields: list[str] | None = None) -> dict:
    return {
        "status": "needs_input",
        "message": message,
        "question": question,
        "missing_fields": missing_fields or [],
    }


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
        start = match.end()
        end = key_matches[idx + 1].start() if idx + 1 < len(key_matches) else len(body)
        value = body[start:end].strip(" ;,")
        if value:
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


def _parse_add_to_list_command(text: str) -> tuple[str, str] | None:
    match = re.match(r"^add\s+(.+?)\s+to\s+(.+)$", text.strip(), flags=re.IGNORECASE)
    if not match:
        return None

    item_text = match.group(1).strip()
    list_name = match.group(2).strip()
    if not item_text or not list_name:
        return None

    return item_text, list_name


def _parse_add_to_list_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if not re.match(r"^add\b", stripped, flags=re.IGNORECASE):
        return None
    if re.match(r"^add\s+cal(?:e|a)ndar\s+event\b", stripped, flags=re.IGNORECASE):
        return None

    body = re.sub(r"^add\b", "", stripped, flags=re.IGNORECASE).strip()
    if not body:
        return _needs_input(
            "I can add items to a list, but I need more detail.",
            "What item should I add, and which list should it go to?",
            ["item", "list_name"],
        )

    parts = re.split(r"\s+to\s+", body, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1:
        item_text = parts[0].strip()
        if not item_text:
            return _needs_input(
                "I can add items to a list, but I need more detail.",
                "What item should I add?",
                ["item"],
            )
        return _needs_input(
            "I can add that item, but I still need the list name.",
            f"Which list should I add `{item_text}` to?",
            ["list_name"],
        )

    item_text = parts[0].strip()
    list_name = parts[1].strip()
    missing_fields: list[str] = []
    if not item_text:
        missing_fields.append("item")
    if not list_name:
        missing_fields.append("list_name")

    if missing_fields:
        if missing_fields == ["list_name"]:
            return _needs_input(
                "I can add that item, but I still need the list name.",
                f"Which list should I add `{item_text}` to?",
                missing_fields,
            )
        if missing_fields == ["item"]:
            return _needs_input(
                "I can add to that list, but I still need the item text.",
                f"What should I add to `{list_name}`?",
                missing_fields,
            )
        return _needs_input(
            "I can add items to a list, but I need more detail.",
            "What item should I add, and which list should it go to?",
            missing_fields,
        )

    return None


def _parse_show_list_command(text: str) -> str | None:
    match = re.match(
        r"^(?:show|get)\s+(?:list\s+)?(.+?)(?:\s+list)?$",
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
    if re.match(r"^(?:show|get)(?:\s+list)?\s*$", stripped, flags=re.IGNORECASE):
        return _needs_input(
            "I can show a list, but I need the list name.",
            "Which list do you want to see?",
            ["list_name"],
        )
    return None


def _parse_calendar_view_command(text: str) -> tuple[str, str | None] | None:
    normalized = text.strip()

    # Pattern 1: view weekly calendar [for Alex]
    window_first = re.match(
        r"^(?:view|show|get)\s+(daily|weekly)\s+cal(?:e|a)ndar(?:\s+for\s+(.+))?$",
        normalized,
        flags=re.IGNORECASE,
    )
    if window_first:
        window = window_first.group(1).strip().lower()
        person_name = window_first.group(2).strip() if window_first.group(2) else None
        return window, person_name

    # Pattern 2: view Alex daily calendar
    person_then_window = re.match(
        r"^(?:view|show|get)\s+(.+?)\s+(daily|weekly)\s+cal(?:e|a)ndar$",
        normalized,
        flags=re.IGNORECASE,
    )
    if person_then_window:
        person_name = person_then_window.group(1).strip()
        window = person_then_window.group(2).strip().lower()
        return window, person_name

    # Pattern 3: view Alex calendar (defaults to weekly)
    person_only = re.match(
        r"^(?:view|show|get)\s+(.+?)\s+cal(?:e|a)ndar$",
        normalized,
        flags=re.IGNORECASE,
    )
    if person_only:
        person_name = person_only.group(1).strip()
        if person_name.lower() in {"daily", "weekly"}:
            return None
        return "weekly", person_name

    return None


def _parse_calendar_view_missing_details(text: str) -> dict | None:
    stripped = text.strip()
    if re.match(r"^(?:view|show|get)\s+cal(?:e|a)ndar$", stripped, flags=re.IGNORECASE):
        return _needs_input(
            "I can pull calendar data, but I need the view window.",
            "Do you want `daily` or `weekly` calendar? You can also add a person name.",
            ["window"],
        )
    return None


def _parse_add_calendar_event_command(text: str, default_person_name: str | None = None) -> dict | None:
    base = re.match(r"^add\s+cal(?:e|a)ndar\s+event\s+(.+)$", text.strip(), flags=re.IGNORECASE)
    if not base:
        return None

    body = base.group(1).strip()
    if body.lower().startswith("with "):
        body = body[5:].strip()

    parsed = _normalize_calendar_data(_extract_calendar_fields(body))
    if not parsed.get("person_name") and default_person_name and default_person_name.strip():
        parsed["person_name"] = default_person_name.strip()
    missing_fields = [
        field for field in _calendar_required_fields() if not _calendar_has_value(field, parsed.get(field))
    ]
    if missing_fields:
        nlu_data = extract_calendar_fields_via_local_nlu(
            body,
            context={
                "intent": "calendar.add_calendar_event",
                "missing_fields": missing_fields,
            },
        )
        if isinstance(nlu_data, dict):
            parsed = _merge_calendar_data(parsed, _normalize_calendar_data(nlu_data))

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
        and isinstance(missing_before, list)
        and len(missing_before) == 1
    ):
        fallback_field = str(missing_before[0]).strip()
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


def route_request(payload: AskRequest, provider):
    raw_text = payload.text.strip()
    text = raw_text.lower()
    context = payload.context or {}

    if context.get("pending_action") == "calendar.add_calendar_event":
        result = _continue_calendar_add_event_from_context(
            text=raw_text,
            context=context,
            payload_person_name=payload.person_name,
        )
        return {"route": "direct_tool", "tool": "calendar.add_calendar_event", "result": result}

    add_command = _parse_add_to_list_command(raw_text)
    if add_command:
        item_text, list_name = add_command
        result = add_list_item(list_name, item_text)
        return {"route": "direct_tool", "tool": "lists.add_list_item", "result": result}

    missing_add_list = _parse_add_to_list_missing_details(raw_text)
    if missing_add_list:
        return {"route": "direct_tool", "tool": "lists.add_list_item", "result": missing_add_list}

    calendar_view = _parse_calendar_view_command(raw_text)
    if calendar_view:
        window, parsed_person = calendar_view
        result = get_calendar_view(person_name=parsed_person or payload.person_name, window=window)
        return {"route": "direct_tool", "tool": "calendar.get_calendar_view", "result": result}

    missing_calendar_view = _parse_calendar_view_missing_details(raw_text)
    if missing_calendar_view:
        return {
            "route": "direct_tool",
            "tool": "calendar.get_calendar_view",
            "result": missing_calendar_view,
        }

    add_event = _parse_add_calendar_event_command(raw_text, default_person_name=payload.person_name)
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

    list_name = _parse_show_list_command(raw_text)
    if list_name:
        result = get_list_items(list_name)
        return {"route": "direct_tool", "tool": "lists.get_list_items", "result": result}

    missing_show_list = _parse_show_list_missing_details(raw_text)
    if missing_show_list:
        return {"route": "direct_tool", "tool": "lists.get_list_items", "result": missing_show_list}

    response = provider.ask(task_type=payload.task_type, prompt=payload.text, context=context)
    return {"route": "provider", "provider": provider.name, "result": response}
