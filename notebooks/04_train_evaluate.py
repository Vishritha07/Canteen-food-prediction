
import pandas as pd
import numpy as np
import joblib

from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

# ==========================================
# 1. FILE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

TRAIN_FILE = BASE_DIR / "dataset" / "train_data.csv"
TEST_FILE = BASE_DIR / "dataset" / "test_data.csv"

MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. LOAD TRAIN AND TEST DATASETS
# ==========================================

train_df = pd.read_csv(TRAIN_FILE)
test_df = pd.read_csv(TEST_FILE)

print("Training dataset shape:", train_df.shape)
print("Testing dataset shape:", test_df.shape)

# ==========================================
# 3. DEFINE FEATURES AND TARGET
# ==========================================

feature_columns = [
    "DayOfMonth",
    "Month",
    "DayOfWeek",
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
    "Product_Type",
]

numeric_features = [
    "DayOfMonth",
    "Month",
    "DayOfWeek",
]

categorical_features = [
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
    "Product_Type",
]

target_column = "Quantity_Available"

required_columns = (
    feature_columns
    + ["Measurement_Unit", target_column]
)

for col in required_columns:
    if col not in train_df.columns:
        raise ValueError(
            f"Column missing from training data: {col}"
        )

    if col not in test_df.columns:
        raise ValueError(
            f"Column missing from testing data: {col}"
        )

# ==========================================
# 4. DEFINE MODEL TRAINING FUNCTION
# ==========================================

def train_and_evaluate(unit):

    print("\n")
    print("=" * 45)
    print(f"TRAINING {unit.upper()} MODEL")
    print("=" * 45)

    # Filter training and testing records by unit
    unit_train = train_df[
        train_df["Measurement_Unit"] == unit
    ].copy()

    unit_test = test_df[
        test_df["Measurement_Unit"] == unit
    ].copy()

    print("\nTraining rows:", len(unit_train))
    print("Testing rows:", len(unit_test))

    if unit_train.empty or unit_test.empty:
        raise ValueError(
            f"Training or testing data is empty for {unit}"
        )

    # Prepare features and target
    X_train = unit_train[feature_columns].copy()
    X_test = unit_test[feature_columns].copy()

    y_train = pd.to_numeric(
        unit_train[target_column],
        errors="coerce"
    )

    y_test = pd.to_numeric(
        unit_test[target_column],
        errors="coerce"
    )

    # Remove invalid target values
    train_valid = y_train.notna()
    test_valid = y_test.notna()

    X_train = X_train.loc[train_valid]
    y_train = y_train.loc[train_valid]

    X_test = X_test.loc[test_valid]
    y_test = y_test.loc[test_valid]

    if X_train.empty or X_test.empty:
        raise ValueError(
            f"No valid target values for {unit}"
        )

    # ======================================
    # 5. PREPROCESSING PIPELINE
    # ======================================

    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median"))
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore"))
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "numeric",
                numeric_transformer,
                numeric_features
            ),
            (
                "categorical",
                categorical_transformer,
                categorical_features
            ),
        ]
    )

    # ======================================
    # 6. RANDOM FOREST MODEL
    # ======================================

    random_forest = RandomForestRegressor(
        n_estimators=300,
        random_state=42,
        n_jobs=-1
    )

    model_pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", random_forest)
        ]
    )

    # ======================================
    # 7. TRAIN MODEL
    # ======================================

    print("\nTraining Random Forest model...")

    model_pipeline.fit(X_train, y_train)

    print("Training completed!")

    # ======================================
    # 8. MAKE PREDICTIONS
    # ======================================

    predictions = model_pipeline.predict(X_test)

    # ======================================
    # 9. EVALUATE MODEL
    # ======================================

    mae = mean_absolute_error(
        y_test,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(y_test, predictions)
    )

    r2 = r2_score(y_test, predictions)

    print("\n========== MODEL EVALUATION ==========")
    print(f"Measurement unit: {unit}")
    print(f"MAE  : {mae:.4f}")
    print(f"RMSE : {rmse:.4f}")
    print(f"R2   : {r2:.4f}")
    print("======================================")

    # ======================================
    # 10. SAVE EVALUATION METRICS
    # ======================================

    metrics = {
        "Measurement_Unit": unit,
        "Training_Rows": len(X_train),
        "Testing_Rows": len(X_test),
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    }

    # ======================================
    # 11. SAVE ACTUAL VS PREDICTED RESULTS
    # ======================================

    predictions_df = pd.DataFrame({
        "Date": unit_test.loc[test_valid, "Date"].values,
        "Measurement_Unit": unit,
        "Food_Item": unit_test.loc[test_valid, "Food_Item"].values,
        "Meal_Type": unit_test.loc[test_valid, "Meal_Type"].values,
        "Actual_Quantity": y_test.values,
        "Predicted_Quantity": predictions,
        "Difference": y_test.values - predictions
    })

    # ======================================
    # 12. SAVE FEATURE IMPORTANCE
    # ======================================

    trained_preprocessor = model_pipeline.named_steps[
        "preprocessor"
    ]

    trained_rf = model_pipeline.named_steps["model"]

    transformed_feature_names = (
        trained_preprocessor.get_feature_names_out()
    )

    importance_df = pd.DataFrame({
        "Feature": transformed_feature_names,
        "Importance": trained_rf.feature_importances_
    })

    importance_df = importance_df.sort_values(
        by="Importance",
        ascending=False
    )

    # ======================================
    # 13. SAVE MODEL AND FEATURE COLUMNS
    # ======================================

    model_file = (
        MODEL_DIR / f"food_preparation_{unit}_model.pkl"
    )

    feature_file = (
        MODEL_DIR / f"feature_columns_{unit}.pkl"
    )

    joblib.dump(model_pipeline, model_file)
    joblib.dump(feature_columns, feature_file)

    print("\nSaved model:", model_file)
    print("Saved feature columns:", feature_file)

    print("\nTop 10 important features:")
    print(importance_df.head(10).to_string(index=False))

    return (
        metrics,
        predictions_df,
        importance_df.assign(Measurement_Unit=unit)
    )


# ==========================================
# 14. TRAIN BOTH MODELS
# ==========================================

all_metrics = []
all_predictions = []
all_importance = []

for unit in ["pieces", "kg"]:

    metrics, predictions, importance = train_and_evaluate(unit)

    all_metrics.append(metrics)
    all_predictions.append(predictions)
    all_importance.append(importance)

# ==========================================
# 15. SAVE COMBINED REPORTS
# ==========================================

pd.DataFrame(all_metrics).to_csv(
    REPORT_DIR / "model_evaluation.csv",
    index=False
)

pd.concat(
    all_predictions,
    ignore_index=True
).to_csv(
    REPORT_DIR / "test_predictions.csv",
    index=False
)

pd.concat(
    all_importance,
    ignore_index=True
).to_csv(
    REPORT_DIR / "feature_importance.csv",
    index=False
)

# ==========================================
# 16. FINAL RESULTS
# ==========================================

print("\n")
print("=" * 45)
print("BOTH MODELS TRAINED SUCCESSFULLY")
print("=" * 45)

print("\nModel evaluation:")
print(pd.DataFrame(all_metrics).to_string(index=False))

print("\nSaved reports:")
print("- reports/model_evaluation.csv")
print("- reports/test_predictions.csv")
print("- reports/feature_importance.csv")

print("\nModel files:")
print("- models/food_preparation_pieces_model.pkl")
print("- models/food_preparation_kg_model.pkl")

print("\nModel development completed successfully!")
