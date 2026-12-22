import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pathlib import Path
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE_DIR / "reports"
GRAPH_DIR = REPORT_DIR / "diagnostics"
PREDICTION_FILE = REPORT_DIR / "test_predictions.csv"
EVALUATION_FILE = REPORT_DIR / "model_evaluation.csv"
IMPORTANCE_FILE = REPORT_DIR / "feature_importance.csv"
UNITS = ("kg", "pieces")
GROUPS = {
    "food_item": "Food_Item",
    "meal": "Meal_Type",
    "event": "Event_Type",
    "exam": "Exam_Type",
}


def _read_inputs():
    required_predictions = {
        "Date",
        "Food_Item",
        "Meal_Type",
        "Event_Type",
        "Exam_Type",
        "Measurement_Unit",
        "Actual_Preparation",
        "Predicted_Preparation",
    }
    predictions = pd.read_csv(PREDICTION_FILE)
    missing = required_predictions - set(predictions.columns)
    if missing:
        raise ValueError(
            f"Test predictions are missing columns: {sorted(missing)}"
        )

    for column in GROUPS.values():
        predictions[column] = (
            predictions[column].fillna("None").astype(str)
        )

    predictions["Date"] = pd.to_datetime(
        predictions["Date"], errors="coerce"
    )
    if predictions["Date"].isna().any():
        raise ValueError("Test predictions contain invalid dates.")

    for column in ("Actual_Preparation", "Predicted_Preparation"):
        predictions[column] = pd.to_numeric(
            predictions[column], errors="coerce"
        )
    if predictions[
        ["Actual_Preparation", "Predicted_Preparation"]
    ].isna().any().any():
        raise ValueError("Test predictions contain invalid quantities.")

    units = set(predictions["Measurement_Unit"].dropna().unique())
    if units != set(UNITS):
        raise ValueError(
            f"Expected both {UNITS} predictions; found {sorted(units)}."
        )

    evaluation = pd.read_csv(EVALUATION_FILE)
    required_evaluation = {
        "Measurement_Unit", "MAE", "RMSE", "R2",
        "Baseline_MAE", "Baseline_RMSE", "Baseline_R2",
    }
    missing = required_evaluation - set(evaluation.columns)
    if missing:
        raise ValueError(
            "Model evaluation report is missing baseline metrics: "
            f"{sorted(missing)}. Run notebooks/04_train_evaluate.py first."
        )

    importance = pd.read_csv(IMPORTANCE_FILE)
    if not {"Feature", "Importance", "Measurement_Unit"}.issubset(
        importance.columns
    ):
        raise ValueError("Feature importance report has an invalid schema.")

    return predictions, evaluation, importance


def _group_performance(data, group_column):
    results = []
    for value, group in data.groupby(group_column, dropna=False):
        actual = group["Actual_Preparation"]
        predicted = group["Predicted_Preparation"]
        results.append({
            group_column: value,
            "Records": len(group),
            "MAE": mean_absolute_error(actual, predicted),
            "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
            "Actual_Average": actual.mean(),
            "Predicted_Average": predicted.mean(),
        })
    return pd.DataFrame(results).sort_values(
        "MAE", ascending=False
    ).reset_index(drop=True)


def _save_group_outputs(unit_data, unit):
    results = {}
    for label, column in GROUPS.items():
        performance = _group_performance(unit_data, column)
        performance.to_csv(
            REPORT_DIR / f"{label}_performance_{unit}.csv",
            index=False,
        )
        results[label] = performance.assign(Measurement_Unit=unit)

        plot_data = performance.sort_values("MAE", ascending=True)
        height = max(4, min(12, 0.32 * len(plot_data)))
        plt.figure(figsize=(10, height))
        plt.barh(plot_data[column].astype(str), plot_data["MAE"])
        plt.xlabel(f"Mean Absolute Error ({unit})")
        plt.ylabel(column.replace("_", " "))
        plt.title(f"Test Prediction Error by {column.replace('_', ' ')} ({unit})")
        plt.tight_layout()
        plt.savefig(
            GRAPH_DIR / f"{label}_mae_{unit}.png",
            dpi=200,
        )
        plt.close()
    return results


