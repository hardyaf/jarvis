from app.schemas.api import AskRequest
from app.tools.lists.service import add_list_item
from app.tools.calendar.service import get_calendar_summary
from app.tools.recipes.service import find_recipes_by_ingredients

def route_request(payload: AskRequest, provider):
    text = payload.text.lower().strip()

    if text.startswith("add ") and " to " in text:
        # very naive parser for initial proof of concept
        item_part, list_part = text[4:].split(" to ", 1)
        result = add_list_item(list_part.strip(), item_part.strip())
        return {"route": "direct_tool", "tool": "lists.add_list_item", "result": result}

    if "calendar" in text or "my day" in text:
        summary = get_calendar_summary(payload.person_name or "Natasha")
        return {"route": "direct_tool", "tool": "calendar.get_calendar_summary", "result": summary}

    if "recipe" in text and "with " in text:
        ingredient_text = text.split("with ", 1)[1]
        ingredients = [x.strip() for x in ingredient_text.split(",") if x.strip()]
        recipes = find_recipes_by_ingredients(ingredients)
        return {"route": "direct_tool", "tool": "recipes.find_recipes_by_ingredients", "result": recipes}

    response = provider.ask(task_type=payload.task_type, prompt=payload.text, context=payload.context or {})
    return {"route": "provider", "provider": provider.name, "result": response}
