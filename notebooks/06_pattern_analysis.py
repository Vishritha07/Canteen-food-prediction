
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "dataset" / "Canteen_Dataset.xlsx",
    sep="\t"
)

# Group by meal, section and food category
grouped = df.groupby(
    ["Meal", "Canteen_Section", "Food_Category"]
)["Waste_Weight_kg"].agg(
    ["mean", "std", "min", "max", "count"]
).reset_index()

print("\n===== WASTAGE PATTERNS =====")
print(grouped.round(3).to_string(index=False))

# Check how much wastage changes within each combination
print("\n===== OVERALL VARIATION =====")
print("Average standard deviation:",
      round(grouped["std"].mean(), 3))

print("Number of combinations:", len(grouped))

print("\n===== SAMPLE RECORDS =====")
print(df[
    ["Meal", "Canteen_Section",
     "Food_Category", "Waste_Weight_kg"]
].head(15).to_string(index=False))
