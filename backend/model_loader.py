
from pathlib import Path
import joblib
import pandas as pd

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models"
DATASET_PATH = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"


def load_model_artifacts():
    """Load both trained models and their feature columns."""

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

    return {
        "pieces": pieces_model,
        "kg": kg_model
    }, {
        "pieces": list(pieces_features),
        "kg": list(kg_features)
    }


def load_dataset_metadata():
    """Read valid food items, units and category options."""

    df = pd.read_csv(DATASET_PATH)

    required_columns = [
        "Food_Item",
        "Measurement_Unit",
        "Meal_Type",
        "Event_Type",
        "Exam_Type",
        "Product_Type"
    ]

    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns in preprocessed dataset: {missing}"
        )

    # Convert category values to strings and handle blanks.
    for column in required_columns:
        df[column] = (
            df[column]
            .fillna("None")
            .astype(str)
            .str.strip()
            .replace("", "None")
        )

    # Map each food item to its measurement unit and product types.
    food_details = {}

    for food_item, group in df.groupby("Food_Item"):
        units = group["Measurement_Unit"].unique().tolist()

        if len(units) != 1 or units[0] not in ["pieces", "kg"]:
            raise ValueError(
                f"Invalid measurement unit for {food_item}: {units}"
            )

        food_details[food_item] = {
            "measurement_unit": units[0],
            "product_types": sorted(
                group["Product_Type"].unique().tolist()
            )
        }

    return {
        "food_details": food_details,
        "meal_types": sorted(df["Meal_Type"].unique().tolist()),
        "event_types": sorted(df["Event_Type"].unique().tolist()),
        "exam_types": sorted(df["Exam_Type"].unique().tolist())
    }
