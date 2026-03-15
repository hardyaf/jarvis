from app.db.connection import init_db, session_scope
from app.db.models import List, ListItem, Recipe, RecipeIngredient

def seed():
    init_db()
    with session_scope() as session:
        if not session.query(List).filter(List.name == "groceries").first():
            groceries = List(name="groceries")
            session.add(groceries)
            session.flush()
            session.add_all([
                ListItem(list_id=groceries.id, item_text="milk", quantity="1"),
                ListItem(list_id=groceries.id, item_text="eggs", quantity="12"),
            ])

        if not session.query(Recipe).filter(Recipe.title == "Chicken Rice Bowl").first():
            recipe = Recipe(title="Chicken Rice Bowl", tags="easy,dinner")
            session.add(recipe)
            session.flush()
            session.add_all([
                RecipeIngredient(recipe_id=recipe.id, ingredient_name="chicken"),
                RecipeIngredient(recipe_id=recipe.id, ingredient_name="rice"),
                RecipeIngredient(recipe_id=recipe.id, ingredient_name="spinach"),
            ])

if __name__ == "__main__":
    seed()
    print("Database seeded.")
