
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ==========================================
# 1. FILE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

PREDICTION_FILE = BASE_DIR / "reports" / "test_predictions.csv"

REPORT_DIR = BASE_DIR / "reports"
GRAPH_DIR = REPORT_DIR / "diagnostics"

GRAPH_DIR.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. LOAD TEST PREDICTIONS
# ==========================================

df = pd.read_csv(PREDICTION_FILE)

df["Date"] = pd.to_datetime(df["Date"])

df["Error"] = (
    df["Actual_Preparation"] - df["Predicted_Preparation"]
)

df["Absolute_Error"] = df["Error"].abs()

print("Prediction dataset shape:", df.shape)

# ==========================================
# 3. ANALYSE EACH MODEL SEPARATELY
# ==========================================

all_summaries = []

for unit in ["pieces", "kg"]:

    unit_df = df[
        df["Measurement_Unit"] == unit
    ].copy()

    if unit_df.empty:
        print(f"No prediction records found for {unit}.")
        continue

    print("\n")
    print("=" * 50)
    print(f"{unit.upper()} MODEL DIAGNOSTICS")
    print("=" * 50)

    # ======================================
    # 4. OVERALL MODEL PERFORMANCE
    # ======================================

    mae = mean_absolute_error(
        unit_df["Actual_Quantity"],
        unit_df["Predicted_Quantity"]
    )

    rmse = np.sqrt(
        mean_squared_error(
            unit_df["Actual_Quantity"],
            unit_df["Predicted_Quantity"]
        )
    )

    r2 = r2_score(
        unit_df["Actual_Quantity"],
        unit_df["Predicted_Quantity"]
    )

    print("\nMODEL PERFORMANCE")

    print(f"MAE  : {mae:.4f}")
    print(f"RMSE : {rmse:.4f}")
    print(f"R2   : {r2:.4f}")

    # ======================================
    # 5. ERROR ANALYSIS
    # ======================================

    print("\nERROR ANALYSIS")

    print(
        "Average error:",
        round(unit_df["Error"].mean(), 2)
    )

    print(
        "Average absolute error:",
        round(unit_df["Absolute_Error"].mean(), 2)
    )

    print(
        "Maximum error:",
        round(unit_df["Absolute_Error"].max(), 2)
    )

    print(
        "Minimum error:",
        round(unit_df["Absolute_Error"].min(), 2)
    )

    # ======================================
    # 6. FOOD ITEM WISE PERFORMANCE
    # ======================================

    food_performance = (
        unit_df.groupby("Food_Item")
        .apply(
            lambda group: pd.Series({
                "Records": len(group),
                "MAE": mean_absolute_error(
                    group["Actual_Quantity"],
                    group["Predicted_Quantity"]
                ),
                "RMSE": np.sqrt(
                    mean_squared_error(
                        group["Actual_Quantity"],
                        group["Predicted_Quantity"]
                    )
                ),
                "Actual_Average": group["Actual_Quantity"].mean(),
                "Predicted_Average": group["Predicted_Quantity"].mean()
            }),
            include_groups=False
        )
        .reset_index()
    )

    food_performance = food_performance.sort_values(
        by="MAE",
        ascending=False
    )

    food_performance.to_csv(
        REPORT_DIR / f"food_item_performance_{unit}.csv",
        index=False
    )

    print("\nFOOD ITEM WISE PERFORMANCE")

    print(food_performance.to_string(index=False))

    # ======================================
    # 7. MEAL PERIOD WISE PERFORMANCE
    # ======================================

    meal_performance = (
        unit_df.groupby("Meal_Type")
        .apply(
            lambda group: pd.Series({
                "Records": len(group),
                "MAE": mean_absolute_error(
                    group["Actual_Quantity"],
                    group["Predicted_Quantity"]
                ),
                "RMSE": np.sqrt(
                    mean_squared_error(
                        group["Actual_Quantity"],
                        group["Predicted_Quantity"]
                    )
                )
            }),
            include_groups=False
        )
        .reset_index()
    )

    meal_performance.to_csv(
        REPORT_DIR / f"meal_performance_{unit}.csv",
        index=False
    )

    print("\nMEAL PERIOD WISE PERFORMANCE")

    print(meal_performance.to_string(index=False))

    # ======================================
    # 8. LARGEST PREDICTION ERRORS
    # ======================================

    largest_errors = unit_df.sort_values(
        by="Absolute_Error",
        ascending=False
    ).head(20)

    largest_errors.to_csv(
        REPORT_DIR / f"largest_prediction_errors_{unit}.csv",
        index=False
    )

    print("\nTOP 20 LARGEST PREDICTION ERRORS")

    print(
        largest_errors[
            [
                "Date",
                "Food_Item",
                "Meal_Type",
                "Actual_Quantity",
                "Predicted_Quantity",
                "Absolute_Error"
            ]
        ].to_string(index=False)
    )

    # ======================================
    # 9. ACTUAL VS PREDICTED GRAPH
    # ======================================

    plt.figure(figsize=(8, 6))

    plt.scatter(
        unit_df["Actual_Quantity"],
        unit_df["Predicted_Quantity"],
        alpha=0.5
    )

    minimum = min(
        unit_df["Actual_Quantity"].min(),
        unit_df["Predicted_Quantity"].min()
    )

    maximum = max(
        unit_df["Actual_Quantity"].max(),
        unit_df["Predicted_Quantity"].max()
    )

    plt.plot(
        [minimum, maximum],
        [minimum, maximum],
        linestyle="--"
    )

    plt.xlabel(f"Actual Quantity ({unit})")
    plt.ylabel(f"Predicted Quantity ({unit})")
    plt.title(f"Actual vs Predicted Food Quantity - {unit}")

    plt.tight_layout()

    plt.savefig(
        GRAPH_DIR / f"actual_vs_predicted_{unit}.png",
        dpi=300
    )

    plt.close()

    # ======================================
    # 10. RESIDUAL DISTRIBUTION GRAPH
    # ======================================

    plt.figure(figsize=(8, 6))

    plt.hist(
        unit_df["Error"],
        bins=30,
        edgecolor="black"
    )

    plt.axvline(
        0,
        linestyle="--"
    )

    plt.xlabel(f"Prediction Error ({unit})")
    plt.ylabel("Frequency")
    plt.title(f"Prediction Error Distribution - {unit}")

    plt.tight_layout()

    plt.savefig(
        GRAPH_DIR / f"error_distribution_{unit}.png",
        dpi=300
    )

    plt.close()

    # ======================================
    # 11. FOOD ITEM MAE GRAPH
    # ======================================

    plot_data = food_performance.sort_values(
        by="MAE",
        ascending=True
    )

    plt.figure(figsize=(10, 7))

    plt.barh(
        plot_data["Food_Item"],
        plot_data["MAE"]
    )

    plt.xlabel(f"Mean Absolute Error ({unit})")
    plt.ylabel("Food Item")
    plt.title(f"Prediction Error by Food Item - {unit}")

    plt.tight_layout()

    plt.savefig(
        GRAPH_DIR / f"food_item_mae_{unit}.png",
        dpi=300
    )

    plt.close()

    # ======================================
    # 12. SAVE DIAGNOSTIC SUMMARY
    # ======================================

    summary = {
        "Measurement_Unit": unit,
        "Records": len(unit_df),
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "Average_Error": unit_df["Error"].mean(),
        "Maximum_Absolute_Error": unit_df["Absolute_Error"].max(),
        "Minimum_Absolute_Error": unit_df["Absolute_Error"].min()
    }

    all_summaries.append(summary)


