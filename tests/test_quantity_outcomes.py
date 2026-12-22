import unittest

from backend.persistence import _upsert_daily_food_entry, _validate_daily_entry
from backend.quantity_analysis import calculate_quantity_outcome


class _FakeResult:
    def fetchone(self):
        return {"id": 42}


class _FakeDatabase:
    def __init__(self):
        self.parameters = None

    def execute(self, query, parameters):
        self.parameters = parameters
        return _FakeResult()


class QuantityOutcomeTests(unittest.TestCase):
    def test_short_preparation_records_unmet_demand(self):
        self.assertEqual(
            calculate_quantity_outcome(5, 4),
            {"quantity_demand": 1, "quantity_excess": 0.0},
        )

    def test_equal_preparation_has_no_demand_or_excess(self):
        self.assertEqual(
            calculate_quantity_outcome(5, 5),
            {"quantity_demand": 0.0, "quantity_excess": 0.0},
        )

    def test_over_preparation_records_separate_excess(self):
        self.assertEqual(
            calculate_quantity_outcome(5, 6),
            {"quantity_demand": 0.0, "quantity_excess": 1},
        )

    def test_invalid_quantities_are_rejected(self):
        for value in (-1, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    calculate_quantity_outcome(5, value)

    def test_persistence_requires_physical_preparation_value(self):
        entry = {
            "quantity_available": 4.0,
            "quantity_wasted": 0.0,
            "quantity_demand": 1.0,
            "quantity_excess": 0.0,
            "actual_preparation": 4.0,
        }
        _validate_daily_entry(entry)

        entry["actual_preparation"] = 5.0
        with self.assertRaisesRegex(ValueError, "must equal"):
            _validate_daily_entry(entry)

    def test_persistence_binds_physical_quantity_and_separate_excess(self):
        db = _FakeDatabase()
        entry = {
            "date": "2026-12-15",
            "food_item": "Rice",
            "quantity_available": 6.0,
            "quantity_wasted": 0.0,
            "quantity_demand": 0.0,
            "quantity_excess": 1.0,
            "actual_preparation": 6.0,
        }

        saved_id = _upsert_daily_food_entry(
            db,
            entry,
            "2026-12-15T12:00:00",
        )

        self.assertEqual(saved_id, 42)
        self.assertEqual(db.parameters[2], 6.0)
        self.assertEqual(db.parameters[5], 1.0)
        self.assertEqual(db.parameters[6], 6.0)

    def test_measured_waste_and_demand_cannot_both_be_positive(self):
        with self.assertRaisesRegex(ValueError, "cannot both"):
            _validate_daily_entry({
                "quantity_available": 6.0,
                "quantity_wasted": 1.0,
                "quantity_demand": 1.0,
                "quantity_excess": 0.0,
                "actual_preparation": 6.0,
            })


if __name__ == "__main__":
    unittest.main()
