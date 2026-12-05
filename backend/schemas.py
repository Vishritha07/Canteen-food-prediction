
from pydantic import BaseModel
from datetime import date
from typing import Literal


class PredictionInput(BaseModel):
    date: date
    meal: Literal["Breakfast", "Lunch", "Dinner"]
    canteen_section: Literal["A", "B", "C", "D"]
    food_category: Literal["Rice", "Vegetables", "Meat", "Soup"]
