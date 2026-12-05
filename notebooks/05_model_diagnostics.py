
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "dataset" / "Canteen_Dataset.xlsx",
    sep="\t"
)

df["Date"] = pd.to_datetime(df["Date"])

print("\n===== WASTAGE STATISTICS =====")
print(df["Waste_Weight_kg"].describe())

print("\n===== AVERAGE WASTAGE BY MEAL =====")
print(
    df.groupby("Meal")["Waste_Weight_kg"]
    .agg(["mean", "min", "max", "count"])
)

print("\n===== AVERAGE WASTAGE BY CANTEEN SECTION =====")
print(
    df.groupby("Canteen_Section")["Waste_Weight_kg"]
    .agg(["mean", "min", "max", "count"])
)

print("\n===== AVERAGE WASTAGE BY FOOD CATEGORY =====")
print(
    df.groupby("Food_Category")["Waste_Weight_kg"]
    .agg(["mean", "min", "max", "count"])
)

print("\n===== DAILY AVERAGE WASTAGE =====")
daily = df.groupby("Date")["Waste_Weight_kg"].mean()
print(daily.to_string())

print("\n===== TRAINING AND TESTING TARGET COMPARISON =====")

unique_dates = sorted(df["Date"].unique())
split_index = int(len(unique_dates) * 0.8)
split_date = unique_dates[split_index]

train = df[df["Date"] < split_date]
test = df[df["Date"] >= split_date]

print("Training mean:", round(train["Waste_Weight_kg"].mean(), 3))
print("Testing mean:", round(test["Waste_Weight_kg"].mean(), 3))

print("Training standard deviation:",
      round(train["Waste_Weight_kg"].std(), 3))

print("Testing standard deviation:",
      round(test["Waste_Weight_kg"].std(), 3))
