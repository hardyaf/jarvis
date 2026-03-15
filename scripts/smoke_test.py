from app.db.seed import seed
from app.tools.lists.service import get_list_items

if __name__ == "__main__":
    seed()
    print(get_list_items("groceries"))
