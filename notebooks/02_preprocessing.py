
import pandas as pd
from pathlib import Path

# ==========================================
# 1. FILE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = BASE_DIR / "dataset" / "food_preparation_training_dataset.csv"
OUTPUT_FILE = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"

# ==========================================
# 2. LOAD ORIGINAL DATASET
# ==========================================

df = pd.read_csv(INPUT_FILE)

print("Original dataset shape:", df.shape)

# ==========================================
# 3. HANDLE DATE COLUMN
# ==========================================

df["Date"] = pd.to_datetime(
    df["Date"],
    format="%Y-%m-%d",
    errors="coerce"
)

invalid_dates = df["Date"].isna().sum()

if invalid_dates > 0:
    print(f"Removing {invalid_dates} rows with invalid dates.")

df = df.dropna(subset=["Date"])

# ==========================================
# 4. HANDLE TARGET COLUMN
# ==========================================

df["Quantity_Available"] = pd.to_numeric(
    df["Quantity_Available"],
    errors="coerce"
)

df = df.dropna(subset=["Quantity_Available"])

# ==========================================
# 5. FILTER ADVANCE-PREPARED FOOD ITEMS
# ==========================================

if "Measurement_Unit" not in df.columns:
    raise ValueError("Measurement_Unit column is missing.")

df["Measurement_Unit"] = (
    df["Measurement_Unit"]
    .astype("string")
    .str.strip()
    .str.lower()
)

# Keep only food items prepared in advance
df = df[
    df["Measurement_Unit"].isin(["pieces", "kg"])
].copy()

print("\nRows after filtering:", len(df))

print("\nMeasurement unit distribution:")
print(df["Measurement_Unit"].value_counts())

print("\nFood items retained:", df["Food_Item"].nunique())

# ==========================================
# 6. REMOVE DUPLICATE RECORDS
# ==========================================

before_duplicates = len(df)

df = df.drop_duplicates()

duplicates_removed = before_duplicates - len(df)

print("Duplicate rows removed:", duplicates_removed)

# ==========================================
# 7. EXTRACT DATE FEATURES
# ==========================================

df["DayOfMonth"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.day_of_week

# ==========================================
# 8. SELECT MODEL FEATURES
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

target_column = "Quantity_Available"

required_columns = (
    feature_columns
    + [target_column, "Measurement_Unit"]
)

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Required columns missing from dataset: {missing_columns}"
    )

# ==========================================
# 9. KEEP REQUIRED COLUMNS
# ==========================================

df = df[
    ["Date"]
    + feature_columns
    + ["Measurement_Unit", target_column]
].copy()

# ==========================================
# 10. HANDLE CATEGORICAL VALUES
# ==========================================

categorical_columns = [
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
    "Product_Type",
]

for col in categorical_columns:

    df[col] = (
        df[col]
        .astype("string")
        .str.strip()
        .fillna("None")
    )

    df[col] = df[col].replace("", "None")

# ==========================================
# 11. SORT DATA CHRONOLOGICALLY
# ==========================================

df = df.sort_values(
    by=["Date", "Food_Item"]
).reset_index(drop=True)

# ==========================================
# 12. SAVE PREPROCESSED DATASET
# ==========================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(OUTPUT_FILE, index=False)

# ==========================================
# 13. DISPLAY RESULTS
# ==========================================

print("\n===================================")
print("DATA PREPROCESSING COMPLETED")
print("===================================")

print("\nOriginal rows:", len(pd.read_csv(INPUT_FILE)))
print("Prepared rows:", len(df))
print("Prepared columns:", len(df.columns))

print("\nDate range:")
print(df["Date"].min(), "to", df["Date"].max())

print("\nNumber of unique dates:", df["Date"].nunique())

print("\nNumber of food items:", df["Food_Item"].nunique())

print("\nFood item distribution:")
print(df["Food_Item"].value_counts())

print("\nMeasurement unit distribution:")
print(df["Measurement_Unit"].value_counts())

print("\nSelected model features:")
for feature in feature_columns:
    print("-", feature)

print("\nPrediction target:", target_column)

print("\nMissing values:")
print(df.isnull().sum())

print("\nSaved file:")
print(OUTPUT_FILE)
