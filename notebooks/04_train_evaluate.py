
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
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit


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
# 2. MODEL FEATURES
# ==========================================

numeric_features = [
    "DayOfMonth",
    "Month",
    "DayOfWeek"
]

categorical_features = [
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item"
]

feature_columns = numeric_features + categorical_features

target_column = "Actual_Preparation"

# ==========================================
# 3. LOAD TRAINING AND TEST DATA
# ==========================================

train_df = pd.read_csv(TRAIN_FILE)
test_df = pd.read_csv(TEST_FILE)

print("Training dataset shape:", train_df.shape)
print("Testing dataset shape:", test_df.shape)

# ==========================================
# 4. VALIDATE REQUIRED COLUMNS
# ==========================================

required_columns = (
    ["Date", "Measurement_Unit"]
    + feature_columns
    + [target_column]
)

for dataset_name, dataset in [
    ("Training", train_df),
    ("Testing", test_df)
]:

    missing_columns = [
        col for col in required_columns
        if col not in dataset.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{dataset_name} dataset is missing columns: "
            f"{missing_columns}"
        )

train_df["Date"] = pd.to_datetime(train_df["Date"], errors="coerce")
test_df["Date"] = pd.to_datetime(test_df["Date"], errors="coerce")
if train_df["Date"].isna().any() or test_df["Date"].isna().any():
    raise ValueError("Training and testing data must contain valid dates.")
if set(train_df["Date"]).intersection(test_df["Date"]):
    raise ValueError("A date appears in both training and testing data.")
if train_df["Date"].max() >= test_df["Date"].min():
    raise ValueError("Training dates must precede all testing dates.")

# ==========================================
# 5. CHECK MISSING VALUES
# ==========================================

print("\nMissing values in training dataset:")
print(train_df[required_columns].isnull().sum())

print("\nMissing values in testing dataset:")
print(test_df[required_columns].isnull().sum())

# ==========================================
# 6. CLEAN DATE AND TARGET
# ==========================================

for dataset_name, dataset in [
    ("Training", train_df),
    ("Testing", test_df)
]:

    if dataset["Date"].isna().any():
        raise ValueError(
            f"Invalid dates found in {dataset_name} dataset."
        )

    dataset[target_column] = pd.to_numeric(
        dataset[target_column],
        errors="coerce"
    )

    if dataset[target_column].isna().any():
        raise ValueError(
            f"Missing or invalid target values in {dataset_name} dataset."
        )

    if dataset["Measurement_Unit"].isna().any():
        raise ValueError(
            f"Missing measurement units in {dataset_name} dataset."
        )

    invalid_units = set(dataset["Measurement_Unit"].unique()) - {
        "kg", "pieces"
    }

    if invalid_units:
        raise ValueError(
            f"Invalid measurement units in {dataset_name}: "
            f"{invalid_units}"
        )

# ==========================================
# 7. SEPARATE KG AND PIECES DATA
# ==========================================

train_kg = train_df[
    train_df["Measurement_Unit"] == "kg"
].copy()

test_kg = test_df[
    test_df["Measurement_Unit"] == "kg"
].copy()

train_pieces = train_df[
    train_df["Measurement_Unit"] == "pieces"
].copy()

test_pieces = test_df[
    test_df["Measurement_Unit"] == "pieces"
].copy()

print("\n===================================")
print("DATASET SEPARATION")
print("===================================")

print("\nKG records:")
print("Training:", len(train_kg))
print("Testing:", len(test_kg))

print("\nPieces records:")
print("Training:", len(train_pieces))
print("Testing:", len(test_pieces))

# ==========================================
# 8. CREATE RANDOM FOREST PIPELINE
# ==========================================

def create_model():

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
            ("numeric", numeric_transformer, numeric_features),
            ("categorical", categorical_transformer, categorical_features)
        ]
    )

    random_forest = RandomForestRegressor(
        random_state=42,
        n_jobs=-1
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", random_forest)
        ]
    )

