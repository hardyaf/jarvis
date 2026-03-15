from app.db.connection import session_scope
from app.db.models import List, ListItem

def add_list_item(list_name: str, item_text: str, quantity: str | None = None):
    with session_scope() as session:
        lst = session.query(List).filter(List.name == list_name).first()
        if not lst:
            lst = List(name=list_name)
            session.add(lst)
            session.flush()

        item = ListItem(list_id=lst.id, item_text=item_text, quantity=quantity)
        session.add(item)
        session.flush()
        return {"list_name": list_name, "item_text": item_text, "quantity": quantity}

def get_list_items(list_name: str):
    with session_scope() as session:
        lst = session.query(List).filter(List.name == list_name).first()
        if not lst:
            return {"list_name": list_name, "items": []}

        items = session.query(ListItem).filter(ListItem.list_id == lst.id).all()
        return {
            "list_name": list_name,
            "items": [
                {
                    "id": x.id,
                    "item_text": x.item_text,
                    "quantity": x.quantity,
                    "status": x.status,
                }
                for x in items
            ],
        }
