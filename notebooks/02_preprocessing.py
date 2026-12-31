import sys
from pathlib import Path

import pandas as pd

# ==========================================
# 1. FILE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.attendance_estimator import extract_daily_attendance

INPUT_FILE = BASE_DIR / "dataset" / "food_preparation_training_dataset.csv"
OUTPUT_FILE = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"
ATTENDANCE_FILE = BASE_DIR / "dataset" / "daily_attendance_history.csv"

# ==========================================
# 2. FOOD ITEMS SUPPORTED BY ML
# ==========================================

KG_ITEMS = [
    "Fried Rice",
    "Gobi Manchurian",
    "Meals",
    "Noodles",
    "Pulao",
    "Sajjige-Avalakki"
]

PIECE_ITEMS = [
    "Ambade",
    "Bonde",
    "Buns",
    "Goli Bajje",
    "Idli",
    "Neeruli Bajje",
    "Puffs",
    "Samosa",
    "Sandwich",
    "Masala Dosa",
    "Plain Dosa",
    "Poori",
    "Set Dosa"
]

PREPARED_ITEMS = KG_ITEMS + PIECE_ITEMS

# ==========================================
# 3. MODEL FEATURES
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
# 4. LOAD ORIGINAL DATASET
# ==========================================

df = pd.read_csv(INPUT_FILE)

print("Original dataset shape:", df.shape)

daily_attendance = extract_daily_attendance(df)
daily_attendance.to_csv(ATTENDANCE_FILE, index=False)
print(
    "Saved validated daily attendance history:",
    len(daily_attendance),
    "dates to",
    ATTENDANCE_FILE,
)

required_columns = [
    "Date",
    "Day",
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
    "Product_Type",
    "Quantity_Available",
    "Quantity_Wasted",
    "Quantity_Demand",
    "Measurement_Unit",
    "Actual_Preparation"
]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns in original dataset: {missing_columns}"
    )

# ==========================================
# 5. CLEAN DATE
# ==========================================

df["Date"] = pd.to_datetime(
    df["Date"],
    format="%d-%m-%Y",
    errors="coerce"
)

df = df.dropna(subset=["Date"]).copy()

# ==========================================
# 6. CLEAN TEXT COLUMNS
# ==========================================

text_columns = [
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
    "Product_Type",
    "Measurement_Unit"
]

for col in text_columns:
    df[col] = (
        df[col]
        .fillna("None")
        .astype(str)
        .str.strip()
        .replace("", "None")
    )

df["Measurement_Unit"] = (
    df["Measurement_Unit"].str.lower()
)

# ==========================================
# 7. FILTER ADVANCE-PREPARED FOOD
# ==========================================

df = df[
    df["Food_Item"].isin(PREPARED_ITEMS)
].copy()

# Check the exact food-item list.
actual_items = set(df["Food_Item"].unique())
expected_items = set(PREPARED_ITEMS)

if actual_items != expected_items:
    raise ValueError(
        f"Prepared Food item mismatch.\n"
        f"Missing: {sorted(expected_items - actual_items)}\n"
        f"Unexpected: {sorted(actual_items - expected_items)}"
    )

# ==========================================
# 8. VALIDATE MEASUREMENT UNITS
# ==========================================

for item in KG_ITEMS:
    units = df.loc[
        df["Food_Item"] == item,
        "Measurement_Unit"
    ].unique()

    if len(units) != 1 or units[0] != "kg":
        raise ValueError(
            f"Incorrect measurement unit for {item}: {units}"
        )

for item in PIECE_ITEMS:
    units = df.loc[
        df["Food_Item"] == item,
        "Measurement_Unit"
    ].unique()

    if len(units) != 1 or units[0] != "pieces":
        raise ValueError(
            f"Incorrect measurement unit for {item}: {units}"
        )

# ==========================================
# 9. VALIDATE OUTCOME QUANTITIES
# ==========================================

outcome_columns = [
    "Quantity_Available",
    "Quantity_Wasted",
    "Quantity_Demand",
    "Actual_Preparation"
]

for col in outcome_columns:
    df[col] = pd.to_numeric(
        df[col],
        errors="coerce"
    )

if df[outcome_columns].isna().any().any():
    raise ValueError(
        "Missing or invalid numerical outcome values found."
    )

if (df[outcome_columns] < 0).any().any():
    raise ValueError(
        "Negative outcome quantities found."
    )

# Wastage and unmet demand must never both be positive.
both_positive = (
    (df["Quantity_Wasted"] > 0)
    & (df["Quantity_Demand"] > 0)
)

if both_positive.any():
    raise ValueError(
        f"{both_positive.sum()} rows have both wastage "
        "and demand greater than zero."
    )

# ==========================================
# 10. CALCULATE TARGET
# ==========================================

calculated_target = (
    df["Quantity_Available"]
    - df["Quantity_Wasted"]
    + df["Quantity_Demand"]
)

# Check the target already present in the original CSV.
target_difference = (
    df["Actual_Preparation"] - calculated_target
).abs()

if (target_difference > 0.001).any():
    raise ValueError(
        "Actual_Preparation does not match the agreed formula."
    )

df["Actual_Preparation"] = calculated_target

# ==========================================
# 11. EXTRACT DATE FEATURES
# ==========================================

df["DayOfMonth"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.day_of_week

# ==========================================
# 12. CONVERT NUMERICAL FEATURES
# ==========================================

for col in numeric_features:
    df[col] = pd.to_numeric(
        df[col],
        errors="coerce"
    )

# ==========================================
# 13. REMOVE EXACT DUPLICATES
# ==========================================

before = len(df)

df = df.drop_duplicates().copy()

print("Duplicate rows removed:", before - len(df))

# ==========================================
# 14. SELECT MODEL DATA
# ==========================================

selected_columns = (
    ["Date"]
    + feature_columns
    + ["Product_Type", "Measurement_Unit", target_column]
)

df = df[selected_columns].copy()

# ==========================================
# 15. SORT CHRONOLOGICALLY
# ==========================================

df = df.sort_values(
    by=["Date", "Food_Item"]
).reset_index(drop=True)

# ==========================================
# 16. SAVE PREPROCESSED DATASET
# ==========================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(
    OUTPUT_FILE,
    index=False
)

# ==========================================
# 17. DISPLAY RESULTS
# ==========================================

print("\n===================================")
print("PREPROCESSING COMPLETED")
print("===================================")

print("\nPrepared dataset shape:", df.shape)

print("\nDate range:")
print(df["Date"].min(), "to", df["Date"].max())

print("\nUnique dates:", df["Date"].nunique())

print("\nPrepared Food items:", df["Food_Item"].nunique())

print("\nFood item distribution:")
print(df["Food_Item"].value_counts())

print("\nMeasurement unit distribution:")
print(df["Measurement_Unit"].value_counts())

print("\nTarget statistics:")
print(
    df.groupby("Measurement_Unit")[
        "Actual_Preparation"
    ].describe()
)

print("\nSelected model features:")
for feature in feature_columns:
    print("-", feature)

print("\nTarget:", target_column)

print("\nMissing values:")
print(df.isnull().sum())

print("\nSaved file:")
print(OUTPUT_FILE)