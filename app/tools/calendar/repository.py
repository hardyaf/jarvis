from typing import Any

from app.db.connection import session_scope
from app.db.models import CalendarEvent


def replace_events_for_person(person_name: str, events: list[dict[str, Any]]) -> int:
    with session_scope() as session:
        session.query(CalendarEvent).filter(CalendarEvent.person_name == person_name).delete(
            synchronize_session=False
        )

        for event in events:
            session.add(
                CalendarEvent(
                    person_name=person_name,
                    title=event["title"],
                    start_at=event["start_at"],
                    end_at=event.get("end_at"),
                    location=event.get("location"),
                    description=event.get("description"),
                )
            )

    return len(events)


def add_event_for_person(
    person_name: str,
    title: str,
    start_at: str,
    end_at: str | None = None,
    location: str | None = None,
    description: str | None = None,
) -> int:
    with session_scope() as session:
        event = CalendarEvent(
            person_name=person_name,
            title=title,
            start_at=start_at,
            end_at=end_at,
            location=location,
            description=description,
        )
        session.add(event)
        session.flush()
        return int(event.id)
