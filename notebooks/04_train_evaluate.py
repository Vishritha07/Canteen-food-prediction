import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.attendance_estimator import (
    ATTENDANCE_COLUMNS,
    HistoricalAttendanceEstimator,
    load_daily_attendance,
)

TRAIN_FILE = BASE_DIR / "dataset" / "train_data.csv"
TEST_FILE = BASE_DIR / "dataset" / "test_data.csv"
ATTENDANCE_FILE = BASE_DIR / "dataset" / "daily_attendance_history.csv"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"
GRAPH_DIR = REPORT_DIR / "diagnostics"
UNITS = ("kg", "pieces")

NUMERIC_FEATURES = ["DayOfMonth", "Month", "DayOfWeek"]
CATEGORICAL_FEATURES = [
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
]
BASE_FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES
ATTENDANCE_FEATURE_COLUMNS = list(ATTENDANCE_COLUMNS)
ENHANCED_FEATURE_COLUMNS = BASE_FEATURE_COLUMNS + ATTENDANCE_FEATURE_COLUMNS
TARGET_COLUMN = "Actual_Preparation"

PARAM_DISTRIBUTIONS = {
    "model__n_estimators": [200, 300, 400],
    "model__max_depth": [None, 10, 20],
    "model__min_samples_split": [2, 5, 10],
    "model__min_samples_leaf": [1, 2, 4],
    "model__max_features": [0.7, 1.0],
}


def create_model(numeric_features):
    numeric_transformer = Pipeline(
        steps=[("imputer", SimpleImputer(strategy="median"))]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", numeric_transformer, numeric_features),
            ("categorical", categorical_transformer, CATEGORICAL_FEATURES),
        ]
    )
    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", RandomForestRegressor(random_state=42, n_jobs=-1)),
        ]
    )


def _chronological_cv_splits(train_data):
    dates = np.sort(train_data["Date"].drop_duplicates().values)
    if len(dates) < 4:
        raise ValueError("At least four training dates are required for CV.")

    splits = []
    for train_date_indices, validation_date_indices in TimeSeriesSplit(
        n_splits=3
    ).split(dates):
        fold_train_dates = dates[train_date_indices]
        fold_validation_dates = dates[validation_date_indices]
        train_indices = np.flatnonzero(
            train_data["Date"].isin(fold_train_dates).values
        )
        validation_indices = np.flatnonzero(
            train_data["Date"].isin(fold_validation_dates).values
        )
        splits.append((train_indices, validation_indices))
    return splits


def _fit_candidate(unit, train_data, test_data, use_attendance):
    feature_columns = (
        ENHANCED_FEATURE_COLUMNS if use_attendance else BASE_FEATURE_COLUMNS
    )
    numeric_features = (
        NUMERIC_FEATURES + ATTENDANCE_FEATURE_COLUMNS
        if use_attendance
        else NUMERIC_FEATURES
    )
    experiment_name = (
        "Attendance-enhanced Random Forest"
        if use_attendance
        else "Baseline Random Forest"
    )

    if train_data.empty or test_data.empty:
        raise ValueError(f"Insufficient training or testing data for {unit}.")
    if train_data[feature_columns + [TARGET_COLUMN]].isna().any().any():
        raise ValueError(f"Training features or target are missing for {unit}.")
    if test_data[feature_columns + [TARGET_COLUMN]].isna().any().any():
        raise ValueError(f"Testing features or target are missing for {unit}.")

    train_x = train_data[feature_columns].copy()
    test_x = test_data[feature_columns].copy()
    train_y = train_data[TARGET_COLUMN]
    test_y = test_data[TARGET_COLUMN]

    search = RandomizedSearchCV(
        estimator=create_model(numeric_features),
        param_distributions=PARAM_DISTRIBUTIONS,
        n_iter=12,
        scoring={
            "MAE": "neg_mean_absolute_error",
            "RMSE": "neg_root_mean_squared_error",
        },
        refit="MAE",
        cv=_chronological_cv_splits(train_data),
        random_state=42,
        n_jobs=1,
        verbose=1,
    )
    search.fit(train_x, train_y)

    model = search.best_estimator_
    predictions = model.predict(test_x)
    best_index = search.best_index_
    cv_mae = -search.cv_results_["mean_test_MAE"][best_index]
    cv_rmse = -search.cv_results_["mean_test_RMSE"][best_index]

    metrics = {
        "Measurement_Unit": unit,
        "Model": experiment_name,
        "Training_Rows": len(train_x),
        "Testing_Rows": len(test_x),
        "CV_MAE": cv_mae,
        "CV_RMSE": cv_rmse,
        "MAE": mean_absolute_error(test_y, predictions),
        "RMSE": np.sqrt(mean_squared_error(test_y, predictions)),
        "R2": r2_score(test_y, predictions),
        "Predictions": predictions,
        "Model_Object": model,
        "Feature_Columns": feature_columns,
    }

    preprocessor = model.named_steps["preprocessor"]
    forest = model.named_steps["model"]
    importance = pd.DataFrame({
        "Feature": preprocessor.get_feature_names_out(),
        "Importance": forest.feature_importances_,
        "Measurement_Unit": unit,
        "Model": experiment_name,
    }).sort_values("Importance", ascending=False)

    print(
        f"{unit} · {experiment_name}: "
        f"CV MAE={cv_mae:.4f}, CV RMSE={cv_rmse:.4f}, "
        f"test MAE={metrics['MAE']:.4f}, "
        f"test RMSE={metrics['RMSE']:.4f}, R²={metrics['R2']:.4f}"
    )
    return metrics, importance


