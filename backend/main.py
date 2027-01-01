from datetime import date as Date
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

from backend import persistence
from backend.model_loader import (
    load_attendance_estimator,
    load_dataset_metadata,
    load_menu_metadata,
    load_model_artifacts,
)
from backend.prediction import predict_food_quantity
from backend.schemas import PredictionRequest


app = FastAPI(title="Canteen Food Prediction API", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://canteen-food-frontend.onrender.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    models, feature_columns = load_model_artifacts()
    metadata = load_dataset_metadata()
    menu_items = load_menu_metadata(metadata["food_details"])
    attendance_estimator = load_attendance_estimator()
    persistence.initialize()
except Exception as exc:
    raise RuntimeError(f"Could not initialize prediction backend: {exc}")

class PredictionSave(BaseModel):
    date: Date
    meal_period: str
    food_item: str
    unit: Literal["kg", "pieces"]
    planned_quantity: float = Field(ge=0)
    predicted_quantity: float = Field(ge=0)
    event_type: str = "Normal"
    exam_type: str = "None"


class ConfirmFinalQuantity(BaseModel):
    final_quantity: float = Field(ge=0)


class PredictionOutcome(BaseModel):
    actual_wastage: Optional[float] = Field(default=None, ge=0)
    actual_unmet_demand: Optional[float] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_single_outcome(self):
        wastage = self.actual_wastage
        demand = self.actual_unmet_demand
        if wastage is not None and wastage <= 0:
            self.actual_wastage = None
        if demand is not None and demand <= 0:
            self.actual_unmet_demand = None
        wastage = self.actual_wastage
        demand = self.actual_unmet_demand
        if wastage is not None and demand is not None:
            raise ValueError(
                "Actual wastage and actual unmet demand cannot both be positive."
            )
        return self


class DailyEventSave(BaseModel):
    event_type: str = "Normal"
    exam_type: str = "None"


class FoodSave(BaseModel):
    name: str = Field(min_length=1)
    meal_period: Literal["Breakfast", "Lunch", "Snacks"]
    category: Literal["Prepared Food", "Made to Order", "Prepacked"]
    unit: Literal["kg", "pieces"]


@app.get("/")
def home():
    return {"message": "Canteen Food Prediction API is running."}


@app.get("/api/options")
def options():
    return metadata


@app.post("/api/predict")
def predict(request: PredictionRequest):
    try:
        submitted_event = "None" if request.event_type == "Normal" else request.event_type
        request.event_type = submitted_event
        if request.event_type == "None":
            request.exam_type = "None"

        if request.food_item not in metadata["food_details"]:
            raise ValueError("Food item is not supported by the trained model.")
        details = metadata["food_details"][request.food_item]
        if request.meal_type not in details.get("meal_types", []):
            raise ValueError("This food item is not available for the selected meal period.")
        if request.event_type not in metadata["event_types"]:
            raise ValueError("Invalid event type.")
        if request.exam_type not in metadata["exam_types"]:
            raise ValueError("Invalid exam type.")
        if request.product_type not in details["product_types"]:
            raise ValueError("Invalid food category.")
        attendance_estimates = attendance_estimator.estimate(
            request.date,
            request.event_type,
            request.exam_type,
        )

        return predict_food_quantity(
            request,
            models,
            feature_columns,
            metadata["food_details"],
            attendance_estimates,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}")


@app.post("/api/predictions")
def save_prediction(item: PredictionSave):
    data = item.model_dump()
    data["date"] = item.date.isoformat()
    data["weekday"] = item.date.strftime("%A")
    record = persistence.insert_prediction(data)
    return record


@app.get("/api/predictions")
def get_predictions(date: Optional[Date] = None):
    if date is not None:
        return persistence.rows(
            "SELECT * FROM predictions WHERE date=%s "
            "ORDER BY meal_period, food_item",
            (date.isoformat(),),
        )
    return persistence.rows(
        "SELECT * FROM predictions ORDER BY date DESC, meal_period, food_item"
    )


@app.patch("/api/predictions/{prediction_id}/confirm")
def confirm_prediction(prediction_id: int, item: ConfirmFinalQuantity):
    updated = persistence.confirm_final_quantity(
        prediction_id, item.final_quantity
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    return persistence.rows(
        "SELECT * FROM predictions WHERE id=%s", (prediction_id,)
    )[0]


@app.patch("/api/predictions/{prediction_id}/outcome")
def save_prediction_outcome(prediction_id: int, item: PredictionOutcome):
    wastage = item.actual_wastage
    demand = item.actual_unmet_demand
    updated = persistence.save_prediction_outcome(
        prediction_id, wastage, demand
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    return persistence.rows(
        "SELECT * FROM predictions WHERE id=%s", (prediction_id,)
    )[0]


@app.get("/api/daily-events/{date}")
def get_daily_event(date: Date):
    rows = persistence.rows(
        "SELECT * FROM daily_dates WHERE date=%s", (date.isoformat(),)
    )
    if not rows:
        return {"date": date.isoformat(), "event_type": "Normal", "exam_type": "None", "exists": False}
    event_type = rows[0]["event_type"]
    if event_type in ("None", "Normal"):
        event_type = "Normal"
    return {
        "date": rows[0]["date"],
        "event_type": event_type,
        "exam_type": rows[0]["exam_type"] if event_type == "Exam" else "None",
        "exists": True,
    }


@app.put("/api/daily-events/{date}")
def save_daily_event(date: Date, item: DailyEventSave):
    allowed_events = {"Normal", "Sports", "Cultural", "Exam"}
    if item.event_type not in allowed_events:
        raise HTTPException(status_code=400, detail="Invalid event type.")
    if item.event_type == "Exam" and item.exam_type not in metadata["exam_types"]:
        raise HTTPException(status_code=400, detail="Invalid exam type.")
    if item.event_type != "Exam":
        item.exam_type = "None"
    persistence.upsert_daily_event(
        date.isoformat(), item.event_type, item.exam_type
    )
    return {
        "date": date.isoformat(),
        "event_type": item.event_type,
        "exam_type": item.exam_type,
    }


@app.get("/api/overview")
def get_overview(date: Date):
    prediction_rows = persistence.rows(
        "SELECT * FROM predictions WHERE date=%s "
        "ORDER BY meal_period, food_item",
        (date.isoformat(),),
    )

    totals = {
        "kg": {
            "prepared": 0.0,
            "estimated_excess": 0.0,
            "unmet_demand": 0.0,
        },
        "pieces": {
            "prepared": 0.0,
            "estimated_excess": 0.0,
            "unmet_demand": 0.0,
        },
    }
    table = []

    for row in prediction_rows:
        unit = str(row["unit"]).lower()
        if unit not in totals:
            continue

        final_quantity = row["final_quantity"]
        wastage = row["actual_wastage"]
        unmet_demand = row["actual_unmet_demand"]

        if final_quantity is not None:
            totals[unit]["prepared"] += float(final_quantity)

        accuracy = "Pending"
        difference = None
        if final_quantity is not None:
            if wastage is not None:
                correct_preparation = float(final_quantity) - float(wastage)
                difference = float(row["predicted_quantity"]) - correct_preparation
            elif unmet_demand is not None:
                correct_preparation = float(final_quantity) + float(unmet_demand)
                difference = float(row["predicted_quantity"]) - correct_preparation

        if difference is not None:
            if difference > 1e-8:
                totals[unit]["estimated_excess"] += difference
                accuracy = f"{difference:g} excess"
            elif difference < -1e-8:
                unmet = abs(difference)
                totals[unit]["unmet_demand"] += unmet
                accuracy = f"{unmet:g} demand"
            else:
                accuracy = "Exact prediction"

        table.append(
            {
                "id": row["id"],
                "food_item": row["food_item"],
                "meal_period": row["meal_period"],
                "unit": unit,
                "predicted": row["predicted_quantity"],
                "actual_prepared": final_quantity,
                "actual_wastage": wastage,
                "actual_demand": unmet_demand,
                "prediction_accuracy": accuracy,
            }
        )

    return {"date": date.isoformat(), "totals": totals, "table": table}


@app.get("/api/records")
def get_records():
    return persistence.rows(
        "SELECT * FROM predictions ORDER BY date DESC, meal_period, food_item"
    )


@app.get("/api/food-items")
def get_food_items():
    overrides = persistence.rows("SELECT * FROM food_overrides")
    by_name = {item["name"]: item for item in overrides}
    merged = []

    for original in menu_items:
        item = original.copy()
        override = by_name.get(item["name"])
        if override:
            item["active"] = bool(override["active"])
        if item["active"]:
            merged.append(item)

    original_names = {item["name"] for item in menu_items}
    for override in overrides:
        if override["name"] not in original_names and override["active"]:
            merged.append(
                {
                    "name": override["name"],
                    "meal_period": override["meal_period"],
                    "category": override["category"],
                    "unit": override["unit"],
                    "active": True,
                    "model_supported": False,
                }
            )
    return merged


@app.post("/api/food-items")
def add_food(item: FoodSave):
    name = item.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Food name cannot be empty.")

    existing_menu_item = next(
        (food for food in menu_items if food["name"].lower() == name.lower()),
        None,
    )
    if existing_menu_item:
        raise HTTPException(
            status_code=400,
            detail="This food item already exists in the original menu.",
        )

    existing_override = persistence.rows(
        "SELECT * FROM food_overrides WHERE LOWER(name)=LOWER(%s)", (name,)
    )
    if existing_override:
        raise HTTPException(
            status_code=400,
            detail="This food item already exists.",
        )

    with persistence.connect() as db:
        db.execute(
            """
            INSERT INTO food_overrides
                (name, meal_period, category, unit, active)
            VALUES (%s, %s, %s, %s, 1)
            """,
            (name, item.meal_period, item.category, item.unit),
        )
    return {"message": "Food item added successfully."}


@app.patch("/api/food-items/{name}")
def deactivate_food(name: str):
    existing = persistence.rows(
        "SELECT * FROM food_overrides WHERE name=%s", (name,)
    )
    menu_item = next(
        (item for item in menu_items if item["name"] == name),
        None,
    )
    if not menu_item and not existing:
        raise HTTPException(status_code=404, detail="Food item not found.")

    if existing:
        with persistence.connect() as db:
            db.execute(
                "UPDATE food_overrides SET active=0 WHERE name=%s", (name,)
            )
    else:
        with persistence.connect() as db:
            db.execute(
                """
                INSERT INTO food_overrides
                    (name, meal_period, category, unit, active)
                VALUES (%s, %s, %s, %s, 0)
                """,
                (
                    menu_item["name"],
                    menu_item["meal_period"],
                    menu_item["category"],
                    menu_item["unit"],
                ),
            )
    return {"message": f"{name} deactivated successfully."}
