

import pandas as pd
from pathlib import Path

# Project folder
BASE_DIR = Path(__file__).resolve().parents[1]

# Load new dataset
dataset_path = BASE_DIR / "dataset" / "food_preparation_training_dataset.csv"
df = pd.read_csv(dataset_path)

# Clean column names
df.columns = df.columns.str.strip()

# Convert Date column
df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

# Extract date-related features
df["DayOfMonth"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.dayofweek

# Select input features
X = df[
    [
        "DayOfMonth",
        "Month",
        "DayOfWeek",
        "Meal_Type",
        "Event_Type",
        "Exam_Type",
        "Engineering_Attendance",
        "Engineering_Canteen_Visits",
        "Degree_Student_Visits",
        "PU_Student_Visits",
        "Diploma_Student_Visits",
        "Food_Item",
        "Product_Type",
        "Historical_Popularity",
        "Previous_Operating_Day_Quantity_Wasted"
    ]
].copy()

# Select target variable
y = df["Quantity_Available"].copy()

# Handle missing values
categorical_columns = X.select_dtypes(include=["object"]).columns

for column in categorical_columns:
    X[column] = X[column].fillna("Unknown")

numeric_columns = X.select_dtypes(include=["number"]).columns

for column in numeric_columns:
    X[column] = X[column].fillna(X[column].median())

# Encode categorical variables
X = pd.get_dummies(X, columns=categorical_columns, dtype=int)

# Remove records with missing target or invalid date
valid_rows = y.notna() & df["Date"].notna()

X = X.loc[valid_rows].reset_index(drop=True)
y = y.loc[valid_rows].reset_index(drop=True)
dates = df.loc[valid_rows, "Date"].reset_index(drop=True)

# Display results
print("\nPreprocessing Completed Successfully!")

print("\nInput Features:")
print(X.head())

print("\nTarget Values:")
print(y.head())

print("\nInput Shape:", X.shape)
print("Target Shape:", y.shape)

print("\nMissing Values in Inputs:")
print(X.isnull().sum().sum())

print("\nTarget Column: Quantity_Available")

# Save processed dataset
processed_dir = BASE_DIR / "dataset"
processed_dir.mkdir(exist_ok=True)

processed_df = X.copy()
processed_df.insert(0, "Date", dates)
processed_df["Quantity_Available"] = y

processed_df.to_csv(
    processed_dir / "preprocessed_food_dataset.csv",
    index=False
)

print("\nProcessed dataset saved successfully!")
