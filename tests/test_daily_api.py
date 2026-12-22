import importlib
import unittest
from datetime import date
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import TypeAdapter, ValidationError

from backend import model_loader, persistence
from backend.schemas import PredictionRequest
from backend.attendance_estimator import ATTENDANCE_COLUMNS


_MENU = [{
    "name": "Rice",
    "meal_period": "Lunch",
    "category": "Prepared Food",
    "unit": "kg",
    "active": True,
    "model_supported": True,
}]
_METADATA = {
    "event_types": ["None", "Normal", "Exam", "Sports", "Cultural"],
    "exam_types": ["None", "IA", "SEE"],
    "food_details": {
        "Rice": {
            "measurement_unit": "kg",
            "meal_types": ["Lunch"],
            "product_types": ["Prepared Food"],
        },
    },
}
_FEATURES = [
    "DayOfMonth",
    "Month",
    "DayOfWeek",
    "Meal_Type",
    "Event_Type",
    "Exam_Type",
    "Food_Item",
]
_ATTENDANCE_ESTIMATES = {
    column: index * 100
    for index, column in enumerate(ATTENDANCE_COLUMNS, start=1)
}


class _FakeAttendanceEstimator:
    def __init__(self):
        self.calls = []

    def estimate_with_level(self, target_date, event_type, exam_type):
        self.calls.append((target_date, event_type, exam_type))
        return _ATTENDANCE_ESTIMATES, "weekday_event_exam"


class _FakeModel:
    def __init__(self):
        self.input_columns = None
        self.input_values = None

    def predict(self, frame):
        self.input_columns = list(frame.columns)
        self.input_values = frame.iloc[0].to_dict()
        return [5.25]


class DailyApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictions = {}
        cls.daily_entries = {}
        cls.next_id = 1
        cls.daily_record_calls = []
        cls.models = {"kg": _FakeModel(), "pieces": _FakeModel()}
        cls.feature_columns = {"kg": _FEATURES, "pieces": _FEATURES}
        cls.attendance_estimator = _FakeAttendanceEstimator()

        cls.patches = [
            patch.object(persistence, "initialize"),
            patch.object(
                model_loader,
                "load_model_artifacts",
                return_value=(cls.models, cls.feature_columns),
            ),
            patch.object(
                model_loader,
                "load_attendance_estimator",
                return_value=cls.attendance_estimator,
            ),
            patch.object(model_loader, "load_dataset_metadata", return_value=_METADATA),
            patch.object(model_loader, "load_menu_metadata", return_value=_MENU),
            patch.object(persistence, "rows", return_value=[]),
            patch.object(persistence, "insert_prediction", side_effect=cls._insert_prediction),
            patch.object(persistence, "get_prediction", side_effect=cls._get_prediction),
            patch.object(persistence, "save_daily_entries", side_effect=cls._save_daily_entries),
            patch.object(persistence, "get_daily_date", side_effect=cls._get_daily_date),
            patch.object(persistence, "get_daily_food_entries", side_effect=cls._get_daily_food_entries),
            patch.object(persistence, "insert_daily", side_effect=cls._insert_legacy_daily),
        ]
        for active_patch in cls.patches:
            active_patch.start()
        cls.app_module = importlib.import_module("backend.main")

    @classmethod
    def tearDownClass(cls):
        for active_patch in reversed(cls.patches):
            active_patch.stop()

    @classmethod
    def _insert_prediction(cls, data):
        prediction_id = len(cls.predictions) + 1
        cls.predictions[prediction_id] = {"id": prediction_id, **data}
        return prediction_id

    @classmethod
    def _get_prediction(cls, prediction_id):
        return cls.predictions.get(prediction_id)

    @classmethod
    def _save_daily_entries(cls, record_date, event_type, exam_type, entries, deleted):
        cls.daily_record_calls.append((record_date, entries, deleted))
        for entry in entries:
            cls.daily_entries[(record_date, entry["food_item"])] = {
                **entry,
                "id": len(cls.daily_entries) + 1,
            }
        return [
            cls.daily_entries[(record_date, entry["food_item"])]["id"]
            for entry in entries
        ]

    @classmethod
    def _get_daily_date(cls, record_date):
        return {
            "date": record_date,
            "event_type": "None",
            "exam_type": "None",
        } if any(key[0] == record_date for key in cls.daily_entries) else None

    @classmethod
    def _get_daily_food_entries(cls, record_date):
        return [
            entry for (date, _), entry in cls.daily_entries.items()
            if date == record_date
        ]

    @classmethod
    def _insert_legacy_daily(cls, data):
        cls.daily_record_calls.append(("legacy", data))
        return 99

    def _save_prediction(self, record_date):
        request = self.app_module.PredictionSave.model_validate({
            "date": record_date,
            "meal_period": "Lunch",
            "food_item": "Rice",
            "unit": "kg",
            "planned_quantity": 5,
            "predicted_quantity": 5,
            "final_quantity": 5,
            "event_type": "None",
            "exam_type": "None",
        })
        return self.app_module.save_prediction(request)

    def test_prediction_api_uses_expected_model_features(self):
        request = PredictionRequest(
            date="2026-12-15",
            food_item="Rice",
            meal_type="Lunch",
            event_type="None",
            exam_type="None",
            product_type="Prepared Food",
        )
        response = self.app_module.predict(request)
        self.assertEqual(response["predicted_quantity"], 5.25)
        self.assertEqual(self.models["kg"].input_columns, _FEATURES)
        self.assertEqual(
            response["attendance_estimates"],
            _ATTENDANCE_ESTIMATES,
        )
        self.assertEqual(
            response["attendance_estimation_level"],
            "weekday_event_exam",
        )

    def test_enhanced_model_receives_estimated_attendance_features(self):
        enhanced_features = _FEATURES + list(ATTENDANCE_COLUMNS)
        self.feature_columns["kg"] = enhanced_features
        request = PredictionRequest(
            date="2026-12-15",
            food_item="Rice",
            meal_type="Lunch",
            event_type="None",
            exam_type="None",
            product_type="Prepared Food",
        )

        try:
            response = self.app_module.predict(request)
        finally:
            self.feature_columns["kg"] = _FEATURES

        self.assertEqual(response["predicted_quantity"], 5.25)
        self.assertEqual(self.models["kg"].input_columns, enhanced_features)
        for column, value in _ATTENDANCE_ESTIMATES.items():
            self.assertEqual(self.models["kg"].input_values[column], value)

    def test_prediction_api_passes_normal_event_exam_and_unseen_contexts(self):
        scenarios = (
            ("Normal", "None"),
            ("Cultural", "None"),
            ("Exam", "IA"),
            ("Sports", "IA"),
        )
        for event_type, exam_type in scenarios:
            with self.subTest(event_type=event_type, exam_type=exam_type):
                request = PredictionRequest(
                    date="2026-12-15",
                    food_item="Rice",
                    meal_type="Lunch",
                    event_type=event_type,
                    exam_type=exam_type,
                    product_type="Prepared Food",
                )
                response = self.app_module.predict(request)
                self.assertEqual(
                    response["attendance_estimates"],
                    _ATTENDANCE_ESTIMATES,
                )

        self.assertEqual(
            self.app_module.attendance_estimator.calls[-4:],
            [
                (date(2026, 12, 15), event_type, exam_type)
                for event_type, exam_type in scenarios
            ],
        )

    def test_prediction_save_rejects_fractional_piece_quantities(self):
        with self.assertRaises(ValidationError):
            self.app_module.PredictionSave.model_validate({
                "date": "2026-12-15",
                "meal_period": "Lunch",
                "food_item": "Rice",
                "unit": "pieces",
                "planned_quantity": 5.5,
                "predicted_quantity": 5,
                "final_quantity": 5,
            })

    def test_prediction_linked_daily_outcomes_round_trip(self):
        cases = (
            ("2026-12-15", 4, 1, 0),
            ("2026-12-16", 5, 0, 0),
            ("2026-12-17", 6, 0, 1),
        )
        for record_date, actual, demand, excess in cases:
            with self.subTest(actual=actual):
                prediction = self._save_prediction(record_date)
                request = self.app_module.DailySave.model_validate({
                    "date": record_date,
                    "event_type": "None",
                    "exam_type": "None",
                    "entries": [{
                        "prediction_id": prediction["id"],
                        "food_item": "Rice",
                        "quantity_available": actual,
                    }],
                })
                response = self.app_module.save_daily(request)

                saved = self.app_module.get_daily(date.fromisoformat(record_date))
                outcome = saved["entries"][0]
                self.assertEqual(outcome["actual_preparation"], actual)
                self.assertEqual(outcome["quantity_demand"], demand)
                self.assertEqual(outcome["quantity_excess"], excess)
                self.assertEqual(outcome["quantity_wasted"], 0)

                persisted_input = self.daily_record_calls[-1][1][0]
                self.assertEqual(
                    persisted_input["actual_preparation"],
                    actual,
                )
                self.assertEqual(
                    persisted_input["quantity_available"],
                    actual,
                )

    def test_prediction_link_must_match_date_and_food(self):
        prediction = self._save_prediction("2026-12-18")
        request = self.app_module.DailySave.model_validate({
            "date": "2026-12-19",
            "entries": [{
                "prediction_id": prediction["id"],
                "food_item": "Rice",
                "quantity_available": 5,
            }],
        })
        with self.assertRaises(HTTPException) as raised:
            self.app_module.save_daily(request)
        self.assertEqual(raised.exception.status_code, 400)

    def test_legacy_daily_record_post_remains_supported(self):
        request = TypeAdapter(
            self.app_module.DailySave | self.app_module.LegacyDailySave
        ).validate_python({
            "date": "2026-12-20",
            "meal_period": "Lunch",
            "food_item": "Rice",
            "unit": "kg",
            "prepared_quantity": 5,
            "sold_quantity": 4,
            "wasted_quantity": 1,
        })
        self.assertIsInstance(request, self.app_module.LegacyDailySave)
        response = self.app_module.save_daily(request)
        self.assertEqual(response["id"], 99)
        self.assertEqual(self.daily_record_calls[-1][0], "legacy")

    def test_daily_save_rejects_unknown_legacy_shaped_fields(self):
        with self.assertRaises(ValidationError):
            self.app_module.DailySave.model_validate({
                "date": "2026-12-20",
                "meal_period": "Lunch",
                "food_item": "Rice",
                "unit": "kg",
                "prepared_quantity": 5,
                "sold_quantity": 4,
                "wasted_quantity": 1,
            })


if __name__ == "__main__":
    unittest.main()
