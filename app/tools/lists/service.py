from datetime import datetime, timezone

from app.db.connection import session_scope
from app.db.models import List, ListItem


def _normalize_list_name(raw_name: str) -> str:
    return " ".join(str(raw_name or "").strip().split())


def _normalize_item_text(raw_text: str) -> str:
    return " ".join(str(raw_text or "").strip().split())


def _list_name_candidates(raw_name: str) -> list[str]:
    clean = _normalize_list_name(raw_name)
    if not clean:
        return []

    candidates = [clean]
    lowered = clean.lower()
    if lowered.endswith(" list"):
        trimmed = clean[:-5].strip()
        if trimmed and trimmed.lower() not in {x.lower() for x in candidates}:
            candidates.append(trimmed)
    else:
        with_suffix = f"{clean} list"
        if with_suffix.lower() not in {x.lower() for x in candidates}:
            candidates.append(with_suffix)
    return candidates


def _find_list_by_name(session, raw_name: str):
    for candidate in _list_name_candidates(raw_name):
        found = session.query(List).filter(List.name == candidate).first()
        if found:
            return found
    return None


def add_list_item(list_name: str, item_text: str, quantity: str | None = None):
    clean_list_name = _normalize_list_name(list_name)
    clean_item_text = _normalize_item_text(item_text)
    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            lst = List(name=clean_list_name)
            session.add(lst)
            session.flush()

        item = ListItem(list_id=lst.id, item_text=clean_item_text, quantity=quantity)
        session.add(item)
        session.flush()
        return {"list_name": lst.name, "item_text": clean_item_text, "quantity": quantity}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def remove_list_item(list_name: str, item_text: str):
    clean_list_name = _normalize_list_name(list_name)
    clean_item_text = _normalize_item_text(item_text)
    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            return {
                "status": "not_found",
                "list_name": clean_list_name,
                "item_text": clean_item_text,
                "removed_count": 0,
            }

        candidates = (
            session.query(ListItem)
            .filter(ListItem.list_id == lst.id)
            .all()
        )

        lowered_target = clean_item_text.lower()
        to_delete = [x for x in candidates if str(x.item_text or "").strip().lower() == lowered_target]
        removed_count = len(to_delete)
        for entry in to_delete:
            session.delete(entry)

        status = "ok" if removed_count else "not_found"
        return {
            "status": status,
            "list_name": lst.name,
            "item_text": clean_item_text,
            "removed_count": removed_count,
        }


def mark_list_item_complete(list_name: str, item_text: str):
    clean_list_name = _normalize_list_name(list_name)
    clean_item_text = _normalize_item_text(item_text)
    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            return {
                "status": "not_found",
                "list_name": clean_list_name,
                "item_text": clean_item_text,
                "matched_count": 0,
                "updated_count": 0,
                "new_status": "done",
            }

        candidates = session.query(ListItem).filter(ListItem.list_id == lst.id).all()
        lowered_target = clean_item_text.lower()
        matches = [x for x in candidates if str(x.item_text or "").strip().lower() == lowered_target]

        updated_count = 0
        completed_at = _utc_now_iso()
        for entry in matches:
            was_done = str(entry.status or "open").strip().lower() == "done"
            had_completed_at = bool(str(entry.completed_at or "").strip())
            if was_done and had_completed_at:
                continue
            entry.status = "done"
            entry.completed_at = completed_at
            updated_count += 1

        return {
            "status": "ok" if matches else "not_found",
            "list_name": lst.name,
            "item_text": clean_item_text,
            "matched_count": len(matches),
            "updated_count": updated_count,
            "new_status": "done",
        }


def mark_list_item_open(list_name: str, item_text: str):
    clean_list_name = _normalize_list_name(list_name)
    clean_item_text = _normalize_item_text(item_text)
    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            return {
                "status": "not_found",
                "list_name": clean_list_name,
                "item_text": clean_item_text,
                "matched_count": 0,
                "updated_count": 0,
                "new_status": "open",
            }

        candidates = session.query(ListItem).filter(ListItem.list_id == lst.id).all()
        lowered_target = clean_item_text.lower()
        matches = [x for x in candidates if str(x.item_text or "").strip().lower() == lowered_target]

        updated_count = 0
        for entry in matches:
            was_open = str(entry.status or "open").strip().lower() == "open"
            had_completed_at = bool(str(entry.completed_at or "").strip())
            if was_open and not had_completed_at:
                continue
            entry.status = "open"
            entry.completed_at = None
            updated_count += 1

        return {
            "status": "ok" if matches else "not_found",
            "list_name": lst.name,
            "item_text": clean_item_text,
            "matched_count": len(matches),
            "updated_count": updated_count,
            "new_status": "open",
        }


def clear_list_items(list_name: str, status: str | None = None):
    clean_list_name = _normalize_list_name(list_name)
    status_filter = str(status or "").strip().lower() or None
    if status_filter not in {None, "open", "done"}:
        status_filter = None

    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            return {
                "status": "not_found",
                "list_name": clean_list_name,
                "removed_count": 0,
                "filter_status": status_filter,
            }

        candidates = session.query(ListItem).filter(ListItem.list_id == lst.id).all()
        if status_filter:
            to_delete = [x for x in candidates if str(x.status or "open").strip().lower() == status_filter]
        else:
            to_delete = list(candidates)

        removed_count = len(to_delete)
        for entry in to_delete:
            session.delete(entry)

        return {
            "status": "ok",
            "list_name": lst.name,
            "removed_count": removed_count,
            "filter_status": status_filter,
        }


def delete_list(list_name: str):
    clean_list_name = _normalize_list_name(list_name)
    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            return {
                "status": "not_found",
                "list_name": clean_list_name,
                "removed_item_count": 0,
                "deleted_list": False,
            }

        items = session.query(ListItem).filter(ListItem.list_id == lst.id).all()
        removed_item_count = len(items)
        for entry in items:
            session.delete(entry)

        session.delete(lst)
        return {
            "status": "ok",
            "list_name": lst.name,
            "removed_item_count": removed_item_count,
            "deleted_list": True,
        }


def get_list_items(list_name: str):
    clean_list_name = _normalize_list_name(list_name)
    with session_scope() as session:
        lst = _find_list_by_name(session, clean_list_name)
        if not lst:
            return {"list_name": clean_list_name, "items": []}

        items = session.query(ListItem).filter(ListItem.list_id == lst.id).all()
        return {
            "list_name": lst.name,
            "items": [
                {
                    "id": x.id,
                    "item_text": x.item_text,
                    "quantity": x.quantity,
                    "status": x.status,
                    "completed_at": x.completed_at,
                }
                for x in items
            ],
        }
