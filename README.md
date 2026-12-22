# Canteen Food Preparation Prediction System

The project combines a React frontend, a FastAPI backend, PostgreSQL persistence
and two Random Forest regressors to support canteen preparation planning. The
frontend navigation exposes **Overview**, **Predictions**, **Food Items**,
**Daily Records** and **Historical Records**. Data Analytics remains
implemented but is hidden from navigation. Existing backend APIs and database
tables for legacy records and menu management remain available.

## Architecture

- `frontend/` contains the Vite/React application.
- `backend/main.py` serves prediction, menu, daily outcome and history APIs.
- `backend/persistence.py` connects to PostgreSQL using `DATABASE_URL` from
  `backend/.env`; credentials must not be committed or printed.
- `backend/attendance_estimator.py` validates the extracted daily attendance
  history and estimates future attendance using only earlier dates.
- `backend/model_loader.py` validates and loads the two unit-specific models,
  the attendance estimator and menu metadata.
- `notebooks/` contains the preprocessing, chronological split, training and
  diagnostics scripts.
- `dataset/` contains the source datasets and generated train/test data.
- `models/` and `reports/` contain the trained artifacts and evaluation outputs.

## Prediction model

The target is `Actual_Preparation`. For the historical training data, it is
validated against the source outcome relationship:

```text
Quantity_Available - Quantity_Wasted + Quantity_Demand
```

The operational daily-entry flow uses a different, explicit meaning for the
same-named field: `actual_preparation` is the physical quantity the user says
was prepared. The baseline food-model features are:

1. `DayOfMonth`
2. `Month`
3. `DayOfWeek`
4. `Meal_Type`
5. `Event_Type`
6. `Exam_Type`
7. `Food_Item`

The attendance-enhanced candidate adds the five estimated attendance/visit
features in the order listed in the next section. `Product_Type` remains menu
metadata used for validating requests; it is not a model feature. Separate
Random Forests are trained for kilograms and pieces. The deployed model for
each unit is selected independently using chronological validation within the
training data; attendance is included only when it improves both validation
MAE and RMSE.
The date split is chronological and grouped by date, so records from one date
cannot cross between training and test sets. Hyperparameter validation also
uses chronological folds within the training data.

### Historical attendance estimation

`notebooks/02_preprocessing.py` extracts `dataset/daily_attendance_history.csv`
from the latest `food_preparation_training_dataset.csv`. It keeps exactly one
row per date with `Date`, `Day`, `Event_Type`, `Exam_Type`,
`Engineering_Attendance`, `Engineering_Canteen_Visits`,
`Degree_Student_Visits`, `PU_Student_Visits` and `Diploma_Student_Visits`.
The extractor rejects inconsistent repeated values, duplicate dates, missing
or invalid counts, negative counts and a `Day` that does not match `Date`.
It does not use the separate, outdated attendance CSV or alter the source
food-preparation dataset.

At prediction time, the estimator averages matching historical dates, backing
off from weekday + event + exam to less-specific weekday/event/exam contexts
and finally all earlier history. Contexts need at least three dates except
the final all-history fallback. Attendance for a prediction date is always
calculated using dates strictly before it; unseen event/exam combinations
therefore fall back without reading future actual attendance. The response
labels these values as estimates, not recorded attendance.

### Dataset and evaluation

The current source training CSV contains 9,269 rows. Preprocessing selects 19
prepared-food items (6 measured in kg and 13 measured in pieces), producing
5,681 food rows over 299 dates from 2025-01-06 through 2025-12-19. The first
date is excluded from food-model training because no earlier attendance
history exists, leaving 5,662 rows. The chronological 80/20 split contains
4,522 training rows across 238 dates and 1,140 test rows across the final 60
dates (2025-10-11 through 2025-12-19).

Evaluation uses the held-out dates as-is. The food-item-mean baseline is
calculated using training rows only; no test outcomes are used to construct
it. Baseline and attendance-enhanced Random Forests use the same split and
chronological cross-validation folds. The following held-out metrics come
from the current run; model selection used training-only CV, not these test
metrics:

| Unit | Candidate | CV MAE | CV RMSE | Test MAE | Test RMSE | Test R² |
|---|---|---:|---:|---:|---:|---:|
| kg | Baseline Random Forest | 0.236316 | 0.350311 | 0.220765 | 0.318809 | 0.915185 |
| kg | Attendance-enhanced Random Forest (selected) | 0.231382 | 0.348681 | 0.206166 | 0.291948 | 0.928875 |
| pieces | Baseline Random Forest | 6.077189 | 10.081049 | 5.395830 | 8.670520 | 0.959292 |
| pieces | Attendance-enhanced Random Forest (selected) | 6.054970 | 9.820955 | 5.026056 | 7.744937 | 0.967519 |

On this chronological holdout, the enhanced candidate reduced MAE and RMSE
for both units (kg MAE 0.220765 to 0.206166; pieces MAE 5.395830 to
5.026056). This supports selecting the enhanced candidate for both units; it
does not establish that attendance features will improve future datasets.
The separate training-only food-item-mean comparator is retained in
`reports/model_evaluation.csv`.

The attendance estimator was also evaluated on those same 60 held-out dates,
using only earlier daily records for each estimate:

| Target | MAE | RMSE | R² | Expanding-mean MAE |
|---|---:|---:|---:|---:|
| Engineering Attendance | 28.716667 | 36.376503 | 0.818581 | 69.066667 |
| Engineering Canteen Visits | 24.516667 | 51.661236 | 0.772638 | 75.733333 |
| Degree Student Visits | 10.633333 | 25.237538 | 0.732465 | 32.116667 |
| PU Student Visits | 9.650000 | 21.838422 | 0.713053 | 27.966667 |
| Diploma Student Visits | 5.133333 | 11.934544 | 0.751531 | 16.666667 |