def _save_unit_graphs(unit_data, unit, metrics, importance):
    actual = unit_data["Actual_Preparation"]
    predicted = unit_data["Predicted_Preparation"]
    error = actual - predicted

    plt.figure(figsize=(8, 6))
    plt.scatter(actual, predicted, alpha=0.55)
    lower = min(actual.min(), predicted.min())
    upper = max(actual.max(), predicted.max())
    plt.plot([lower, upper], [lower, upper], "k--", linewidth=1)
    plt.xlabel(f"Actual preparation ({unit})")
    plt.ylabel(f"Predicted preparation ({unit})")
    plt.title(f"Actual vs Predicted Preparation ({unit})")
    plt.tight_layout()
    plt.savefig(GRAPH_DIR / f"actual_vs_predicted_{unit}.png", dpi=200)
    plt.close()

    plt.figure(figsize=(8, 6))
    plt.scatter(predicted, error, alpha=0.55)
    plt.axhline(0, color="black", linestyle="--", linewidth=1)
    plt.xlabel(f"Predicted preparation ({unit})")
    plt.ylabel(f"Residual (actual - predicted, {unit})")
    plt.title(f"Residuals vs Predicted Preparation ({unit})")
    plt.tight_layout()
    plt.savefig(GRAPH_DIR / f"residuals_vs_predicted_{unit}.png", dpi=200)
    plt.close()

    unit_importance = importance[
        importance["Measurement_Unit"] == unit
    ].nlargest(20, "Importance").sort_values("Importance")
    plt.figure(figsize=(10, max(5, 0.3 * len(unit_importance))))
    plt.barh(
        unit_importance["Feature"].astype(str),
        unit_importance["Importance"],
    )
    plt.xlabel("Random Forest feature importance")
    plt.ylabel("Encoded feature")
    plt.title(f"Feature Importance ({unit})")
    plt.tight_layout()
    plt.savefig(GRAPH_DIR / f"feature_importance_{unit}.png", dpi=200)
    plt.close()

    for metric, baseline_metric in (
        ("MAE", "Baseline_MAE"),
        ("RMSE", "Baseline_RMSE"),
        ("R2", "Baseline_R2"),
    ):
        values = [metrics[metric], metrics[baseline_metric]]
        labels = ["Random Forest", "Food-item mean baseline"]
        plt.figure(figsize=(7, 5))
        bars = plt.bar(labels, values, color=["#587a54", "#a9b79e"])
        plt.ylabel(f"{metric} ({unit})" if metric != "R2" else "R²")
        plt.title(f"{metric} Comparison ({unit})")
        for bar, value in zip(bars, values):
            plt.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                f"{value:.3f}",
                ha="center",
                va="bottom",
            )
        plt.tight_layout()
        plt.savefig(
            GRAPH_DIR / f"{metric.lower()}_comparison_{unit}.png",
            dpi=200,
        )
        plt.close()


