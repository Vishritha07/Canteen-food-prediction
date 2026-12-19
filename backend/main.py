
from datetime import date as Date
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.schemas import PredictionRequest
from backend.model_loader import (
    load_model_artifacts,
    load_dataset_metadata,
    load_menu_metadata
)
from backend.prediction import predict_food_quantity
from backend import persistence


# --------------------------------------------------
# APP INITIALIZATION
# --------------------------------------------------

app = FastAPI(
    title="Canteen Food Prediction API",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

try:
    models, feature_columns = load_model_artifacts()
    metadata = load_dataset_metadata()
    menu_items = load_menu_metadata(metadata["food_details"])
    persistence.initialize()

except Exception as exc:
    raise RuntimeError(
        f"Could not initialize prediction backend: {exc}"
    )


# --------------------------------------------------
# REQUEST SCHEMAS
# --------------------------------------------------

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


# Retained for compatibility with the old daily-record format.
class LegacyDailySave(BaseModel):
    prediction_id: int | None = None
    date: Date
    meal_period: str
    food_item: str
    unit: str
    prepared_quantity: float = Field(ge=0)
    sold_quantity: float = Field(ge=0)
    wasted_quantity: float = Field(ge=0)


class DailyFoodEntry(BaseModel):
    food_item: str
    quantity_available: float | None = Field(default=None, ge=0)

    outcome: Literal["Normal", "Wastage", "Demand"] = "Normal"

    quantity_wasted: float = Field(default=0, ge=0)
    quantity_demand: float = Field(default=0, ge=0)


class DailySave(BaseModel):
    date: Date
    event_type: str = "None"
    exam_type: str = "None"
    entries: list[DailyFoodEntry] = Field(default_factory=list)
    delete_food_items: list[str] = Field(default_factory=list)


class FoodSave(BaseModel):
    name: str = Field(min_length=1)
    meal_period: Literal["Breakfast", "Lunch", "Snacks"]
    category: Literal["Prepared Food", "Made to Order", "Prepacked"]
    unit: Literal["kg", "pieces"]


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def validate_daily_metadata(event_type, exam_type):
    if event_type not in metadata["event_types"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid event type."
        )

    if exam_type not in metadata["exam_types"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid exam type."
        )


def get_original_menu_item(food_name):
    """
    Find a food in the original menu.

    Daily records include the original menu even if a food
    has been deactivated in the admin menu.
    """

    return next(
        (
            item for item in menu_items
            if item["name"].lower() == food_name.lower()
        ),
        None
    )


# --------------------------------------------------
# BASIC AND PREDICTION ENDPOINTS
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Canteen Food Prediction API is running."
    }


@app.get("/api/options")
def options():
    return metadata


@app.post("/api/predict")
def predict(request: PredictionRequest):
    try:
        if request.food_item not in metadata["food_details"]:
            raise ValueError(
                "Food item is not supported by the trained model."
            )

        details = metadata["food_details"][request.food_item]

        if request.meal_type not in details.get("meal_types", []):
            raise ValueError(
                "This food item is not available for the selected meal period."
            )

        if request.event_type not in metadata["event_types"]:
            raise ValueError("Invalid event type.")

        if request.exam_type not in metadata["exam_types"]:
            raise ValueError("Invalid exam type.")

        if request.product_type not in details["product_types"]:
            raise ValueError("Invalid food category.")

        return predict_food_quantity(
            request,
            models,
            feature_columns,
            metadata["food_details"]
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Prediction failed: {exc}"
        )


# --------------------------------------------------
# PREDICTION HISTORY
# --------------------------------------------------

@app.post("/api/predictions")
def save_prediction(item: PredictionSave):
    data = item.model_dump()

    data["date"] = item.date.isoformat()
    data["weekday"] = item.date.strftime("%A")

    data["potential_excess"] = max(
        0,
        item.planned_quantity - item.predicted_quantity
    )

    prediction_id = persistence.insert_prediction(data)

    return {
        "id": prediction_id,
        **data
    }


@app.get("/api/predictions")
def get_predictions():
    return persistence.rows("""
        SELECT *
        FROM predictions
        ORDER BY date DESC, id DESC
    """)


# --------------------------------------------------
# NEW DAILY RECORDS
# --------------------------------------------------

