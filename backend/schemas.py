
from datetime import date
from pydantic import BaseModel, Field


class PredictionRequest(BaseModel):
    date: date
    food_item: str = Field(min_length=1)
    meal_type: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    exam_type: str = Field(min_length=1)
    product_type: str = Field(min_length=1)


class PredictionResponse(BaseModel):
    food_item: str
    measurement_unit: str
    predicted_quantity: float | int
