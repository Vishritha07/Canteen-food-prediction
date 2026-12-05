
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import joblib
import pandas as pd

from schemas import PredictionInput

app = FastAPI(title="PlateWise Food Wastage Prediction API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "food_wastage_model.pkl"

model = joblib.load(MODEL_PATH)


@app.get("/")
def home():
    return {"message": "PlateWise Backend is running!"}


@app.post("/predict")
def predict(data: PredictionInput):

    prediction_date = pd.to_datetime(data.date)

    input_data = pd.DataFrame([{
        "Day": prediction_date.day,
        "Month": prediction_date.month,
        "DayOfWeek": prediction_date.day_of_week,
        "Meal": data.meal,
        "Canteen_Section": data.canteen_section,
        "Food_Category": data.food_category
    }])

    prediction = model.predict(input_data)[0]

    return {
        "predicted_wastage_kg": round(float(prediction), 2)
    }
