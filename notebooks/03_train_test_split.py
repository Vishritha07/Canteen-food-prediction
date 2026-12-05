
import pandas as pd
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load dataset
dataset_path = BASE_DIR / "dataset" / "Canteen_Dataset.xlsx"
df = pd.read_csv(dataset_path, sep="\t")

# Convert Date column
df["Date"] = pd.to_datetime(df["Date"])

# Extract date features
df["Day"] = df["Date"].dt.day
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.day_of_week

# Sort records by date
df = df.sort_values("Date").reset_index(drop=True)

# Find the date for the 80% split
unique_dates = sorted(df["Date"].unique())
split_index = int(len(unique_dates) * 0.8)
split_date = unique_dates[split_index]

# Split into training and testing data
train_data = df[df["Date"] < split_date]
test_data = df[df["Date"] >= split_date]

# Select input features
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

# Select target
y_train = train_data["Waste_Weight_kg"]
y_test = test_data["Waste_Weight_kg"]

# Display results
print("Chronological 80:20 Split Completed!")
print("\nSplit date:", split_date)

print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))

print("\nTraining percentage:",
      round(len(X_train) / len(df) * 100, 2), "%")

print("Testing percentage:",
      round(len(X_test) / len(df) * 100, 2), "%")

print("\nTraining date range:",
      train_data["Date"].min(), "to", train_data["Date"].max())

print("Testing date range:",
      test_data["Date"].min(), "to", test_data["Date"].max())

print("\nTraining input shape:", X_train.shape)
print("Testing input shape:", X_test.shape)