@app.post("/api/daily-records")
def save_daily(item: DailySave):

    validate_daily_metadata(
        item.event_type,
        item.exam_type
    )

    record_date = item.date.isoformat()

    # Validate every entry before saving anything.
    validated_entries = []

    for entry in item.entries:

        # Ignore rows where the user has not entered a quantity.
        if entry.quantity_available is None:
            continue

        menu_item = get_original_menu_item(entry.food_item)

        if not menu_item:
            raise HTTPException(
                status_code=400,
                detail=f"{entry.food_item} is not in the original menu."
            )

        if entry.outcome == "Normal":
            if entry.quantity_wasted > 0 or entry.quantity_demand > 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"{entry.food_item}: Normal cannot have wastage or demand."
                )

        elif entry.outcome == "Wastage":
            if entry.quantity_demand > 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"{entry.food_item}: Wastage and demand cannot both be entered."
                )

            if entry.quantity_wasted > entry.quantity_available:
                raise HTTPException(
                    status_code=400,
                    detail=f"{entry.food_item}: Wastage cannot exceed prepared quantity."
                )

        elif entry.outcome == "Demand":
            if entry.quantity_wasted > 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"{entry.food_item}: Wastage and demand cannot both be entered."
                )

        actual_preparation = (
            entry.quantity_available
            - entry.quantity_wasted
            + entry.quantity_demand
        )

        validated_entries.append({
            "date": record_date,
            "food_item": menu_item["name"],
            "quantity_available": entry.quantity_available,
            "quantity_wasted": entry.quantity_wasted,
            "quantity_demand": entry.quantity_demand,
            "actual_preparation": actual_preparation
        })

    # Save event and exam details once for the selected date.
    persistence.save_daily_date(
        record_date,
        item.event_type,
        item.exam_type
    )

    # Insert new entries or update existing entries.
    for entry_data in validated_entries:
        persistence.upsert_daily_food_entry(entry_data)

    # Remove entries explicitly cleared by the user.
    for food_name in item.delete_food_items:
        if not get_original_menu_item(food_name):
            raise HTTPException(
                status_code=400,
                detail=f"{food_name} is not in the original menu."
            )

        persistence.delete_daily_food_entry(
            record_date,
            get_original_menu_item(food_name)["name"]
        )

    return {
        "message": "Daily records saved successfully.",
        "date": record_date,
        "saved_entries": len(validated_entries)
    }


@app.get("/api/daily-records")
def get_daily(date: Date | None = None):

    # Without a date, preserve the old endpoint's response.
    if date is None:
        return persistence.rows("""
            SELECT *
            FROM daily_records
            ORDER BY date DESC, id DESC
        """)

    record_date = date.isoformat()

    date_details = persistence.get_daily_date(record_date)

    saved_entries = persistence.get_daily_food_entries(
        record_date
    )

    entries_by_name = {
        entry["food_item"]: entry
        for entry in saved_entries
    }

    # Return every original menu item, including unentered rows.
    daily_items = []

    for menu_item in menu_items:
        food_name = menu_item["name"]
        saved = entries_by_name.get(food_name)

        daily_items.append({
            **menu_item,
            "quantity_available": (
                saved["quantity_available"] if saved else None
            ),
            "quantity_wasted": (
                saved["quantity_wasted"] if saved else 0
            ),
            "quantity_demand": (
                saved["quantity_demand"] if saved else 0
            ),
            "actual_preparation": (
                saved["actual_preparation"] if saved else None
            ),
            "recorded": saved is not None
        })

    return {
        "date": record_date,
        "weekday": date.strftime("%A"),
        "event_type": (
            date_details["event_type"] if date_details else "None"
        ),
        "exam_type": (
            date_details["exam_type"] if date_details else "None"
        ),
        "entries": daily_items
    }


# --------------------------------------------------
# OLD RECORDS ENDPOINT
# --------------------------------------------------

@app.get("/api/records")
def get_records():
    return persistence.rows("""
        SELECT
            p.*,
            d.id AS daily_record_id,
            d.prepared_quantity,
            d.sold_quantity,
            d.wasted_quantity
        FROM predictions p
        LEFT JOIN daily_records d
        ON d.prediction_id = p.id
        ORDER BY p.date DESC, p.id DESC
    """)


# --------------------------------------------------
# FOOD MENU ENDPOINTS
# --------------------------------------------------

@app.get("/api/food-items")
def get_food_items():

    overrides = persistence.rows(
        "SELECT * FROM food_overrides"
    )

    by_name = {
        item["name"]: item
        for item in overrides
    }

    merged = []

    for original in menu_items:
        item = original.copy()

        override = by_name.get(item["name"])

        if override:
            item["active"] = bool(override["active"])

        if item["active"]:
            merged.append(item)

    # Include admin-added foods that are not in the original dataset.
    original_names = {
        item["name"] for item in menu_items
    }

    for override in overrides:
        if (
            override["name"] not in original_names
            and override["active"]
        ):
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

    existing_menu_item = next(
        (
            food for food in menu_items
            if food["name"].lower() == name.lower()
        ),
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
        db.execute("""
            INSERT INTO food_overrides
            (name, meal_period, category, unit, active)
            VALUES (?, ?, ?, ?, 1)
        """, (
            name,
            item.meal_period,
            item.category,
            item.unit
        ))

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

    menu_item = next(
        (
            item for item in menu_items
            if item["name"] == name
        ),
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
            db.execute("""
                INSERT INTO food_overrides
                (name, meal_period, category, unit, active)
                VALUES (?, ?, ?, ?, 0)
            """, (
                menu_item["name"],
                menu_item["meal_period"],
                menu_item["category"],
                menu_item["unit"]
            ))

    return {
        "message": f"{name} deactivated successfully."
    }
