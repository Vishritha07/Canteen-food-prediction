
import pandas as pd
from pathlib import Path

# Project folder
BASE_DIR = Path(__file__).resolve().parents[1]

# Load dataset
dataset_path = BASE_DIR / "dataset" / "Canteen_Dataset.xlsx"
df = pd.read_csv(dataset_path, sep="\t")

# Convert Date column into datetime format
df["Date"] = pd.to_datetime(df["Date"])

# Extract date-related features
df["Day"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.dayofweek

# Select input features
X = df[
    [
        "Day",
        "Month",
        "DayOfWeek",
        "Meal",
        "Canteen_Section",
        "Food_Category"
    ]
]

# Select target variable
y = df["Waste_Weight_kg"]

# Display results
print("Preprocessing completed!")
print("\nInput features:")
print(X.head())

print("\nTarget values:")
print(y.head())

print("\nInput shape:", X.shape)
print("Target shape:", y.shape)
print("\nMissing values in inputs:")
print(X.isnull().sum())
