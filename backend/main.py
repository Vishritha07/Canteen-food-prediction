
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.schemas import PredictionRequest, PredictionResponse
from backend.model_loader import (
    load_model_artifacts,
    load_dataset_metadata
)
from backend.prediction import predict_food_quantity


app = FastAPI(
    title="Food Preparation Quantity Prediction API",
    description="Predict food preparation quantities using Random Forest models.",
    version="1.0.0"
)


# Allow requests from the React development server.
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


# Load models and dataset information.
try:
    models, feature_columns = load_model_artifacts()
    metadata = load_dataset_metadata()

    print("Both ML models loaded successfully.")
    print("Dataset metadata loaded successfully.")

except Exception as error:
    raise RuntimeError(
        f"Could not initialize the prediction backend: {error}"
    )


@app.get("/")
def home():
    return {
        "message": "Food Preparation Prediction API is running."
    }


@app.get("/api/options")
def get_options():
    """Return available food items and input categories."""

    return metadata


@app.post(
    "/api/predict",
    response_model=PredictionResponse
)
def predict(request: PredictionRequest):

    try:
        # Validate food item.
        if request.food_item not in metadata["food_details"]:
            raise ValueError("Invalid food item selected.")

        details = metadata["food_details"][request.food_item]

        # Validate meal type.
        if request.meal_type not in metadata["meal_types"]:
            raise ValueError("Invalid meal type selected.")

        # Validate event type.
        if request.event_type not in metadata["event_types"]:
            raise ValueError("Invalid event type selected.")

        # Validate exam type.
        if request.exam_type not in metadata["exam_types"]:
            raise ValueError("Invalid exam type selected.")

        # Validate product type for the selected food.
        if request.product_type not in details["product_types"]:
            raise ValueError(
                "Invalid product type for the selected food item."
            )

        result = predict_food_quantity(
            request,
            models,
            feature_columns,
            metadata["food_details"]
        )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Prediction failed: {str(error)}"
        )

