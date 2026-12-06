

import pandas as pd
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load preprocessed dataset
dataset_path = BASE_DIR / "dataset" / "preprocessed_food_dataset.csv"
df = pd.read_csv(dataset_path)

# Convert Date column
df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

# Remove invalid dates and missing target values
df = df.dropna(subset=["Date", "Quantity_Available"])

# Sort records by date
df = df.sort_values("Date").reset_index(drop=True)

# Find unique dates
unique_dates = sorted(df["Date"].unique())

# Calculate 80:20 split
split_index = int(len(unique_dates) * 0.8)

if split_index == 0 or split_index >= len(unique_dates):
    raise ValueError("Not enough unique dates for train-test splitting.")

split_date = unique_dates[split_index]

# Split into training and testing data
train_data = df[df["Date"] < split_date].copy()
test_data = df[df["Date"] >= split_date].copy()

# Select input features
features = [
    col for col in df.columns
    if col not in ["Date", "Quantity_Available"]
]

X_train = train_data[features]
X_test = test_data[features]

# Select target variable
y_train = train_data["Quantity_Available"]
y_test = test_data["Quantity_Available"]

# Display results
print("\nChronological 80:20 Split Completed!")

print("\nSplit Date:", split_date)

print("\nTraining Records:", len(X_train))
print("Testing Records:", len(X_test))

print("\nTraining Percentage:",
      round(len(X_train) / len(df) * 100, 2), "%")

print("Testing Percentage:",
      round(len(X_test) / len(df) * 100, 2), "%")

print("\nTraining Date Range:",
      train_data["Date"].min(), "to", train_data["Date"].max())

print("\nTesting Date Range:",
      test_data["Date"].min(), "to", test_data["Date"].max())

print("\nTraining Input Shape:", X_train.shape)
print("Testing Input Shape:", X_test.shape)

# Save training and testing datasets
train_data.to_csv(
    BASE_DIR / "dataset" / "train_data.csv",
    index=False
)

test_data.to_csv(
    BASE_DIR / "dataset" / "test_data.csv",
    index=False
)

print("\nTraining and Testing datasets saved successfully!")
