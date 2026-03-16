from sqlalchemy import Column, Integer, String, Text, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class List(Base):
    __tablename__ = "lists"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)

class ListItem(Base):
    __tablename__ = "list_items"
    id = Column(Integer, primary_key=True)
    list_id = Column(Integer, ForeignKey("lists.id"), nullable=False)
    item_text = Column(String, nullable=False)
    quantity = Column(String, nullable=True)
    status = Column(String, nullable=False, default="open")
    completed_at = Column(String, nullable=True)

class Recipe(Base):
    __tablename__ = "recipes"
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    tags = Column(String, nullable=True)

class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    id = Column(Integer, primary_key=True)
    recipe_id = Column(Integer, ForeignKey("recipes.id"), nullable=False)
    ingredient_name = Column(String, nullable=False)
    quantity = Column(String, nullable=True)
    unit = Column(String, nullable=True)

class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    id = Column(Integer, primary_key=True)
    person_name = Column(String, nullable=False)
    title = Column(String, nullable=False)
    start_at = Column(String, nullable=False)
    end_at = Column(String, nullable=True)
    location = Column(String, nullable=True)
    description = Column(Text, nullable=True)
