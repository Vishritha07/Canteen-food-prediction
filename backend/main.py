from datetime import date as Date
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from backend.schemas import PredictionRequest
from backend.model_loader import load_model_artifacts, load_dataset_metadata , load_menu_metadata
from backend.prediction import predict_food_quantity
from backend import persistence
from typing import Literal

app = FastAPI(title="Canteen Food Prediction API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

try:
    models, feature_columns = load_model_artifacts()
    metadata = load_dataset_metadata()
    menu_items = load_menu_metadata(metadata["food_details"])
    persistence.initialize()
except Exception as exc:
    raise RuntimeError(f"Could not initialize prediction backend: {exc}")

class PredictionSave(BaseModel):
    date: Date
    meal_period: str
    food_item: str
    unit: str
    planned_quantity: float = Field(ge=0)
    predicted_quantity: float = Field(ge=0)
    final_quantity: float = Field(ge=0)
    event_type: str = "None"
    exam_type: str = "None"

class DailySave(BaseModel):
    prediction_id: int | None = None
    date: Date
    meal_period: str
    food_item: str
    unit: str
    prepared_quantity: float = Field(ge=0)
    sold_quantity: float = Field(ge=0)
    wasted_quantity: float = Field(ge=0)

class FoodSave(BaseModel):
    name: str = Field(min_length=1)
    meal_period: Literal["Breakfast", "Lunch", "Snacks"]
    category: Literal["Prepared Food", "Made to Order", "Prepacked"]
    unit: Literal["kg", "pieces"]

@app.get("/")
def home(): return {"message": "Canteen Food Prediction API is running."}

@app.get("/api/options")
def options(): return metadata

@app.post("/api/predict")
def predict(request: PredictionRequest):
    try:
        if request.food_item not in metadata["food_details"]: raise ValueError("Food item is not supported by the trained model.")
        details = metadata["food_details"][request.food_item]
        if request.meal_type not in details.get("meal_types", []): raise ValueError("This food item is not available for the selected meal period.")
        if request.event_type not in metadata["event_types"]: raise ValueError("Invalid event type.")
        if request.exam_type not in metadata["exam_types"]: raise ValueError("Invalid exam type.")
        if request.product_type not in details["product_types"]: raise ValueError("Invalid food category.")
        return predict_food_quantity(request, models, feature_columns, metadata["food_details"])
    except ValueError as exc: raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc: raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}")

@app.post("/api/predictions")
def save_prediction(item: PredictionSave):
    d = item.model_dump()
    d["date"] = item.date.isoformat()
    d["weekday"] = item.date.strftime("%A")
    d["potential_excess"] = max(0, item.planned_quantity - item.predicted_quantity)
    pid = persistence.insert_prediction(d)
    return {"id": pid, **d}

@app.get("/api/predictions")
def get_predictions(): return persistence.rows("SELECT * FROM predictions ORDER BY date DESC, id DESC")

@app.post("/api/daily-records")
def save_daily(item: DailySave):
    if item.sold_quantity + item.wasted_quantity > item.prepared_quantity + 1e-8:
        raise HTTPException(status_code=400, detail="Sold plus wasted quantity cannot exceed the prepared quantity.")
    d = item.model_dump(); d["date"] = item.date.isoformat()
    rid = persistence.insert_daily(d)
    return {"id": rid, **d}

@app.get("/api/daily-records")
def get_daily(): return persistence.rows("SELECT * FROM daily_records ORDER BY date DESC, id DESC")

@app.get("/api/records")
def get_records():
    return persistence.rows("""SELECT p.*, d.id AS daily_record_id, d.prepared_quantity,
    d.sold_quantity, d.wasted_quantity FROM predictions p LEFT JOIN daily_records d
    ON d.prediction_id=p.id ORDER BY p.date DESC, p.id DESC""")

@app.get("/api/food-items")
def get_food_items():
    overrides = persistence.rows(
        "SELECT * FROM food_overrides"
    )

    by_name = {item["name"]: item for item in overrides}

    merged = []

    for original in menu_items:
        item = original.copy()

        override = by_name.get(item["name"])

        if override:
            item["active"] = bool(override["active"])

        if item["active"]:
            merged.append(item)

    # Include admin-added foods that are not in the original dataset.
    original_names = {item["name"] for item in menu_items}

    for override in overrides:
        if override["name"] not in original_names and override["active"]:
            merged.append({
                "name": override["name"],
                "meal_period": override["meal_period"],
                "category": override["category"],
                "unit": override["unit"],
                "active": True,
                "model_supported": False
            })

    return merged

@app.post("/api/food-items")
def add_food(item: FoodSave):
    name = item.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Food name cannot be empty."
        )

    # Prevent duplicate names from the original menu.
    existing_menu_item = next(
        (food for food in menu_items if food["name"].lower() == name.lower()),
        None
    )

    if existing_menu_item:
        raise HTTPException(
            status_code=400,
            detail="This food item already exists in the original menu."
        )

    existing_override = persistence.rows(
        "SELECT * FROM food_overrides WHERE LOWER(name) = LOWER(?)",
        (name,)
    )

    if existing_override:
        raise HTTPException(
            status_code=400,
            detail="This food item already exists."
        )

    with persistence.connect() as db:
        db.execute(
            """
            INSERT INTO food_overrides
            (name, meal_period, category, unit, active)
            VALUES (?, ?, ?, ?, 1)
            """,
            (name, item.meal_period, item.category, item.unit)
        )

    return {
        "message": "Food item added successfully.",
        "food_item": {
            "name": name,
            "meal_period": item.meal_period,
            "category": item.category,
            "unit": item.unit,
            "active": True,
            "model_supported": False
        }
    }
@app.patch("/api/food-items/{name}")
def deactivate_food(name: str):
    existing = persistence.rows(
        "SELECT * FROM food_overrides WHERE name = ?",
        (name,)
    )

    # Check whether the food exists in the original menu.
    menu_item = next(
        (item for item in menu_items if item["name"] == name),
        None
    )

    if not menu_item and not existing:
        raise HTTPException(
            status_code=404,
            detail="Food item not found."
        )

    if existing:
        with persistence.connect() as db:
            db.execute(
                "UPDATE food_overrides SET active = 0 WHERE name = ?",
                (name,)
            )
    else:
        with persistence.connect() as db:
            db.execute(
                """
                INSERT INTO food_overrides
                (name, meal_period, category, unit, active)
                VALUES (?, ?, ?, ?, 0)
                """,
                (
                    menu_item["name"],
                    menu_item["meal_period"],
                    menu_item["category"],
                    menu_item["unit"]
                )
            )

    return {"message": f"{name} deactivated successfully."}