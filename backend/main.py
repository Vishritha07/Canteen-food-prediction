from datetime import date as Date
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from backend.schemas import PredictionRequest
from backend.model_loader import load_model_artifacts, load_dataset_metadata
from backend.prediction import predict_food_quantity
from backend import persistence

app = FastAPI(title="Canteen Food Prediction API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

try:
    models, feature_columns = load_model_artifacts()
    metadata = load_dataset_metadata()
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
    name: str
    meal_period: str
    category: str
    unit: str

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
    base=[]
    for name, details in metadata["food_details"].items():
        for meal in details.get("meal_types", []):
            base.append({"name":name,"meal_period":meal,"category":details["product_types"][0] if details["product_types"] else "Go-to-order","unit":details["measurement_unit"],"active":True,"model_supported":True})
    overrides = persistence.rows("SELECT * FROM food_overrides")
    by_name={x["name"]:x for x in overrides}
    merged=[]
    for item in base:
        override=by_name.get(item["name"])
        if override:
            item.update(meal_period=override["meal_period"],category=override["category"],unit=override["unit"],active=bool(override["active"]))
        if item["active"]: merged.append(item)
    return merged

@app.post("/api/food-items")
def add_food(item: FoodSave):
    with persistence.connect() as db:
        db.execute("INSERT OR REPLACE INTO food_overrides(name,meal_period,category,unit,active) VALUES(?,?,?,?,1)", (item.name,item.meal_period,item.category,item.unit))
    return {"message":"Food item saved. New items are administrative records and are not model-predictable until training data/model support is added."}

@app.patch("/api/food-items/{name}")
def deactivate_food(name: str):
    details = metadata["food_details"].get(name)
    if not details:
        raise HTTPException(status_code=404, detail="Food item not found.")
    meal = details.get("meal_types", ["Breakfast"])[0]
    category = details.get("product_types", ["Go-to-order"])[0]
    unit = details["measurement_unit"]
    with persistence.connect() as db:
        db.execute("INSERT INTO food_overrides(name,meal_period,category,unit,active) VALUES(?,?,?,?,0) ON CONFLICT(name) DO UPDATE SET active=0", (name, meal, category, unit))
    return {"message":"Food item deactivated."}
