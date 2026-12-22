
import csv
from datetime import date as Date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas import PredictionRequest
from backend.model_loader import (
    load_model_artifacts,
    load_attendance_estimator,
    load_dataset_metadata,
    load_menu_metadata
)
from backend.prediction import predict_food_quantity
from backend.quantity_analysis import calculate_quantity_outcome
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
        "http://127.0.0.1:5173",
        "https://canteen-food-frontend.onrender.com"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

try:
    models, feature_columns = load_model_artifacts()
    attendance_estimator = load_attendance_estimator()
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
    unit: Literal["kg", "pieces"]
    planned_quantity: float = Field(ge=0, allow_inf_nan=False)
    predicted_quantity: float = Field(ge=0, allow_inf_nan=False)
    final_quantity: float = Field(ge=0, allow_inf_nan=False)
    event_type: str = "None"
    exam_type: str = "None"

    @model_validator(mode="after")
    def validate_piece_quantities(self):
        if self.unit == "pieces" and any(
            not value.is_integer()
            for value in (
                self.planned_quantity,
                self.predicted_quantity,
                self.final_quantity,
            )
        ):
            raise ValueError("Piece quantities must be whole numbers.")
        return self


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
    prediction_id: int | None = Field(default=None, ge=1)
    quantity_available: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )

    outcome: Literal["Normal", "Wastage", "Demand"] = "Normal"

    quantity_wasted: float = Field(default=0, ge=0, allow_inf_nan=False)
    quantity_demand: float = Field(default=0, ge=0, allow_inf_nan=False)


