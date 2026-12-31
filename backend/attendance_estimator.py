"""Historical attendance extraction and strictly time-aware estimates."""

import numpy as np
import pandas as pd


ATTENDANCE_COLUMNS = (
    "Engineering_Attendance",
    "Engineering_Canteen_Visits",
    "Degree_Student_Visits",
    "PU_Student_Visits",
    "Diploma_Student_Visits",
)

ATTENDANCE_HISTORY_COLUMNS = (
    "Date",
    "Day",
    "Event_Type",
    "Exam_Type",
    *ATTENDANCE_COLUMNS,
)

MIN_CONTEXT_RECORDS = 3


def _normalize_category(value):
    if pd.isna(value):
        return "None"
    text = str(value).strip()
    return text if text else "None"


def _parse_dates(values, source_format=None):
    return pd.to_datetime(
        values,
        format=source_format,
        errors="coerce",
    ).dt.normalize()


def extract_daily_attendance(source):
    """Validate repeated source values and produce exactly one row per date."""

    missing_columns = [
        column for column in ATTENDANCE_HISTORY_COLUMNS
        if column not in source.columns
    ]
    if missing_columns:
        raise ValueError(
            f"Source dataset is missing attendance columns: {missing_columns}"
        )

    work = source[list(ATTENDANCE_HISTORY_COLUMNS)].copy()
    work["_date"] = _parse_dates(work["Date"], "%d-%m-%Y")
    if work["_date"].isna().any():
        raise ValueError("Source dataset contains invalid attendance dates.")

    supplied_day = work["Day"].map(_normalize_category)
    expected_day = work["_date"].dt.day_name()
    day_mismatch = supplied_day.str.casefold() != expected_day.str.casefold()
    if day_mismatch.any():
        raise ValueError(
            f"Source Day disagrees with Date in {int(day_mismatch.sum())} rows."
        )

    for column in ("Event_Type", "Exam_Type"):
        work[column] = work[column].map(_normalize_category)

    for column in ATTENDANCE_COLUMNS:
        original = work[column]
        numeric = pd.to_numeric(original, errors="coerce")
        invalid = numeric.isna() | ~np.isfinite(numeric)
        if invalid.any():
            raise ValueError(
                f"{column} contains {int(invalid.sum())} missing or invalid values."
            )
        if (numeric < 0).any():
            raise ValueError(f"{column} contains negative values.")
        if (numeric % 1 != 0).any():
            raise ValueError(f"{column} must contain whole-number counts.")
        work[column] = numeric.astype("int64")

    consistency_columns = (
        "Day",
        "Event_Type",
        "Exam_Type",
        *ATTENDANCE_COLUMNS,
    )
    distinct_values = (
        work.groupby("_date", sort=False)[list(consistency_columns)]
        .nunique(dropna=False)
    )
    inconsistent = distinct_values.gt(1)
    if inconsistent.any().any():
        conflicts = [
            f"{record_date.date()}: {column}"
            for record_date, row in inconsistent.iterrows()
            for column, has_conflict in row.items()
            if has_conflict
        ]
        raise ValueError(
            "Conflicting values across food rows for a date: "
            + ", ".join(conflicts[:10])
        )

    daily = (
        work.drop(columns="Date")
        .sort_values("_date")
        .groupby("_date", as_index=False, sort=True)
        .first()
        .rename(columns={"_date": "Date"})
    )
    daily["Day"] = daily["Date"].dt.day_name()
    daily["Date"] = daily["Date"].dt.strftime("%Y-%m-%d")
    daily = daily[list(ATTENDANCE_HISTORY_COLUMNS)]

    if daily["Date"].duplicated().any():
        raise ValueError("Daily attendance output contains duplicate dates.")
    if daily[list(ATTENDANCE_HISTORY_COLUMNS)].isna().any().any():
        raise ValueError("Daily attendance output contains missing values.")

    return daily.reset_index(drop=True)


def load_daily_attendance(path):
    """Load and validate the clean, one-row-per-date attendance history."""

    daily = pd.read_csv(path)
    missing_columns = [
        column for column in ATTENDANCE_HISTORY_COLUMNS
        if column not in daily.columns
    ]
    if missing_columns:
        raise ValueError(
            f"Daily attendance file is missing columns: {missing_columns}"
        )

    daily = daily[list(ATTENDANCE_HISTORY_COLUMNS)].copy()
    daily["_date"] = _parse_dates(daily["Date"])
    if daily["_date"].isna().any():
        raise ValueError("Daily attendance file contains invalid dates.")
    if daily["_date"].duplicated().any():
        raise ValueError("Daily attendance file contains duplicate dates.")

    for column in ("Event_Type", "Exam_Type"):
        daily[column] = daily[column].map(_normalize_category)
    for column in ATTENDANCE_COLUMNS:
        numeric = pd.to_numeric(daily[column], errors="coerce")
        if (
            numeric.isna().any()
            or not np.isfinite(numeric).all()
            or (numeric < 0).any()
            or (numeric % 1 != 0).any()
        ):
            raise ValueError(
                f"Daily attendance file has invalid values in {column}."
            )
        daily[column] = numeric.astype("int64")

    expected_day = daily["_date"].dt.day_name()
    supplied_day = daily["Day"].map(_normalize_category)
    if (expected_day.str.casefold() != supplied_day.str.casefold()).any():
        raise ValueError("Daily attendance Day values do not match Date.")

    daily["Date"] = daily["_date"]
    return daily[list(ATTENDANCE_HISTORY_COLUMNS)].sort_values(
        "Date"
    ).reset_index(drop=True)