def _evaluate_attendance(daily_history, test_dates):
    history = daily_history.copy()
    history["Date"] = pd.to_datetime(history["Date"]).dt.normalize()
    estimator = HistoricalAttendanceEstimator(history)
    testing = history[history["Date"].isin(test_dates)].sort_values("Date")
    if testing.empty:
        raise ValueError("No daily attendance rows match the food test dates.")

    prediction_rows = []
    for _, actual_row in testing.iterrows():
        target_date = actual_row["Date"]
        estimates, level = estimator.estimate_with_level(
            target_date,
            actual_row["Event_Type"],
            actual_row["Exam_Type"],
        )
        earlier = history[history["Date"] < target_date]
        expanding_mean = {
            column: max(0, int(np.rint(earlier[column].mean())))
            for column in ATTENDANCE_FEATURE_COLUMNS
        }
        row = {
            "Date": target_date.strftime("%Y-%m-%d"),
            "Day": actual_row["Day"],
            "Event_Type": actual_row["Event_Type"],
            "Exam_Type": actual_row["Exam_Type"],
            "Estimation_Level": level,
        }
        for column in ATTENDANCE_FEATURE_COLUMNS:
            row[f"Actual_{column}"] = int(actual_row[column])
            row[f"Estimated_{column}"] = estimates[column]
            row[f"Expanding_Mean_{column}"] = expanding_mean[column]
        prediction_rows.append(row)

    predictions = pd.DataFrame(prediction_rows)
    metrics = []
    for column in ATTENDANCE_FEATURE_COLUMNS:
        actual = predictions[f"Actual_{column}"]
        estimated = predictions[f"Estimated_{column}"]
        baseline = predictions[f"Expanding_Mean_{column}"]
        metrics.append({
            "Attendance_Target": column,
            "Test_Dates": len(predictions),
            "MAE": mean_absolute_error(actual, estimated),
            "RMSE": np.sqrt(mean_squared_error(actual, estimated)),
            "R2": r2_score(actual, estimated),
            "Expanding_Mean_MAE": mean_absolute_error(actual, baseline),
            "Expanding_Mean_RMSE": np.sqrt(
                mean_squared_error(actual, baseline)
            ),
            "Expanding_Mean_R2": r2_score(actual, baseline),
        })

    return pd.DataFrame(metrics), predictions


def _save_attendance_plot(predictions):
    figure, axes = plt.subplots(3, 2, figsize=(12, 14))
    for axis, column in zip(axes.flat, ATTENDANCE_FEATURE_COLUMNS):
        actual = predictions[f"Actual_{column}"]
        estimated = predictions[f"Estimated_{column}"]
        lower = min(actual.min(), estimated.min())
        upper = max(actual.max(), estimated.max())
        axis.scatter(actual, estimated, alpha=0.65)
        axis.plot([lower, upper], [lower, upper], "k--", linewidth=1)
        axis.set_xlabel(f"Actual {column}")
        axis.set_ylabel(f"Estimated {column}")
        axis.set_title(column.replace("_", " "))
    axes.flat[-1].set_visible(False)
    figure.suptitle("Walk-Forward Attendance Estimates on Test Dates")
    figure.tight_layout()
    figure.savefig(
        GRAPH_DIR / "attendance_actual_vs_estimated.png",
        dpi=200,
    )
    plt.close(figure)


