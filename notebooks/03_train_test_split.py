
import sys
import pandas as pd
from pathlib import Path

# ==========================================
# 1. FILE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.attendance_estimator import (
    add_walk_forward_attendance,
    load_daily_attendance,
)

INPUT_FILE = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"
ATTENDANCE_FILE = BASE_DIR / "dataset" / "daily_attendance_history.csv"
TRAIN_FILE = BASE_DIR / "dataset" / "train_data.csv"
TEST_FILE = BASE_DIR / "dataset" / "test_data.csv"

# ==========================================
# 2. LOAD PREPROCESSED DATASET
# ==========================================

df = pd.read_csv(INPUT_FILE)

df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

if df["Date"].isna().any():
    raise ValueError("Invalid dates found in preprocessed dataset.")

if not ATTENDANCE_FILE.is_file():
    raise FileNotFoundError(
        "Validated daily attendance history is missing. "
        "Run notebooks/02_preprocessing.py first."
    )

attendance_history = load_daily_attendance(ATTENDANCE_FILE)
original_row_count = len(df)
df = add_walk_forward_attendance(df, attendance_history)

print("Dataset shape:", df.shape)
print("Rows excluded without prior attendance:", original_row_count - len(df))
print(
    "Walk-forward attendance estimates added for",
    df["Date"].nunique(),
    "dates.",
)

# ==========================================
# 3. SORT BY DATE
# ==========================================

df = df.sort_values(
    by=["Date", "Food_Item"]
).reset_index(drop=True)

# ==========================================
# 4. SPLIT UNIQUE DATES
# ==========================================

unique_dates = sorted(df["Date"].unique())

split_index = int(len(unique_dates) * 0.80)

train_dates = unique_dates[:split_index]
test_dates = unique_dates[split_index:]

# ==========================================
# 5. CREATE TRAIN AND TEST DATA
# ==========================================

train_df = df[df["Date"].isin(train_dates)].copy()
test_df = df[df["Date"].isin(test_dates)].copy()

if train_df.empty or test_df.empty:
    raise ValueError("Chronological split produced an empty dataset.")

if set(train_df["Date"]).intersection(test_df["Date"]):
    raise ValueError("A date appears in both training and testing data.")

if train_df["Date"].max() >= test_df["Date"].min():
    raise ValueError("Training dates must precede all testing dates.")

# ==========================================
# 6. SAVE FILES
# ==========================================

TRAIN_FILE.parent.mkdir(parents=True, exist_ok=True)

train_df.to_csv(TRAIN_FILE, index=False)
test_df.to_csv(TEST_FILE, index=False)

# ==========================================
# 7. DISPLAY RESULTS
# ==========================================

print("\n===================================")
print("TRAIN-TEST SPLIT COMPLETED")
print("===================================")

print("\nTraining rows:", len(train_df))
print("Testing rows:", len(test_df))

print("\nTraining dates:", train_df["Date"].nunique())
print("Testing dates:", test_df["Date"].nunique())

print("\nTraining date range:")
print(train_df["Date"].min(), "to", train_df["Date"].max())

print("\nTesting date range:")
print(test_df["Date"].min(), "to", test_df["Date"].max())

print("\nSaved files:")
print(TRAIN_FILE)
print(TEST_FILE)
