
import pandas as pd
import joblib

from pathlib import Path
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.dummy import DummyRegressor

# Project directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load dataset
dataset_path = BASE_DIR / "dataset" / "Canteen_Dataset.xlsx"
df = pd.read_csv(dataset_path, sep="\t")

# Date preprocessing
df["Date"] = pd.to_datetime(df["Date"])
df["Day"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.day_of_week

# Sort chronologically
df = df.sort_values("Date").reset_index(drop=True)

# Chronological 80:20 split
unique_dates = sorted(df["Date"].unique())
split_index = int(len(unique_dates) * 0.8)
split_date = unique_dates[split_index]

train_data = df[df["Date"] < split_date]
test_data = df[df["Date"] >= split_date]

# Input features and target
features = [
    "Day",
    "Month",
    "DayOfWeek",
    "Meal",
    "Canteen_Section",
    "Food_Category"
]

X_train = train_data[features]
X_test = test_data[features]

y_train = train_data["Waste_Weight_kg"]
y_test = test_data["Waste_Weight_kg"]

# Separate numeric and categorical features
numeric_features = ["Day", "Month", "DayOfWeek"]
categorical_features = [
    "Meal",
    "Canteen_Section",
    "Food_Category"
]

# Preprocessing for machine learning
preprocessor = ColumnTransformer(
    transformers=[
        ("categorical",
         OneHotEncoder(handle_unknown="ignore"),
         categorical_features),
        ("numeric", "passthrough", numeric_features)
    ]
)

# Random Forest model
random_forest = RandomForestRegressor(
    n_estimators=100,
    random_state=42,
    n_jobs=-1
)

# Complete ML pipeline
model = Pipeline(
    steps=[
        ("preprocessor", preprocessor),
        ("regressor", random_forest)
    ]
)

# Train model
print("Training Random Forest model...")
model.fit(X_train, y_train)

# Predict test data
predictions = model.predict(X_test)
# Compare actual and predicted wastage
comparison = pd.DataFrame({
    "Actual_Wastage_kg": y_test.values,
    "Predicted_Wastage_kg": predictions
})

comparison["Difference_kg"] = (
    comparison["Actual_Wastage_kg"]
    - comparison["Predicted_Wastage_kg"]
)

print("\n===== ACTUAL VS PREDICTED =====")
print(comparison.head(20).round(3).to_string(index=False))

# Save all test predictions
comparison.to_csv(
    BASE_DIR / "reports" / "test_predictions.csv",
    index=False
)

# Evaluate model
mae = mean_absolute_error(y_test, predictions)
mse = mean_squared_error(y_test, predictions)
rmse = mse ** 0.5
r2 = r2_score(y_test, predictions)

print("\n===== RANDOM FOREST MODEL EVALUATION =====")
print(f"MAE  : {mae:.3f} kg")
print(f"RMSE : {rmse:.3f} kg")
print(f"R²   : {r2:.3f}")

# Baseline model for comparison
baseline = DummyRegressor(strategy="mean")
baseline.fit(X_train, y_train)
baseline_predictions = baseline.predict(X_test)

baseline_mae = mean_absolute_error(y_test, baseline_predictions)

print("\n===== BASELINE COMPARISON =====")
print(f"Baseline MAE       : {baseline_mae:.3f} kg")
print(f"Random Forest MAE  : {mae:.3f} kg")

# Save trained model
models_dir = BASE_DIR / "models"
models_dir.mkdir(exist_ok=True)

model_path = models_dir / "food_wastage_model.pkl"
joblib.dump(model, model_path)

print("\nModel saved successfully!")
print("Location:", model_path)