def _save_food_comparison_plot(unit, rows):
    figure, axis = plt.subplots(figsize=(8, 5))
    labels = [row["Model"] for row in rows]
    positions = np.arange(len(rows))
    width = 0.35
    axis.bar(
        positions - width / 2,
        [row["MAE"] for row in rows],
        width,
        label="MAE",
    )
    axis.bar(
        positions + width / 2,
        [row["RMSE"] for row in rows],
        width,
        label="RMSE",
    )
    axis.set_xticks(positions, labels, rotation=10, ha="right")
    axis.set_ylabel(f"Error ({unit})")
    axis.set_title(f"Baseline vs Attendance-Enhanced Model ({unit})")
    axis.legend()
    figure.tight_layout()
    figure.savefig(
        GRAPH_DIR / f"food_model_comparison_{unit}.png",
        dpi=200,
    )
    plt.close(figure)


def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)

    if not ATTENDANCE_FILE.is_file():
        raise FileNotFoundError(
            "Run notebooks/02_preprocessing.py to create the daily "
            "attendance history before model training."
        )
    if not TRAIN_FILE.is_file() or not TEST_FILE.is_file():
        raise FileNotFoundError(
            "Run notebooks/03_train_test_split.py before model training."
        )

    train_df = pd.read_csv(TRAIN_FILE)
    test_df = pd.read_csv(TEST_FILE)
    for frame in (train_df, test_df):
        frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
        if frame["Date"].isna().any():
            raise ValueError("Training and test files contain invalid dates.")
        for column in CATEGORICAL_FEATURES:
            frame[column] = (
                frame[column]
                .fillna("None")
                .astype(str)
                .str.strip()
                .replace("", "None")
            )
        frame["Attendance_Estimation_Level"] = (
            frame["Attendance_Estimation_Level"]
            .fillna("None")
            .astype(str)
            .str.strip()
            .replace("", "None")
        )
    if train_df["Date"].max() >= test_df["Date"].min():
        raise ValueError("Training dates must precede all test dates.")

    required = (
        ["Date", "Measurement_Unit", TARGET_COLUMN]
        + ENHANCED_FEATURE_COLUMNS
    )
    for name, frame in (("Training", train_df), ("Test", test_df)):
        missing = [column for column in required if column not in frame]
        if missing:
            raise ValueError(f"{name} data is missing columns: {missing}")

    attendance_history = load_daily_attendance(ATTENDANCE_FILE)
    test_dates = set(test_df["Date"].dt.normalize().unique())
    attendance_metrics, attendance_predictions = _evaluate_attendance(
        attendance_history,
        test_dates,
    )
    attendance_metrics.to_csv(
        REPORT_DIR / "attendance_model_evaluation.csv",
        index=False,
    )
    attendance_predictions.to_csv(
        REPORT_DIR / "attendance_test_predictions.csv",
        index=False,
    )
    _save_attendance_plot(attendance_predictions)

    selected_metrics = []
    selected_predictions = []
    selected_importance = []
    comparison_rows = []

    for unit in UNITS:
        train_unit = train_df[
            train_df["Measurement_Unit"] == unit
        ].copy()
        test_unit = test_df[
            test_df["Measurement_Unit"] == unit
        ].copy()

        baseline, baseline_importance = _fit_candidate(
            unit,
            train_unit,
            test_unit,
            use_attendance=False,
        )
        enhanced, enhanced_importance = _fit_candidate(
            unit,
            train_unit,
            test_unit,
            use_attendance=True,
        )

        # Select using training-only chronological CV; the held-out test
        # remains an evaluation set and never controls hyperparameter choice.
        use_attendance = (
            enhanced["CV_MAE"] < baseline["CV_MAE"]
            and enhanced["CV_RMSE"] <= baseline["CV_RMSE"]
        )
        chosen = enhanced if use_attendance else baseline
        chosen_importance = (
            enhanced_importance if use_attendance else baseline_importance
        )
        selected_name = (
            "Attendance-enhanced Random Forest"
            if use_attendance
            else "Baseline Random Forest"
        )

        for candidate in (baseline, enhanced):
            comparison_rows.append({
                key: value
                for key, value in candidate.items()
                if key not in ("Predictions", "Model_Object", "Feature_Columns")
            } | {
                "Selected_For_Deployment": candidate is chosen,
            })

        baseline_mean = train_unit.groupby("Food_Item")[
            TARGET_COLUMN
        ].mean()
        food_mean_predictions = (
            test_unit["Food_Item"]
            .map(baseline_mean)
            .fillna(train_unit[TARGET_COLUMN].mean())
            .to_numpy()
        )
        selected_prediction = chosen["Predictions"]
        selected_y = test_unit[TARGET_COLUMN]
        selected_metrics.append({
            "Measurement_Unit": unit,
            "Training_Rows": len(train_unit),
            "Testing_Rows": len(test_unit),
            "MAE": chosen["MAE"],
            "RMSE": chosen["RMSE"],
            "R2": chosen["R2"],
            "Baseline_MAE": mean_absolute_error(
                selected_y,
                food_mean_predictions,
            ),
            "Baseline_RMSE": np.sqrt(
                mean_squared_error(selected_y, food_mean_predictions)
            ),
            "Baseline_R2": r2_score(selected_y, food_mean_predictions),
            "CV_MAE": chosen["CV_MAE"],
            "CV_RMSE": chosen["CV_RMSE"],
            "Selected_Model": selected_name,
        })

        prediction_output = test_unit[
            [
                "Date",
                "Food_Item",
                "Meal_Type",
                "Event_Type",
                "Exam_Type",
            ]
        ].copy()
        prediction_output["Measurement_Unit"] = unit
        prediction_output["Actual_Preparation"] = selected_y.to_numpy()
        prediction_output["Predicted_Preparation"] = selected_prediction
        prediction_output["Error"] = (
            prediction_output["Actual_Preparation"]
            - prediction_output["Predicted_Preparation"]
        )
        prediction_output["Absolute_Error"] = (
            prediction_output["Error"].abs()
        )
        for column in ATTENDANCE_FEATURE_COLUMNS:
            prediction_output[f"Estimated_{column}"] = test_unit[
                column
            ].to_numpy()
        prediction_output["Attendance_Estimation_Level"] = test_unit[
            "Attendance_Estimation_Level"
        ].to_numpy()
        selected_predictions.append(prediction_output)
        selected_importance.append(chosen_importance)

        joblib.dump(
            enhanced["Model_Object"],
            MODEL_DIR / f"food_preparation_{unit}_attendance_candidate.pkl",
        )
        joblib.dump(
            ENHANCED_FEATURE_COLUMNS,
            MODEL_DIR / f"feature_columns_{unit}_attendance_candidate.pkl",
        )
        joblib.dump(
            chosen["Model_Object"],
            MODEL_DIR / f"food_preparation_{unit}_model.pkl",
        )
        joblib.dump(
            chosen["Feature_Columns"],
            MODEL_DIR / f"feature_columns_{unit}.pkl",
        )
        _save_food_comparison_plot(
            unit,
            [baseline, enhanced],
        )

    evaluation = pd.DataFrame(selected_metrics)
    comparison = pd.DataFrame(comparison_rows)
    predictions = pd.concat(selected_predictions, ignore_index=True)
    importance = pd.concat(selected_importance, ignore_index=True)

    evaluation.to_csv(REPORT_DIR / "model_evaluation.csv", index=False)
    comparison.to_csv(REPORT_DIR / "food_model_comparison.csv", index=False)
    predictions.to_csv(REPORT_DIR / "test_predictions.csv", index=False)
    importance.to_csv(REPORT_DIR / "feature_importance.csv", index=False)

    print("\nAttendance estimator evaluation:")
    print(attendance_metrics.to_string(index=False))
    print("\nFood model comparison:")
    print(comparison.to_string(index=False))
    print("\nSelected deployed models:")
    print(evaluation.to_string(index=False))
    print("\nSaved attendance predictions and evaluation under", REPORT_DIR)


if __name__ == "__main__":
    main()
