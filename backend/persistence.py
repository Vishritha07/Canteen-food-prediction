"""SQLite persistence for canteen predictions and date events."""

import sqlite3
from datetime import datetime
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent.parent / "canteen_records.db"


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def initialize():
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                weekday TEXT NOT NULL,
                meal_period TEXT NOT NULL,
                food_item TEXT NOT NULL,
                unit TEXT NOT NULL,
                predicted_quantity REAL NOT NULL CHECK (predicted_quantity >= 0),
                final_quantity REAL NULL CHECK (final_quantity IS NULL OR final_quantity >= 0),
                actual_wastage REAL NULL CHECK (actual_wastage IS NULL OR actual_wastage >= 0),
                actual_unmet_demand REAL NULL CHECK (actual_unmet_demand IS NULL OR actual_unmet_demand >= 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (date, meal_period, food_item),
                CHECK (
                    COALESCE(actual_wastage, 0) = 0
                    OR COALESCE(actual_unmet_demand, 0) = 0
                )
            );
            CREATE TABLE IF NOT EXISTS daily_dates (
                date TEXT PRIMARY KEY,
                event_type TEXT NOT NULL DEFAULT 'None',
                exam_type TEXT NOT NULL DEFAULT 'None',
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS food_overrides (
                name TEXT PRIMARY KEY,
                meal_period TEXT NOT NULL,
                category TEXT NOT NULL,
                unit TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            );
            CREATE INDEX IF NOT EXISTS idx_predictions_date ON predictions(date);
            CREATE INDEX IF NOT EXISTS idx_predictions_date_meal_food
                ON predictions(date, meal_period, food_item);
            """
        )
        columns = {
            row["name"]
            for row in db.execute("PRAGMA table_info(predictions)").fetchall()
        }
        if "planned_quantity" not in columns:
            db.execute(
                "ALTER TABLE predictions ADD COLUMN planned_quantity "
                "REAL NULL CHECK (planned_quantity IS NULL OR planned_quantity >= 0)"
            )
        if "event_type" not in columns:
            db.execute(
                "ALTER TABLE predictions ADD COLUMN event_type TEXT NULL"
            )
        if "exam_type" not in columns:
            db.execute(
                "ALTER TABLE predictions ADD COLUMN exam_type TEXT NULL"
            )


def rows(query, params=()):
    with connect() as db:
        return [dict(row) for row in db.execute(query, params).fetchall()]


def insert_prediction(data):
    now = datetime.utcnow().isoformat(timespec="seconds")
    with connect() as db:
        db.execute(
            """
            INSERT INTO predictions
                (date, weekday, meal_period, food_item, unit,
                 planned_quantity, predicted_quantity, event_type, exam_type,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date, meal_period, food_item) DO UPDATE SET
                weekday=excluded.weekday,
                unit=excluded.unit,
                planned_quantity=excluded.planned_quantity,
                predicted_quantity=excluded.predicted_quantity,
                event_type=excluded.event_type,
                exam_type=excluded.exam_type,
                updated_at=excluded.updated_at
            """,
            (
                data["date"],
                data["weekday"],
                data["meal_period"],
                data["food_item"],
                data["unit"],
                data["planned_quantity"],
                data["predicted_quantity"],
                data["event_type"],
                data["exam_type"],
                now,
                now,
            ),
        )
        row = db.execute(
            """
            SELECT * FROM predictions
            WHERE date=? AND meal_period=? AND food_item=?
            """,
            (data["date"], data["meal_period"], data["food_item"]),
        ).fetchone()
        return dict(row)


def confirm_final_quantity(prediction_id, final_quantity):
    now = datetime.utcnow().isoformat(timespec="seconds")
    with connect() as db:
        cur = db.execute(
            "UPDATE predictions SET final_quantity=?, updated_at=? WHERE id=?",
            (final_quantity, now, prediction_id),
        )
        return cur.rowcount


def save_prediction_outcome(prediction_id, actual_wastage, actual_unmet_demand):
    now = datetime.utcnow().isoformat(timespec="seconds")
    with connect() as db:
        cur = db.execute(
            """
            UPDATE predictions
            SET actual_wastage=?, actual_unmet_demand=?, updated_at=?
            WHERE id=?
            """,
            (actual_wastage, actual_unmet_demand, now, prediction_id),
        )
        return cur.rowcount


def upsert_daily_event(date, event_type, exam_type):
    now = datetime.utcnow().isoformat(timespec="seconds")
    with connect() as db:
        db.execute(
            """
            INSERT INTO daily_dates(date, event_type, exam_type, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                event_type=excluded.event_type,
                exam_type=excluded.exam_type,
                updated_at=excluded.updated_at
            """,
            (date, event_type, exam_type, now),
        )