class HistoricalAttendanceEstimator:
    """Expanding-history averages with weekday/event/exam backoff."""

    def __init__(self, daily_history, minimum_context_records=MIN_CONTEXT_RECORDS):
        self.history = load_daily_attendance_frame(daily_history)
        if minimum_context_records < 1:
            raise ValueError("minimum_context_records must be positive.")
        self.minimum_context_records = minimum_context_records
        self.history["DayOfWeek"] = self.history["Date"].dt.day_of_week

    def estimate_with_level(self, target_date, event_type, exam_type):
        target = pd.Timestamp(target_date).normalize()
        history = self.history[self.history["Date"] < target]
        if history.empty:
            raise ValueError(
                "No historical attendance is available before the requested date."
            )

        weekday = target.day_of_week
        event = _normalize_category(event_type)
        exam = _normalize_category(exam_type)
        contexts = (
            (
                "weekday_event_exam",
                (("DayOfWeek", weekday), ("Event_Type", event), ("Exam_Type", exam)),
            ),
            (
                "weekday_event",
                (("DayOfWeek", weekday), ("Event_Type", event)),
            ),
            (
                "weekday_exam",
                (("DayOfWeek", weekday), ("Exam_Type", exam)),
            ),
            ("weekday", (("DayOfWeek", weekday),)),
            (
                "event_exam",
                (("Event_Type", event), ("Exam_Type", exam)),
            ),
            ("event", (("Event_Type", event),)),
            ("exam", (("Exam_Type", exam),)),
            ("all_history", ()),
        )

        selected = None
        selected_level = None
        for level, conditions in contexts:
            matching = history
            for column, value in conditions:
                matching = matching[matching[column] == value]
            if len(matching) >= self.minimum_context_records:
                selected = matching
                selected_level = level
                break

        if selected is None:
            selected = history
            selected_level = "all_history"

        estimates = {
            column: max(0, int(np.rint(selected[column].mean())))
            for column in ATTENDANCE_COLUMNS
        }
        return estimates, selected_level

    def estimate(self, target_date, event_type, exam_type):
        estimates, _ = self.estimate_with_level(
            target_date,
            event_type,
            exam_type,
        )
        return estimates


def load_daily_attendance_frame(daily_history):
    """Normalize an in-memory daily frame without reading another dataset."""

    missing_columns = [
        column for column in ATTENDANCE_HISTORY_COLUMNS
        if column not in daily_history.columns
    ]
    if missing_columns:
        raise ValueError(
            f"Daily attendance history is missing columns: {missing_columns}"
        )

    history = daily_history[list(ATTENDANCE_HISTORY_COLUMNS)].copy()
    history["Date"] = _parse_dates(history["Date"])
    if history["Date"].isna().any():
        raise ValueError("Daily attendance history contains invalid dates.")
    if history["Date"].duplicated().any():
        raise ValueError("Daily attendance history contains duplicate dates.")
    for column in ("Event_Type", "Exam_Type"):
        history[column] = history[column].map(_normalize_category)
    for column in ATTENDANCE_COLUMNS:
        values = pd.to_numeric(history[column], errors="coerce")
        if (
            values.isna().any()
            or not np.isfinite(values).all()
            or (values < 0).any()
        ):
            raise ValueError(
                f"Daily attendance history has invalid values in {column}."
            )
        history[column] = values
    return history.sort_values("Date").reset_index(drop=True)


def add_walk_forward_attendance(food_rows, daily_history):
    """Add attendance estimates using strictly earlier daily observations."""

    estimator = HistoricalAttendanceEstimator(daily_history)
    food = food_rows.copy()
    food["Date"] = _parse_dates(food["Date"])
    if food["Date"].isna().any():
        raise ValueError("Food data contains invalid dates.")

    estimates = []
    daily_contexts = food[
        ["Date", "Event_Type", "Exam_Type"]
    ].copy()
    daily_contexts["Event_Type"] = daily_contexts["Event_Type"].map(
        _normalize_category
    )
    daily_contexts["Exam_Type"] = daily_contexts["Exam_Type"].map(
        _normalize_category
    )
    for target_date, context in daily_contexts.groupby("Date", sort=True):
        if context[["Event_Type", "Exam_Type"]].drop_duplicates().shape[0] != 1:
            raise ValueError(
                f"Food data has conflicting event/exam context for {target_date.date()}."
            )
        event_type = context.iloc[0]["Event_Type"]
        exam_type = context.iloc[0]["Exam_Type"]
        if not (estimator.history["Date"] < target_date).any():
            continue
        estimate, level = estimator.estimate_with_level(
            target_date,
            event_type,
            exam_type,
        )
        estimates.append({
            "Date": target_date,
            **estimate,
            "Attendance_Estimation_Level": level,
        })

    estimate_frame = pd.DataFrame(estimates)
    if estimate_frame.empty:
        raise ValueError(
            "No food dates have earlier attendance history for estimation."
        )
    eligible_food = food[food["Date"].isin(estimate_frame["Date"])]
    merged = eligible_food.merge(
        estimate_frame,
        on="Date",
        how="left",
        validate="many_to_one",
    )
    if merged[list(ATTENDANCE_COLUMNS)].isna().any().any():
        raise ValueError("Walk-forward attendance estimates are incomplete.")
    return merged