class DailySave(BaseModel):
    model_config = ConfigDict(extra="forbid")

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

        attendance_estimates, estimation_level = (
            attendance_estimator.estimate_with_level(
                request.date,
                request.event_type,
                request.exam_type,
            )
        )
        response = predict_food_quantity(
            request,
            models,
            feature_columns,
            metadata["food_details"],
            attendance_estimates,
        )
        response["attendance_estimates"] = attendance_estimates
        response["attendance_estimation_level"] = estimation_level
        return response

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
def save_daily(item: DailySave | LegacyDailySave):
    if isinstance(item, LegacyDailySave):
        data = item.model_dump()
        data["date"] = item.date.isoformat()
        daily_id = persistence.insert_daily(data)
        return {"id": daily_id, **data}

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
            if entry.prediction_id is not None:
                raise HTTPException(
                    status_code=400,
                    detail="A quantity is required for a linked prediction."
                )
            continue

        menu_item = get_original_menu_item(entry.food_item)

        if not menu_item:
            raise HTTPException(
                status_code=400,
                detail=f"{entry.food_item} is not in the original menu."
            )

        quantity_wasted = entry.quantity_wasted
        quantity_demand = entry.quantity_demand
        quantity_excess = 0.0

        if entry.prediction_id is not None:
            prediction_record = persistence.get_prediction(
                entry.prediction_id
            )
            if prediction_record is None:
                raise HTTPException(
                    status_code=400,
                    detail="The linked prediction does not exist."
                )
            if (
                prediction_record["date"] != record_date
                or prediction_record["food_item"] != menu_item["name"]
            ):
                raise HTTPException(
                    status_code=400,
                    detail="The prediction date or food item does not match."
                )
            if (
                prediction_record["unit"] == "pieces"
                and not entry.quantity_available.is_integer()
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Piece quantities must be whole numbers."
                )

            if entry.quantity_wasted > 0 or entry.quantity_demand > 0:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Demand and excess are calculated from the saved "
                        "prediction; do not submit them manually."
                    )
                )

            required_quantity = float(
                prediction_record["predicted_quantity"]
            )
            outcome = calculate_quantity_outcome(
                required_quantity,
                entry.quantity_available,
            )
            quantity_demand = outcome["quantity_demand"]
            quantity_excess = outcome["quantity_excess"]
            quantity_wasted = 0.0
        else:
            if (
                menu_item["unit"] == "pieces"
                and not entry.quantity_available.is_integer()
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Piece quantities must be whole numbers."
                )
            if entry.outcome == "Normal":
                if quantity_wasted > 0 or quantity_demand > 0:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"{entry.food_item}: Normal cannot have "
                            "wastage or demand."
                        )
                    )
            elif entry.outcome == "Wastage":
                if quantity_demand > 0:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"{entry.food_item}: Wastage and demand "
                            "cannot both be entered."
                        )
                    )
                if quantity_wasted > entry.quantity_available:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"{entry.food_item}: Wastage cannot exceed "
                            "prepared quantity."
                        )
                    )
            elif entry.outcome == "Demand" and quantity_wasted > 0:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"{entry.food_item}: Wastage and demand "
                        "cannot both be entered."
                    )
                )

        validated_entries.append({
            "date": record_date,
            "food_item": menu_item["name"],
            "quantity_available": entry.quantity_available,
            "quantity_wasted": quantity_wasted,
            "quantity_demand": quantity_demand,
            "quantity_excess": quantity_excess,
            "actual_preparation": entry.quantity_available,
        })

    for food_name in item.delete_food_items:
        if not get_original_menu_item(food_name):
            raise HTTPException(
                status_code=400,
                detail=f"{food_name} is not in the original menu."
            )

    saved_ids = persistence.save_daily_entries(
        record_date,
        item.event_type,
        item.exam_type,
        validated_entries,
        [
            get_original_menu_item(food_name)["name"]
            for food_name in item.delete_food_items
        ],
    )

    return {
        "message": "Daily records saved successfully.",
        "date": record_date,
        "saved_entries": len(validated_entries),
        "entry_ids": saved_ids,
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
            "quantity_excess": (
                saved["quantity_excess"] if saved else 0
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
            COALESCE(dfe.actual_preparation, d.prepared_quantity)
                AS prepared_quantity,
            d.sold_quantity,
            COALESCE(dfe.quantity_wasted, d.wasted_quantity)
                AS wasted_quantity,
            dfe.quantity_available,
            dfe.quantity_demand,
            dfe.quantity_excess
        FROM predictions p
        LEFT JOIN daily_records d
        ON d.prediction_id = p.id
        LEFT JOIN daily_food_entries dfe
        ON dfe.date = p.date AND dfe.food_item = p.food_item
        ORDER BY p.date DESC, p.id DESC
    """)



# --------------------------------------------------
# HISTORICAL RECORDS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
HISTORICAL_DATASET_FILE = (
    BASE_DIR / "dataset" / "food_preparation_training_dataset.csv"
)


def load_historical_dataset():
    """
    Read the original historical CSV without changing or writing to it.
    The CSV is the source of truth for the original historical records.
    """

    if not HISTORICAL_DATASET_FILE.exists():
        raise RuntimeError(
            "Historical dataset not found: "
            f"{HISTORICAL_DATASET_FILE}"
        )

    records = []

    with HISTORICAL_DATASET_FILE.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as dataset_file:
        reader = csv.DictReader(dataset_file)

        required_columns = {
            "Date",
            "Day",
            "Meal_Type",
            "Event_Type",
            "Exam_Type",
            "Food_Item",
            "Product_Type",
            "Historical_Popularity",
            "Quantity_Available",
            "Measurement_Unit",
            "Actual_Preparation"
        }

        missing_columns = required_columns - set(reader.fieldnames or [])

        if missing_columns:
            raise RuntimeError(
                "Historical dataset is missing columns: "
                + ", ".join(sorted(missing_columns))
            )

        for row in reader:
            parsed_date = datetime.strptime(
                row["Date"].strip(),
                "%d-%m-%Y"
            ).date()

            records.append({
                "date": parsed_date.isoformat(),
                "day": row["Day"].strip(),
                "meal_type": row["Meal_Type"].strip(),
                "event_type": row["Event_Type"].strip() or "-",
                "exam_type": row["Exam_Type"].strip() or "-",
                "food_item": row["Food_Item"].strip(),
                "product_type": row["Product_Type"].strip(),
                "historical_popularity": (
                    row["Historical_Popularity"].strip() or "-"
                ),
                "quantity_available": (
                    row["Quantity_Available"].strip() or "-"
                ),
                "measurement_unit": row["Measurement_Unit"].strip(),
                "actual_preparation": (
                    row["Actual_Preparation"].strip() or "-"
                )
            })

    return records


@app.get("/api/historical-records")
def get_historical_records(
    page: int = 1,
    page_size: int = 100
):
    """
    Return original CSV history plus daily records after the CSV date range.

    Original CSV rows are read-only. New daily records are read from PostgreSQL.
    """

    if page < 1:
        raise HTTPException(
            status_code=400,
            detail="Page must be 1 or greater."
        )

    if page_size < 1 or page_size > 500:
        raise HTTPException(
            status_code=400,
            detail="Page size must be between 1 and 500."
        )

    try:
        historical_records = load_historical_dataset()

        if not historical_records:
            raise RuntimeError("The historical dataset is empty.")

        latest_historical_date = max(
            Date.fromisoformat(record["date"])
            for record in historical_records
        )

        # Read daily date metadata and saved food quantities from PostgreSQL.
        saved_daily_rows = persistence.rows("""
            SELECT
                dd.date,
                dd.event_type,
                dd.exam_type,
                dfe.food_item,
                dfe.quantity_available,
                dfe.actual_preparation
            FROM daily_dates AS dd
            LEFT JOIN daily_food_entries AS dfe
                ON dfe.date = dd.date
            ORDER BY dd.date ASC, dfe.food_item ASC
        """)

        daily_dates = {}

        for saved_row in saved_daily_rows:
            saved_date = Date.fromisoformat(saved_row["date"])

            daily_dates.setdefault(
                saved_date,
                {
                    "event_type": saved_row["event_type"] or "-",
                    "exam_type": saved_row["exam_type"] or "-",
                    "entries": {}
                }
            )

            if saved_row["food_item"]:
                daily_dates[saved_date]["entries"][
                    saved_row["food_item"]
                ] = saved_row

        # Use the original menu only. Admin-added menu items are not part
        # of the original historical dataset.
        original_menu = menu_items

        # Reuse the latest historical popularity value for each original
        # food item when displaying dates after the CSV ends.
        popularity_by_food = {}

        for record in historical_records:
            popularity_by_food[record["food_item"]] = (
                record["historical_popularity"]
            )

        latest_daily_date = max(
            daily_dates.keys(),
            default=latest_historical_date
        )

        end_date = max(Date.today(), latest_daily_date)

        # Add one row per original menu item for each date after the
        # historical CSV ends. Unentered quantities remain "-".
        current_date = latest_historical_date + timedelta(days=1)

        while current_date <= end_date:
            date_data = daily_dates.get(current_date, {
                "event_type": "-",
                "exam_type": "-",
                "entries": {}
            })

            for menu_item in original_menu:
                food_name = menu_item["name"]
                saved_entry = date_data["entries"].get(food_name)

                historical_records.append({
                    "date": current_date.isoformat(),
                    "day": current_date.strftime("%A"),
                    "meal_type": menu_item["meal_period"],
                    "event_type": date_data["event_type"],
                    "exam_type": date_data["exam_type"],
                    "food_item": food_name,
                    "product_type": menu_item["category"],
                    "historical_popularity": (
                        popularity_by_food.get(food_name, "-")
                    ),
                    "quantity_available": (
                        saved_entry["quantity_available"]
                        if saved_entry
                        and saved_entry["quantity_available"] is not None
                        else "-"
                    ),
                    "measurement_unit": menu_item["unit"],
                    "actual_preparation": (
                        saved_entry["actual_preparation"]
                        if saved_entry
                        and saved_entry["actual_preparation"] is not None
                        else "-"
                    )
                })

            current_date += timedelta(days=1)

        # Newest records appear first.
        historical_records.sort(
            key=lambda record: (
                record["date"],
                record["food_item"]
            ),
            reverse=True
        )

        total_records = len(historical_records)
        total_pages = (
            (total_records + page_size - 1) // page_size
            if total_records else 0
        )

        start_index = (page - 1) * page_size
        end_index = start_index + page_size

        return {
            "records": historical_records[start_index:end_index],
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not load historical records: {exc}"
        )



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
        "SELECT * FROM food_overrides WHERE LOWER(name) = LOWER(%s)",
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
            VALUES (%s, %s, %s, %s, TRUE)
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
        "SELECT * FROM food_overrides WHERE name = %s",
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
                "UPDATE food_overrides SET active = FALSE WHERE name = %s",
                (name,)
            )

    else:
        with persistence.connect() as db:
            db.execute("""
                INSERT INTO food_overrides
                (name, meal_period, category, unit, active)
                VALUES (%s, %s, %s, %s, FALSE)
            """, (
                menu_item["name"],
                menu_item["meal_period"],
                menu_item["category"],
                menu_item["unit"]
            ))

    return {
        "message": f"{name} deactivated successfully."
    }