Full attendance estimates, comparison metrics, model predictions and graphs
are saved in `reports/attendance_model_evaluation.csv`,
`reports/attendance_test_predictions.csv`, `reports/food_model_comparison.csv`,
`reports/test_predictions.csv` and `reports/diagnostics/`.

The source dataset is used as provided. A separate provenance record or
synthetic-data generator was not identified in the project, so no generator
provenance is claimed here.

### Retraining and diagnostics

Run these commands from the repository root with the project dependencies
installed:

```powershell
python notebooks/02_preprocessing.py
python notebooks/03_train_test_split.py
python notebooks/04_train_evaluate.py
python notebooks/05_model_diagnostics.py
```

Preprocessing first writes the validated one-row-per-day attendance file; the
split script then adds causal, walk-forward attendance estimates to food rows.
The training step evaluates both feature sets and overwrites the active model
and feature-list artifacts with the selected model. It also saves enhanced
candidate artifacts and comparison reports. Diagnostics refresh the
actual-versus-predicted, residual, per-food/meal/event/exam and feature
importance reports and graphs. Retain the chronological split and do not use
test outcomes to tune or select a model.

## Actual preparation, demand and excess

After a prediction is saved, the user may enter the physical amount actually
prepared. For a prediction-linked entry, the backend compares that amount with
the saved model recommendation:

```text
quantity_demand = max(predicted_quantity - actual_preparation, 0)
quantity_excess = max(actual_preparation - predicted_quantity, 0)
```

The saved `actual_preparation` and `quantity_available` remain equal to the
entered physical amount. Calculated excess is stored separately from measured
`quantity_wasted`; prediction-linked entries do not silently treat calculated
excess as measured waste. Thus, for a 5-unit requirement:

| Actual prepared | Unmet demand | Calculated excess |
|---:|---:|---:|
| 4 | 1 | 0 |
| 5 | 0 | 0 |
| 6 | 0 | 1 |

Piece quantities must be whole numbers. Quantities must be finite and
non-negative. The database enforces a non-negative `quantity_excess`.

### Required manual PostgreSQL schema step

Before deploying the updated backend, apply
[`backend/migrations/20261222_add_quantity_excess.sql`](backend/migrations/20261222_add_quantity_excess.sql)
manually to the configured PostgreSQL database (for example, in the Supabase
SQL editor). This adds one column to `daily_food_entries`; it does not recreate
tables or alter unrelated tables. The backend checks that this column exists
and fails clearly if it has not been applied. The application does not execute
this migration automatically.

The SQLite-to-PostgreSQL data migration is a separate operation. The script
[`backend/migrate_sqlite_to_postgres.py`](backend/migrate_sqlite_to_postgres.py)
is not run by the application or by the model workflow.

## API and frontend

The frontend uses `VITE_API_BASE_URL`, defaulting to
`http://127.0.0.1:8000`. The backend currently allows the Vite development
origins `http://localhost:5173` and `http://127.0.0.1:5173`.

Relevant endpoints include:

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/options` | Prediction choices and model metadata |
| POST | `/api/predict` | Generate a kg or pieces recommendation |
| POST | `/api/predictions` | Save a confirmed prediction |
| GET | `/api/predictions` | Retrieve prediction history |
| POST | `/api/daily-records` | Save a prediction-linked outcome batch or a legacy daily record |
| GET | `/api/daily-records?date=YYYY-MM-DD` | Retrieve per-food entries for a date |
| GET | `/api/daily-records` | Retrieve legacy daily records |
| GET | `/api/records` | Retrieve predictions joined with saved outcomes |
| GET/POST/PATCH | `/api/food-items...` | Retained menu management operations |

`POST /api/predict` returns an `attendance_estimates` object with all five
attendance/visit values plus an estimation-context label. The frontend displays
these separately from the predicted food quantity.

Historical-record and other legacy API routes remain in the backend even though
their sections are not linked from the current frontend navigation.

### Prediction updates and Overview totals

Saving the same food item for the same date and meal period updates the
highest-ID matching prediction row instead of inserting another row. Existing
duplicate rows are retained; the Overview counts only the highest-ID record
for each `(date, meal_period, food_item)` key. Different dates, meal periods
and food items remain independent.

Overview totals are separated by unit. Total Prepared sums each current
record's administrator-confirmed `final_quantity`. Estimated excess and unmet
demand compare the initial `planned_quantity` with the
`predicted_quantity`; they are estimates, not measured wastage.

## Setup and run

Install backend dependencies from `requirements.txt`, configure the PostgreSQL
`DATABASE_URL` privately in `backend/.env`, and apply the manual schema step
above before starting the API:

```powershell
python -m pip install -r requirements.txt
uvicorn backend.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

For a production frontend bundle, run `npm run build` from `frontend/`.

## Tests

From the repository root, run the focused backend tests:

```powershell
python -m unittest discover -s tests -v
```

The attendance-focused tests can also be run alone:

```powershell
python -m unittest tests.test_attendance_estimator -v
```

The quantity calculations are also tested with Node's built-in test runner:

```powershell
cd frontend
node --test src/quantityAnalysis.test.js
```

Frontend lint and production build:

```powershell
npm run lint
npm run build
```

Backend API tests use mocked persistence and do not write to Supabase. Live
PostgreSQL write/persistence integration has not been run; perform it only after
the manual schema step and with an explicitly approved test-data and cleanup
plan. The SQLite database is not modified by the preprocessing, training,
diagnostics or application test commands.
