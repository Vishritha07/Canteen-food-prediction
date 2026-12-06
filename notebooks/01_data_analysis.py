
import pandas as pd
from pathlib import Path

# Load dataset
BASE_DIR = Path(__file__).resolve().parents[1]
DATASET_PATH = BASE_DIR / "dataset" / "food_preparation_training_dataset.csv"

df = pd.read_csv(DATASET_PATH)

# Clean column names
df.columns = df.columns.str.strip().str.replace('\ufeff', '', regex=False)

# Display first records
print("\nFirst 5 Records:")
print(df.head())

# Dataset information
print("\nDataset Information:")
df.info()

# Dataset dimensions
print("\nDataset Shape:")
print("Rows and Columns:", df.shape)

# Column names
print("\nColumn Names:")
print(df.columns.tolist())

# Missing values
print("\nMissing Values:")
print(df.isnull().sum())

# Duplicate records
print("\nDuplicate Records:")
print(df.duplicated().sum())

# Unique values
print("\nDays:")
print(df["Day"].unique())

print("\nMeal Types:")
print(df["Meal_Type"].unique())

print("\nEvent Types:")
print(df["Event_Type"].unique())

print("\nExam Types:")
print(df["Exam_Type"].unique())

print("\nFood Items:")
print(df["Food_Item"].unique())

print("\nProduct Types:")
print(df["Product_Type"].unique())

print("\nHistorical Popularity:")
print(df["Historical_Popularity"].unique())

# Statistical summary
print("\nStatistical Summary:")
print(df.describe())

# Food preparation quantity summary
print("\nQuantity Available Summary:")
print(df["Quantity_Available"].describe())

# Food wastage summary
print("\nQuantity Wasted Summary:")
print(df["Quantity_Wasted"].describe())

# Date range
df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

print("\nDataset Date Range:")
print("Start Date:", df["Date"].min())
print("End Date:", df["Date"].max())

# Final message
print("\nData Analysis Completed Successfully!")
