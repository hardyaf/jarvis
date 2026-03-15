from datetime import datetime
from app.db.connection import session_scope
from app.db.models import CalendarEvent

def get_calendar_summary(person_name: str):
    today = datetime.utcnow().date().isoformat()
    with session_scope() as session:
        events = session.query(CalendarEvent).filter(CalendarEvent.person_name == person_name).all()
        if not events:
            return f"No calendar events found for {person_name}."
        lines = [f"{person_name}'s schedule:"]
        for event in events:
            lines.append(f"- {event.title} at {event.start_at}")
        return "\n".join(lines)