# ==========================================
# 13. SAVE COMBINED DIAGNOSTIC SUMMARY
# ==========================================

summary_df = pd.DataFrame(all_summaries)

summary_df.to_csv(
    REPORT_DIR / "diagnostic_summary.csv",
    index=False
)

# ==========================================
# 14. FINAL OUTPUT
# ==========================================

print("\n")
print("=" * 50)
print("BOTH MODEL DIAGNOSTICS COMPLETED")
print("=" * 50)

print("\nDIAGNOSTIC SUMMARY")

print(summary_df.to_string(index=False))

print("\nGenerated reports:")
print("- diagnostic_summary.csv")
print("- food_item_performance_pieces.csv")
print("- food_item_performance_kg.csv")
print("- meal_performance_pieces.csv")
print("- meal_performance_kg.csv")
print("- largest_prediction_errors_pieces.csv")
print("- largest_prediction_errors_kg.csv")

print("\nGenerated graphs:")
print("- actual_vs_predicted_pieces.png")
print("- actual_vs_predicted_kg.png")
print("- error_distribution_pieces.png")
print("- error_distribution_kg.png")
print("- food_item_mae_pieces.png")
print("- food_item_mae_kg.png")

print("\nGraph folder:", GRAPH_DIR)
print("Report folder:", REPORT_DIR)
