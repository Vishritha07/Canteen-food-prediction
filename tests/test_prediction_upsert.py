import unittest
from unittest.mock import patch

from backend import persistence


class _Result:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class _FakeDatabase:
    def __init__(self, rows=()):
        self.rows = [dict(row) for row in rows]
        self.next_id = max((row["id"] for row in self.rows), default=0) + 1
        self.lock_keys = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, parameters):
        if "pg_advisory_xact_lock" in query:
            self.lock_keys.append(parameters[0])
            return _Result()

        if query.lstrip().startswith("SELECT id"):
            record_date, meal_period, food_item = parameters
            matches = [
                row for row in self.rows
                if (
                    row["date"],
                    row["meal_period"],
                    row["food_item"],
                ) == (record_date, meal_period, food_item)
            ]
            latest = max(matches, key=lambda row: row["id"], default=None)
            return _Result({"id": latest["id"]} if latest else None)

        if query.lstrip().startswith("UPDATE predictions"):
            (
                weekday,
                unit,
                planned_quantity,
                predicted_quantity,
                final_quantity,
                potential_excess,
                event_type,
                exam_type,
                prediction_id,
            ) = parameters
            row = next(row for row in self.rows if row["id"] == prediction_id)
            row.update({
                "weekday": weekday,
                "unit": unit,
                "planned_quantity": planned_quantity,
                "predicted_quantity": predicted_quantity,
                "final_quantity": final_quantity,
                "potential_excess": potential_excess,
                "event_type": event_type,
                "exam_type": exam_type,
            })
            return _Result()

        if query.lstrip().startswith("INSERT INTO predictions"):
            (
                record_date,
                weekday,
                meal_period,
                food_item,
                unit,
                planned_quantity,
                predicted_quantity,
                final_quantity,
                potential_excess,
                event_type,
                exam_type,
                created_at,
            ) = parameters
            row = {
                "id": self.next_id,
                "date": record_date,
                "weekday": weekday,
                "meal_period": meal_period,
                "food_item": food_item,
                "unit": unit,
                "planned_quantity": planned_quantity,
                "predicted_quantity": predicted_quantity,
                "final_quantity": final_quantity,
                "potential_excess": potential_excess,
                "event_type": event_type,
                "exam_type": exam_type,
                "created_at": created_at,
            }
            self.rows.append(row)
            self.next_id += 1
            return _Result({"id": row["id"]})

        raise AssertionError(f"Unexpected SQL in fake database: {query}")


def _prediction(date, meal_period, food_item, final_quantity):
    return {
        "date": date,
        "weekday": "Tuesday",
        "meal_period": meal_period,
        "food_item": food_item,
        "unit": "kg",
        "planned_quantity": 5.0,
        "predicted_quantity": 5.0,
        "final_quantity": final_quantity,
        "potential_excess": 0.0,
        "event_type": "None",
        "exam_type": "None",
    }


class PredictionUpsertTests(unittest.TestCase):
    def test_first_save_inserts_and_same_key_save_updates(self):
        db = _FakeDatabase()
        with patch.object(persistence, "connect", return_value=db):
            first_id = persistence.insert_prediction(
                _prediction("2026-12-15", "Lunch", "Rice", 5.0)
            )
            updated_id = persistence.insert_prediction(
                _prediction("2026-12-15", "Lunch", "Rice", 7.0)
            )

        self.assertEqual(first_id, updated_id)
        self.assertEqual(len(db.rows), 1)
        self.assertEqual(db.rows[0]["final_quantity"], 7.0)
        self.assertEqual(len(db.lock_keys), 2)

    def test_update_changes_latest_duplicate_without_deleting_old_rows(self):
        old_row = {
            "id": 1,
            **_prediction("2026-12-15", "Lunch", "Rice", 4.0),
        }
        latest_row = {
            "id": 9,
            **_prediction("2026-12-15", "Lunch", "Rice", 6.0),
        }
        db = _FakeDatabase([old_row, latest_row])

        with patch.object(persistence, "connect", return_value=db):
            updated_id = persistence.insert_prediction(
                _prediction("2026-12-15", "Lunch", "Rice", 8.0)
            )

        self.assertEqual(updated_id, 9)
        self.assertEqual(len(db.rows), 2)
        self.assertEqual(db.rows[0]["final_quantity"], 4.0)
        self.assertEqual(db.rows[1]["final_quantity"], 8.0)

    def test_different_date_meal_or_food_inserts_independent_records(self):
        db = _FakeDatabase()
        keys = (
            ("2026-12-15", "Lunch", "Rice"),
            ("2026-12-15", "Snacks", "Rice"),
            ("2026-12-16", "Lunch", "Rice"),
            ("2026-12-15", "Lunch", "Idli"),
        )

        with patch.object(persistence, "connect", return_value=db):
            ids = [
                persistence.insert_prediction(
                    _prediction(record_date, meal_period, food_item, 5.0)
                )
                for record_date, meal_period, food_item in keys
            ]

        self.assertEqual(len(set(ids)), len(keys))
        self.assertEqual(len(db.rows), len(keys))


if __name__ == "__main__":
    unittest.main()
