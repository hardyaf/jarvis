from fastapi import APIRouter
from app.tools.recipes.service import find_recipes_by_ingredients

router = APIRouter(prefix="/recipes", tags=["recipes"])

@router.get("/search")
def recipe_search(ingredients: str):
    ingredient_list = [x.strip() for x in ingredients.split(",") if x.strip()]
    return {"recipes": find_recipes_by_ingredients(ingredient_list)}
