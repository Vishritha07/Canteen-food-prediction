
import pandas as pd
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline

from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import (
    RandomForestRegressor,
    ExtraTreesRegressor,
    GradientBoostingRegressor
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

BASE_DIR = Path(__file__).resolve().parents[1]

# Load dataset
df = pd.read_csv(
    BASE_DIR / "dataset" / "Canteen_Dataset.xlsx",
    sep="\t"
)

# Date preprocessing
df["Date"] = pd.to_datetime(df["Date"])
df["Day"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.day_of_week

df = df.sort_values("Date").reset_index(drop=True)

# Chronological 80:20 split
unique_dates = sorted(df["Date"].unique())
split_index = int(len(unique_dates) * 0.8)
split_date = unique_dates[split_index]

train = df[df["Date"] < split_date]
test = df[df["Date"] >= split_date]

features = [
    "Day", "Month", "DayOfWeek",
    "Meal", "Canteen_Section", "Food_Category"
]

X_train = train[features]
X_test = test[features]

y_train = train["Waste_Weight_kg"]
y_test = test["Waste_Weight_kg"]

# Preprocessing
preprocessor = ColumnTransformer([
    (
        "categorical",
        OneHotEncoder(handle_unknown="ignore"),
        ["Meal", "Canteen_Section", "Food_Category"]
    ),
    (
        "numeric",
        "passthrough",
        ["Day", "Month", "DayOfWeek"]
    )
])

# Models to compare
models = {
    "Linear Regression": LinearRegression(),

    "Decision Tree": DecisionTreeRegressor(
        max_depth=5,
        random_state=42
    ),

    "Random Forest": RandomForestRegressor(
        n_estimators=100,
        random_state=42,
        n_jobs=-1
    ),

    "Extra Trees": ExtraTreesRegressor(
        n_estimators=100,
        random_state=42,
        n_jobs=-1
    ),

    "Gradient Boosting": GradientBoostingRegressor(
        n_estimators=100,
        learning_rate=0.05,
        max_depth=2,
        random_state=42
    )
}

results = []

for name, algorithm in models.items():

    pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("model", algorithm)
    ])

    pipeline.fit(X_train, y_train)

    predictions = pipeline.predict(X_test)

    mae = mean_absolute_error(y_test, predictions)
    rmse = mean_squared_error(y_test, predictions) ** 0.5
    r2 = r2_score(y_test, predictions)

    results.append({
        "Model": name,
        "MAE": round(mae, 3),
        "RMSE": round(rmse, 3),
        "R2": round(r2, 3)
    })

# Display comparison
results_df = pd.DataFrame(results)
results_df = results_df.sort_values("MAE")

print("\n===== MODEL COMPARISON =====")
print(results_df.to_string(index=False))

# Save results
reports_dir = BASE_DIR / "reports"
reports_dir.mkdir(exist_ok=True)

results_df.to_csv(
    reports_dir / "model_comparison.csv",
    index=False
)

print("\nComparison saved in reports/model_comparison.csv")
