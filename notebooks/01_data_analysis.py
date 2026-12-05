import pandas as pd

# Load dataset
df = pd.read_csv("dataset/Canteen_Dataset.xlsx", sep="\t")

# Display first records
print(df.head())

# Dataset information
print(df.info())

# Dataset dimensions
print("Shape:", df.shape)

# Missing values
print("Missing values:")
print(df.isnull().sum())

# Duplicate records
print("Duplicates:", df.duplicated().sum())

# Unique values
print("Meals:", df["Meal"].unique())

print("Sections:", df["Canteen_Section"].unique())

print("Food Categories:", df["Food_Category"].unique())

# Statistical summary
print(df.describe())