# ==========================================
# 9. TRAIN AND EVALUATE FUNCTION
# ==========================================

all_metrics = []
all_predictions = []
all_feature_importance = []


def train_and_evaluate(
    unit,
    train_data,
    test_data
):

    print("\n===================================")
    print(f"TRAINING {unit.upper()} MODEL")
    print("===================================")

    if train_data.empty or test_data.empty:
        raise ValueError(
            f"Insufficient training or testing data for {unit}."
        )

    # ------------------------------
    # Prepare features and target
    # ------------------------------

    X_train = train_data[feature_columns].copy()
    X_test = test_data[feature_columns].copy()

    y_train = train_data[target_column]
    y_test = test_data[target_column]

    print("\nTraining records:", len(X_train))
    print("Testing records:", len(X_test))

    # ------------------------------
    # Create and train model
    # ------------------------------
    
    model = create_model()
    print("\nPreparing chronological validation folds...")
    unique_dates = np.sort(
        train_data["Date"].drop_duplicates().values
    )
    tscv = TimeSeriesSplit(n_splits=3)
    cv_splits = []
    for train_date_idx, val_date_idx in tscv.split(unique_dates):
        fold_train_dates = unique_dates[train_date_idx]
        fold_val_dates = unique_dates[val_date_idx]
        
        fold_train_idx = np.flatnonzero(
            train_data["Date"].isin(fold_train_dates).values
        )
        fold_val_idx = np.flatnonzero(
            train_data["Date"].isin(fold_val_dates).values
        )
        cv_splits.append((fold_train_idx, fold_val_idx))
    param_grid = {
        "model__n_estimators": [200, 300, 400],
        "model__max_depth": [None, 10, 20],
        "model__min_samples_split": [2, 5, 10],
        "model__min_samples_leaf": [1, 2, 4],
        "model__max_features": [0.7, 1.0]
    }

    print("\nTuning Random Forest parameters...")

    search = RandomizedSearchCV(
        estimator=model,
        param_distributions=param_grid,
        n_iter=12,
        scoring="neg_mean_absolute_error",
        cv=cv_splits,
        random_state=42,
        n_jobs=1,
        verbose=1
    )

    search.fit(X_train, y_train)

    model = search.best_estimator_

    print("\nBest parameters:")
    print(search.best_params_)

    print(
        "\nBest chronological validation MAE:",
        round(-search.best_score_, 4)
    )

    print("\nBest model training completed!")

    # ------------------------------
    # Make predictions
    # ------------------------------

    predictions = model.predict(X_test)

    # ------------------------------
    # Evaluate model
    # ------------------------------

    mae = mean_absolute_error(
        y_test,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_test,
            predictions
        )
    )

    r2 = r2_score(
        y_test,
        predictions
    )

    food_means = train_data.groupby("Food_Item")[target_column].mean()
    baseline_predictions = (
        test_data["Food_Item"]
        .map(food_means)
        .fillna(y_train.mean())
        .to_numpy()
    )
    baseline_mae = mean_absolute_error(y_test, baseline_predictions)
    baseline_rmse = np.sqrt(
        mean_squared_error(y_test, baseline_predictions)
    )
    baseline_r2 = r2_score(y_test, baseline_predictions)

    print("\n========== MODEL EVALUATION ==========")
    print("Measurement unit:", unit)
    print(f"MAE  : {mae:.4f}")
    print(f"RMSE : {rmse:.4f}")
    print(f"R2   : {r2:.4f}")
    print(
        "Training-only food-mean baseline:",
        f"MAE={baseline_mae:.4f}, RMSE={baseline_rmse:.4f}, "
        f"R2={baseline_r2:.4f}"
    )
    print("======================================")

    # ------------------------------
    # Store evaluation metrics
    # ------------------------------

    all_metrics.append({
        "Measurement_Unit": unit,
        "Training_Rows": len(X_train),
        "Testing_Rows": len(X_test),
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "Baseline_MAE": baseline_mae,
        "Baseline_RMSE": baseline_rmse,
        "Baseline_R2": baseline_r2
    })

    # ------------------------------
    # Save test predictions
    # ------------------------------

    predictions_df = test_data[
        [
            "Date",
            "Food_Item",
            "Meal_Type",
            "Event_Type",
            "Exam_Type"
        ]
    ].copy()

    predictions_df["Measurement_Unit"] = unit
    predictions_df["Actual_Preparation"] = y_test.values
    predictions_df["Predicted_Preparation"] = predictions

    predictions_df["Error"] = (
        predictions_df["Actual_Preparation"]
        - predictions_df["Predicted_Preparation"]
    )

    predictions_df["Absolute_Error"] = (
        predictions_df["Error"].abs()
    )

    all_predictions.append(predictions_df)

    # ------------------------------
    # Calculate feature importance
    # ------------------------------

    preprocessor = model.named_steps["preprocessor"]
    random_forest = model.named_steps["model"]

    transformed_feature_names = (
        preprocessor.get_feature_names_out()
    )

    importance_df = pd.DataFrame({
        "Feature": transformed_feature_names,
        "Importance": random_forest.feature_importances_
    })

    importance_df = importance_df.sort_values(
        by="Importance",
        ascending=False
    )

    importance_df["Measurement_Unit"] = unit

    all_feature_importance.append(importance_df)

    print("\nTop 10 Important Features:")

    print(
        importance_df[
            ["Feature", "Importance"]
        ].head(10).to_string(index=False)
    )

    # ------------------------------
    # Save trained model
    # ------------------------------

    model_file = (
        MODEL_DIR / f"food_preparation_{unit}_model.pkl"
    )

    joblib.dump(model, model_file)

    # Save updated feature-column list.
    feature_file = (
        MODEL_DIR / f"feature_columns_{unit}.pkl"
    )

    joblib.dump(feature_columns, feature_file)

    print("\nSaved model:", model_file)
    print("Saved feature columns:", feature_file)


