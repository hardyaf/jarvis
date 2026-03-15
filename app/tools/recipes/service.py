from app.db.connection import session_scope
from app.db.models import Recipe, RecipeIngredient

def find_recipes_by_ingredients(ingredients: list[str]):
    if not ingredients:
        return []

    with session_scope() as session:
        matches = (
            session.query(Recipe)
            .join(RecipeIngredient, Recipe.id == RecipeIngredient.recipe_id)
            .filter(RecipeIngredient.ingredient_name.in_(ingredients))
            .all()
        )
        seen = set()
        results = []
        for recipe in matches:
            if recipe.id in seen:
                continue
            seen.add(recipe.id)
            results.append({"id": recipe.id, "title": recipe.title, "tags": recipe.tags})
        return results
