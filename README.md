# Canteen Food Preparation Prediction System

The project combines a React frontend, a FastAPI backend, PostgreSQL persistence
and two Random Forest regressors to support canteen preparation planning. The
frontend exposes three sections: **Overview**, **Predictions** and **Data
Analytics**. Existing backend APIs and database tables for legacy records and
menu management remain available.

## Architecture

- `frontend/` contains the Vite/React application.
- `backend/main.py` serves prediction, menu, daily outcome and history APIs.
- `backend/persistence.py` connects to PostgreSQL using `DATABASE_URL` from
  `backend/.env`; credentials must not be committed or printed.
- `backend/model_loader.py` validates and loads the two unit-specific models and
  derives menu metadata from the datasets.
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
was prepared. The model input has seven features, in this order:

1. `DayOfMonth`
2. `Month`
3. `DayOfWeek`
4. `Meal_Type`
5. `Event_Type`
6. `Exam_Type`
7. `Food_Item`

`Product_Type` remains menu metadata used for validating requests; it is not a
model feature. The pipeline trains separate models for kilograms and pieces.
The date split is chronological and grouped by date, so records from one date
cannot cross between training and test sets. Hyperparameter validation also
uses chronological folds within the training data.

### Dataset and evaluation

The current source training CSV contains 9,269 rows. Preprocessing selects 19
prepared-food items (6 measured in kg and 13 measured in pieces), producing
5,681 rows over 299 dates from 2025-11-03 through 2026-11-30. The current
80/20 chronological split contains 4,541 training rows across 239 dates and
1,140 held-out test rows across the final 60 dates (2026-09-11 through
2026-11-30).

Evaluation uses the held-out dates as-is. The food-item-mean baseline is
calculated using training rows only; no test outcomes are used to construct
it. Metrics from the current Random Forest training run are:

| Unit | Test rows | Random Forest MAE | Random Forest RMSE | Random Forest R² | Training-only baseline MAE | Baseline RMSE | Baseline R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| kg | 360 | 1.009796 | 1.234200 | 0.313813 | 1.232822 | 1.518937 | -0.039323 |
| pieces | 780 | 10.632324 | 12.622891 | 0.021459 | 10.491412 | 12.699405 | 0.009560 |

The pieces model has slightly higher MAE than the simple training-only
food-item baseline, and its R² is close to zero. This is a material limitation,
not a reason to alter the test split or report inflated scores. See
`reports/model_evaluation.csv` and the diagnostic reports for the full metrics
and error breakdowns.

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

The training step overwrites the active unit-specific model and feature-list
artifacts, plus `reports/model_evaluation.csv`,
`reports/test_predictions.csv` and `reports/feature_importance.csv`.
Diagnostics refresh the error summaries, per-food/meal/event/exam tables and
graphs under `reports/`. Retain the chronological split and do not use test
outcomes to tune or select a model.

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
