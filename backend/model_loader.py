from pathlib import Path
import joblib
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"
DATASET_PATH = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"

def load_model_artifacts():
    pieces_model = joblib.load(MODEL_DIR / "food_preparation_pieces_model.pkl")
    kg_model = joblib.load(MODEL_DIR / "food_preparation_kg_model.pkl")
    pieces_features = joblib.load(MODEL_DIR / "feature_columns_pieces.pkl")
    kg_features = joblib.load(MODEL_DIR / "feature_columns_kg.pkl")
    return {"pieces": pieces_model, "kg": kg_model}, {"pieces": list(pieces_features), "kg": list(kg_features)}

def load_dataset_metadata():
    df = pd.read_csv(DATASET_PATH)
    required = ["Food_Item", "Measurement_Unit", "Meal_Type", "Event_Type", "Exam_Type", "Product_Type"]
    missing = [c for c in required if c not in df.columns]
    if missing: raise ValueError(f"Missing columns in preprocessed dataset: {missing}")
    for col in required:
        df[col] = df[col].fillna("None").astype(str).str.strip().replace("", "None")
    food_details = {}
    for name, group in df.groupby("Food_Item"):
        units = group["Measurement_Unit"].unique().tolist()
        if len(units) != 1 or units[0] not in ("pieces", "kg"):
            raise ValueError(f"Invalid measurement unit for {name}: {units}")
        food_details[name] = {
            "measurement_unit": units[0],
            "product_types": sorted(group["Product_Type"].unique().tolist()),
            "meal_types": sorted(group["Meal_Type"].unique().tolist())
        }
    return {"food_details": food_details,
            "meal_types": sorted(df["Meal_Type"].unique().tolist()),
            "event_types": sorted(df["Event_Type"].unique().tolist()),
            "exam_types": sorted(df["Exam_Type"].unique().tolist())}
