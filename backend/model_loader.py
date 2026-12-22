
from pathlib import Path
import joblib
import pandas as pd

from backend.attendance_estimator import (
    ATTENDANCE_COLUMNS,
    HistoricalAttendanceEstimator,
    load_daily_attendance,
)

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"
ATTENDANCE_HISTORY_PATH = BASE_DIR / "dataset" / "daily_attendance_history.csv"
EXPECTED_FEATURE_COLUMNS = [
    "DayOfMonth",
    "Month",
    "DayOfWeek",
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
]
EXPECTED_ENHANCED_FEATURE_COLUMNS = (
    EXPECTED_FEATURE_COLUMNS + list(ATTENDANCE_COLUMNS)
)

# Preprocessed dataset used for ML metadata
DATASET_PATH = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"

# Original dataset used for the complete menu
MENU_DATASET_PATH = BASE_DIR / "dataset" / "food_preparation_training_dataset.csv"


def load_model_artifacts():
    pieces_model = joblib.load(
        MODEL_DIR / "food_preparation_pieces_model.pkl"
    )
    kg_model = joblib.load(
        MODEL_DIR / "food_preparation_kg_model.pkl"
    )

    pieces_features = joblib.load(
        MODEL_DIR / "feature_columns_pieces.pkl"
    )
    kg_features = joblib.load(
        MODEL_DIR / "feature_columns_kg.pkl"
    )

    for unit, model, features in (
        ("pieces", pieces_model, list(pieces_features)),
        ("kg", kg_model, list(kg_features)),
    ):
        if features not in (
            EXPECTED_FEATURE_COLUMNS,
            EXPECTED_ENHANCED_FEATURE_COLUMNS,
        ):
            raise ValueError(
                f"Unexpected {unit} model features: {features}"
            )

        model_input_count = getattr(model, "n_features_in_", None)
        if model_input_count != len(features):
            raise ValueError(
                f"The {unit} model expects {model_input_count} features, "
                f"but its feature list contains {len(features)}."
            )

    return (
        {"pieces": pieces_model, "kg": kg_model},
        {
            "pieces": list(pieces_features),
            "kg": list(kg_features)
        }
    )


def load_attendance_estimator():
    history = load_daily_attendance(ATTENDANCE_HISTORY_PATH)
    if history.empty:
        raise ValueError("Daily attendance history contains no records.")
    return HistoricalAttendanceEstimator(history)


def load_dataset_metadata():
    """Load metadata for foods supported by the trained ML models."""

    df = pd.read_csv(DATASET_PATH)

    required = [
        "Food_Item",
        "Measurement_Unit",
        "Meal_Type",
        "Event_Type",
        "Exam_Type",
        "Product_Type"
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(
            f"Missing columns in preprocessed dataset: {missing}"
        )

    for col in required:
        df[col] = (
            df[col]
            .fillna("None")
            .astype(str)
            .str.strip()
            .replace("", "None")
        )

    food_details = {}

    for name, group in df.groupby("Food_Item"):
        units = group["Measurement_Unit"].unique().tolist()

        if len(units) != 1 or units[0] not in ("pieces", "kg"):
            raise ValueError(
                f"Invalid measurement unit for {name}: {units}"
            )

        food_details[name] = {
            "measurement_unit": units[0],
            "product_types": sorted(
                group["Product_Type"].unique().tolist()
            ),
            "meal_types": sorted(
                group["Meal_Type"].unique().tolist()
            )
        }

    return {
        "food_details": food_details,
        "meal_types": sorted(df["Meal_Type"].unique().tolist()),
        "event_types": sorted(df["Event_Type"].unique().tolist()),
        "exam_types": sorted(df["Exam_Type"].unique().tolist())
    }


def load_menu_metadata(model_food_details):
    """
    Load all menu items from the original dataset.

    model_supported is True only when the food is supported
    by the trained ML models.
    """

    df = pd.read_csv(MENU_DATASET_PATH)

    required = [
        "Food_Item",
        "Measurement_Unit",
        "Meal_Type",
        "Product_Type"
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(
            f"Missing columns in original dataset: {missing}"
        )

    for col in required:
        df[col] = (
            df[col]
            .fillna("None")
            .astype(str)
            .str.strip()
            .replace("", "None")
        )

    # Get unique food + meal + category + unit combinations.
    menu_df = df[
        ["Food_Item", "Meal_Type", "Product_Type", "Measurement_Unit"]
    ].drop_duplicates()

    menu_items = []

    for _, row in menu_df.iterrows():
        name = row["Food_Item"]
        meal = row["Meal_Type"]
        category = row["Product_Type"]
        unit = row["Measurement_Unit"]

        if unit not in ("pieces", "kg"):
            raise ValueError(
                f"Invalid measurement unit for {name}: {unit}"
            )

        model_details = model_food_details.get(name)

        # Confirm that the exact menu combination is supported.
        model_supported = (
            model_details is not None
            and meal in model_details["meal_types"]
            and category in model_details["product_types"]
            and unit == model_details["measurement_unit"]
        )

        menu_items.append({
            "name": name,
            "meal_period": meal,
            "category": category,
            "unit": unit,
            "active": True,
            "model_supported": model_supported
        })

    return menu_items
