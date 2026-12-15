
from datetime import date
from pydantic import BaseModel


class PredictionRequest(BaseModel):
    date: date
    food_item: str
    meal_type: str
    event_type: str
    exam_type: str
    product_type: str


class PredictionResponse(BaseModel):
    food_item: str
    measurement_unit: str
    predicted_quantity: float | int