# ==========================================
# 10. TRAIN KG MODEL
# ==========================================

train_and_evaluate(
    unit="kg",
    train_data=train_kg,
    test_data=test_kg
)

# ==========================================
# 11. TRAIN PIECES MODEL
# ==========================================

train_and_evaluate(
    unit="pieces",
    train_data=train_pieces,
    test_data=test_pieces
)

# ==========================================
# 12. SAVE EVALUATION REPORT
# ==========================================

metrics_df = pd.DataFrame(all_metrics)

metrics_df.to_csv(
    REPORT_DIR / "model_evaluation.csv",
    index=False
)

# ==========================================
# 13. SAVE TEST PREDICTIONS
# ==========================================

predictions_df = pd.concat(
    all_predictions,
    ignore_index=True
)

predictions_df.to_csv(
    REPORT_DIR / "test_predictions.csv",
    index=False
)

# ==========================================
# 14. SAVE FEATURE IMPORTANCE
# ==========================================

importance_df = pd.concat(
    all_feature_importance,
    ignore_index=True
)

importance_df.to_csv(
    REPORT_DIR / "feature_importance.csv",
    index=False
)

# ==========================================
# 15. DISPLAY FINAL RESULTS
# ==========================================

print("\n===================================")
print("TRAINING AND EVALUATION COMPLETED")
print("===================================")

print("\nMODEL EVALUATION:")

print(
    metrics_df.to_string(index=False)
)

print("\nTotal test predictions:", len(predictions_df))

print("\nSaved model files:")
print("- models/food_preparation_kg_model.pkl")
print("- models/food_preparation_pieces_model.pkl")

print("\nSaved feature files:")
print("- models/feature_columns_kg.pkl")
print("- models/feature_columns_pieces.pkl")

print("\nSaved report files:")
print("- reports/model_evaluation.csv")
print("- reports/test_predictions.csv")
print("- reports/feature_importance.csv")

print("\nModel development completed successfully!")