def _save_combined_graphs(predictions, grouped_reports):
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    for axis, unit in zip(axes, UNITS):
        unit_data = predictions[
            predictions["Measurement_Unit"] == unit
        ]
        actual = unit_data["Actual_Preparation"]
        predicted = unit_data["Predicted_Preparation"]
        lower = min(actual.min(), predicted.min())
        upper = max(actual.max(), predicted.max())
        axis.scatter(actual, predicted, alpha=0.5)
        axis.plot([lower, upper], [lower, upper], "k--", linewidth=1)
        axis.set_xlabel(f"Actual ({unit})")
        axis.set_ylabel(f"Predicted ({unit})")
        axis.set_title(unit)
    fig.suptitle("Actual vs Predicted Preparation by Unit")
    fig.tight_layout()
    fig.savefig(GRAPH_DIR / "actual_vs_predicted.png", dpi=200)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for axis, unit in zip(axes, UNITS):
        unit_errors = predictions.loc[
            predictions["Measurement_Unit"] == unit,
            "Error",
        ]
        axis.hist(unit_errors, bins=20, alpha=0.8)
        axis.axvline(0, color="black", linestyle="--", linewidth=1)
        axis.set_xlabel(f"Residual (actual - predicted, {unit})")
        axis.set_ylabel("Records")
        axis.set_title(unit)
    fig.suptitle("Prediction Error Distribution by Unit")
    fig.tight_layout()
    fig.savefig(GRAPH_DIR / "error_distribution.png", dpi=200)
    plt.close(fig)

    food_reports = pd.concat(
        grouped_reports["food_item"],
        ignore_index=True,
    )
    fig, axes = plt.subplots(1, 2, figsize=(14, 8))
    for axis, unit in zip(axes, UNITS):
        unit_report = food_reports[
            food_reports["Measurement_Unit"] == unit
        ].sort_values("MAE", ascending=True)
        axis.barh(
            unit_report["Food_Item"].astype(str),
            unit_report["MAE"],
        )
        axis.set_xlabel(f"Mean Absolute Error ({unit})")
        axis.set_title(unit)
    fig.suptitle("Test Prediction Error by Food Item and Unit")
    fig.tight_layout()
    fig.savefig(GRAPH_DIR / "food_item_mae.png", dpi=200)
    plt.close(fig)


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    predictions, evaluation, importance = _read_inputs()

    predictions["Error"] = (
        predictions["Actual_Preparation"]
        - predictions["Predicted_Preparation"]
    )
    predictions["Absolute_Error"] = predictions["Error"].abs()
    predictions.to_csv(PREDICTION_FILE, index=False)

    summaries = []
    grouped_reports = {label: [] for label in GROUPS}
    largest_error_reports = []
    for unit in UNITS:
        unit_data = predictions[
            predictions["Measurement_Unit"] == unit
        ].copy()
        if unit_data.empty:
            raise ValueError(f"No test predictions found for {unit}.")

        actual = unit_data["Actual_Preparation"]
        predicted = unit_data["Predicted_Preparation"]
        metrics_row = evaluation[
            evaluation["Measurement_Unit"] == unit
        ]
        if len(metrics_row) != 1:
            raise ValueError(
                f"Expected one evaluation row for {unit}."
            )
        metrics = metrics_row.iloc[0]

        if not np.isclose(
            mean_absolute_error(actual, predicted), metrics["MAE"]
        ) or not np.isclose(
            np.sqrt(mean_squared_error(actual, predicted)), metrics["RMSE"]
        ) or not np.isclose(
            r2_score(actual, predicted), metrics["R2"]
        ):
            raise ValueError(
                f"Test-prediction metrics disagree with model_evaluation.csv "
                f"for {unit}."
            )

        error = actual - predicted
        summaries.append({
            "Measurement_Unit": unit,
            "Records": len(unit_data),
            "MAE": metrics["MAE"],
            "RMSE": metrics["RMSE"],
            "R2": metrics["R2"],
            "Baseline_MAE": metrics["Baseline_MAE"],
            "Baseline_RMSE": metrics["Baseline_RMSE"],
            "Baseline_R2": metrics["Baseline_R2"],
            "Average_Error": error.mean(),
            "Maximum_Absolute_Error": error.abs().max(),
        })

        largest_errors = unit_data.sort_values(
            "Absolute_Error", ascending=False
        ).head(20)
        largest_errors.to_csv(
            REPORT_DIR / f"largest_prediction_errors_{unit}.csv",
            index=False,
        )
        largest_error_reports.append(largest_errors)

        unit_reports = _save_group_outputs(unit_data, unit)
        for label, report in unit_reports.items():
            grouped_reports[label].append(report)
        _save_unit_graphs(unit_data, unit, metrics, importance)

    for label, reports in grouped_reports.items():
        pd.concat(reports, ignore_index=True).to_csv(
            REPORT_DIR / f"{label}_performance.csv",
            index=False,
        )

    pd.concat(
        largest_error_reports,
        ignore_index=True,
    ).to_csv(
        REPORT_DIR / "largest_prediction_errors.csv",
        index=False,
    )
    _save_combined_graphs(predictions, grouped_reports)

    summary = pd.DataFrame(summaries)
    summary.to_csv(REPORT_DIR / "diagnostic_summary.csv", index=False)
    print(summary.to_string(index=False))
    print("Diagnostic tables and graphs saved under", REPORT_DIR)


if __name__ == "__main__":
    main()
