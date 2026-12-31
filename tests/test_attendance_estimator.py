import unittest

import pandas as pd

from backend.attendance_estimator import (
    ATTENDANCE_COLUMNS,
    ATTENDANCE_HISTORY_COLUMNS,
    HistoricalAttendanceEstimator,
    add_walk_forward_attendance,
    extract_daily_attendance,
    load_daily_attendance,
)


def _raw_rows(dates):
    rows = []
    for day_index, value in enumerate(dates):
        date = pd.Timestamp(value)
        row = {
            "Date": date.strftime("%d-%m-%Y"),
            "Day": date.day_name(),
            "Event_Type": "Normal",
            "Exam_Type": None,
        }
        for column_index, column in enumerate(ATTENDANCE_COLUMNS):
            row[column] = 100 + day_index + column_index
        rows.extend([dict(row), dict(row)])
    return pd.DataFrame(rows)


class AttendanceExtractionTests(unittest.TestCase):
    def test_extracts_one_consistent_daily_record(self):
        dates = pd.date_range("2025-01-06", periods=4)
        daily = extract_daily_attendance(_raw_rows(dates))

        self.assertEqual(list(daily.columns), list(ATTENDANCE_HISTORY_COLUMNS))
        self.assertEqual(len(daily), len(dates))
        self.assertTrue(daily["Date"].is_unique)
        self.assertEqual(daily["Exam_Type"].tolist(), ["None"] * len(dates))
        self.assertTrue((daily[list(ATTENDANCE_COLUMNS)] >= 0).all().all())

    def test_rejects_conflicting_attendance_in_food_rows(self):
        source = _raw_rows(pd.date_range("2025-01-06", periods=2))
        source.loc[1, "Engineering_Attendance"] += 1

        with self.assertRaisesRegex(ValueError, "Conflicting values"):
            extract_daily_attendance(source)

    def test_rejects_invalid_attendance_values_and_day_mismatches(self):
        source = _raw_rows(pd.date_range("2025-01-06", periods=2))
        source.loc[0, "PU_Student_Visits"] = -1
        with self.assertRaisesRegex(ValueError, "negative"):
            extract_daily_attendance(source)

        source = _raw_rows(pd.date_range("2025-01-06", periods=2))
        source.loc[0, "Day"] = "Sunday"
        with self.assertRaisesRegex(ValueError, "disagrees"):
            extract_daily_attendance(source)

    def test_saved_history_rejects_duplicate_dates(self):
        daily = extract_daily_attendance(
            _raw_rows(pd.date_range("2025-01-06", periods=2))
        )
        duplicate = pd.concat([daily, daily.iloc[[0]]], ignore_index=True)

        with self.assertRaisesRegex(ValueError, "duplicate dates"):
            load_daily_attendance_from_frame(duplicate)


def load_daily_attendance_from_frame(daily):
    """Use the same public CSV validation path without creating a test file."""
    from backend.attendance_estimator import load_daily_attendance_frame

    return load_daily_attendance_frame(daily)


class AttendanceEstimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dates = pd.date_range("2025-01-06", periods=35)
        cls.daily = extract_daily_attendance(_raw_rows(dates))

    def test_future_estimates_use_prior_rows_and_back_off_unseen_context(self):
        estimator = HistoricalAttendanceEstimator(self.daily)
        target = pd.Timestamp("2025-02-15")

        estimates, level = estimator.estimate_with_level(
            target,
            "Unseen Event",
            "Unseen Exam",
        )

        self.assertEqual(level, "weekday")
        self.assertEqual(set(estimates), set(ATTENDANCE_COLUMNS))
        self.assertTrue(all(isinstance(value, int) and value >= 0 for value in estimates.values()))

    def test_estimates_do_not_read_target_or_future_attendance(self):
        target = pd.Timestamp("2025-02-10")
        before_target = self.daily[
            pd.to_datetime(self.daily["Date"]) < target
        ].copy()
        estimator = HistoricalAttendanceEstimator(self.daily)
        expected = estimator.estimate(target, "Normal", "None")

        future_rows = self.daily[
            pd.to_datetime(self.daily["Date"]) >= target
        ].copy()
        future_rows.loc[:, list(ATTENDANCE_COLUMNS)] = 1000000
        expanded_history = pd.concat(
            [before_target, future_rows],
            ignore_index=True,
        )
        actual = HistoricalAttendanceEstimator(expanded_history).estimate(
            target,
            "Normal",
            "None",
        )

        self.assertEqual(actual, expected)

    def test_estimator_rejects_dates_without_prior_history(self):
        estimator = HistoricalAttendanceEstimator(self.daily)
        first_date = pd.Timestamp(self.daily["Date"].iloc[0])

        with self.assertRaisesRegex(ValueError, "No historical attendance"):
            estimator.estimate(first_date, "Normal", "None")

    def test_walk_forward_features_exclude_first_date_without_history(self):
        food = pd.DataFrame({
            "Date": self.daily["Date"].head(4),
            "Event_Type": ["Normal"] * 4,
            "Exam_Type": ["None"] * 4,
            "Food_Item": ["Puffs"] * 4,
        })

        enriched = add_walk_forward_attendance(food, self.daily)

        self.assertEqual(len(enriched), 3)
        self.assertGreater(enriched["Date"].min(), pd.Timestamp(self.daily["Date"].iloc[0]))
        self.assertFalse(enriched[list(ATTENDANCE_COLUMNS)].isna().any().any())


if __name__ == "__main__":
    unittest.main()
