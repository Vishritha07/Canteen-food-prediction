
"""SQLite persistence layer for the canteen prediction system and daily records."""

import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "canteen_records.db"


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize():
    """Create required tables without deleting existing records."""

    with connect() as db:
        db.executescript("""
        -- Existing prediction history
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            weekday TEXT NOT NULL,
            meal_period TEXT NOT NULL,
            food_item TEXT NOT NULL,
            unit TEXT NOT NULL,
            planned_quantity REAL NOT NULL,
            predicted_quantity REAL NOT NULL,
            final_quantity REAL NOT NULL,
            potential_excess REAL NOT NULL,
            event_type TEXT NOT NULL,
            exam_type TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        -- Existing daily records (kept for backward compatibility)
        CREATE TABLE IF NOT EXISTS daily_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_id INTEGER,
            date TEXT NOT NULL,
            meal_period TEXT NOT NULL,
            food_item TEXT NOT NULL,
            unit TEXT NOT NULL,
            prepared_quantity REAL NOT NULL,
            sold_quantity REAL NOT NULL,
            wasted_quantity REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(prediction_id) REFERENCES predictions(id)
        );

        -- Existing food menu overrides
        CREATE TABLE IF NOT EXISTS food_overrides (
            name TEXT PRIMARY KEY,
            meal_period TEXT NOT NULL,
            category TEXT NOT NULL,
            unit TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );

        -- One event and exam selection per date
        CREATE TABLE IF NOT EXISTS daily_dates (
            date TEXT PRIMARY KEY,
            event_type TEXT NOT NULL DEFAULT 'None',
            exam_type TEXT NOT NULL DEFAULT 'None',
            updated_at TEXT NOT NULL
        );

        -- New daily food entries, independent of predictions
        CREATE TABLE IF NOT EXISTS daily_food_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            food_item TEXT NOT NULL,
            quantity_available REAL NOT NULL,
            quantity_wasted REAL NOT NULL DEFAULT 0,
            quantity_demand REAL NOT NULL DEFAULT 0,
            actual_preparation REAL NOT NULL,
            updated_at TEXT NOT NULL,

            UNIQUE(date, food_item),

            FOREIGN KEY(date) REFERENCES daily_dates(date)
                ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_daily_food_entries_date
        ON daily_food_entries(date);

        CREATE INDEX IF NOT EXISTS idx_predictions_date
        ON predictions(date);
        """)


def rows(query, params=()):
    """Return database rows as dictionaries."""

    with connect() as db:
        return [
            dict(row)
            for row in db.execute(query, params).fetchall()
        ]


# --------------------------------------------------
# EXISTING PREDICTION FUNCTIONS
# --------------------------------------------------

def insert_prediction(data):
    with connect() as db:
        values = tuple(data[key] for key in (
            "date", "weekday", "meal_period", "food_item", "unit",
            "planned_quantity", "predicted_quantity", "final_quantity",
            "potential_excess", "event_type", "exam_type"
        )) + (datetime.utcnow().isoformat(timespec="seconds"),)

        cur = db.execute("""
            INSERT INTO predictions (
                date, weekday, meal_period, food_item, unit,
                planned_quantity, predicted_quantity, final_quantity,
                potential_excess, event_type, exam_type, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, values)

        return cur.lastrowid


# --------------------------------------------------
# EXISTING DAILY RECORD FUNCTION
# Kept for backward compatibility
# --------------------------------------------------

def insert_daily(data):
    with connect() as db:
        values = tuple(data[key] for key in (
            "prediction_id", "date", "meal_period", "food_item", "unit",
            "prepared_quantity", "sold_quantity", "wasted_quantity"
        )) + (datetime.utcnow().isoformat(timespec="seconds"),)

        cur = db.execute("""
            INSERT INTO daily_records (
                prediction_id, date, meal_period, food_item, unit,
                prepared_quantity, sold_quantity, wasted_quantity, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, values)

        return cur.lastrowid


# --------------------------------------------------
# NEW DAILY RECORD FUNCTIONS
# --------------------------------------------------

def save_daily_date(record_date, event_type, exam_type):
    """Create or update the event and exam details for one date."""

    updated_at = datetime.utcnow().isoformat(timespec="seconds")

    with connect() as db:
        db.execute("""
            INSERT INTO daily_dates (
                date, event_type, exam_type, updated_at
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                event_type = excluded.event_type,
                exam_type = excluded.exam_type,
                updated_at = excluded.updated_at
        """, (record_date, event_type, exam_type, updated_at))


def upsert_daily_food_entry(data):
    """
    Insert or update one food's daily record.

    A food item can have only one entry per date.
    """

    updated_at = datetime.utcnow().isoformat(timespec="seconds")

    with connect() as db:
        cur = db.execute("""
            INSERT INTO daily_food_entries (
                date,
                food_item,
                quantity_available,
                quantity_wasted,
                quantity_demand,
                actual_preparation,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(date, food_item) DO UPDATE SET
                quantity_available = excluded.quantity_available,
                quantity_wasted = excluded.quantity_wasted,
                quantity_demand = excluded.quantity_demand,
                actual_preparation = excluded.actual_preparation,
                updated_at = excluded.updated_at
        """, (
            data["date"],
            data["food_item"],
            data["quantity_available"],
            data["quantity_wasted"],
            data["quantity_demand"],
            data["actual_preparation"],
            updated_at
        ))

        return cur.lastrowid


def get_daily_date(record_date):
    """Get event and exam details for a date."""

    result = rows(
        "SELECT * FROM daily_dates WHERE date = ?",
        (record_date,)
    )

    return result[0] if result else None


def get_daily_food_entries(record_date):
    """Get all saved food entries for a date."""

    return rows("""
        SELECT *
        FROM daily_food_entries
        WHERE date = ?
        ORDER BY food_item
    """, (record_date,))


def get_all_daily_food_entries():
    """Get all saved daily food entries."""

    return rows("""
        SELECT *
        FROM daily_food_entries
        ORDER BY date DESC, food_item
    """)


def delete_daily_food_entry(record_date, food_item):
    """Delete one food entry for a date."""

    with connect() as db:
        db.execute("""
            DELETE FROM daily_food_entries
            WHERE date = ? AND food_item = ?
        """, (record_date, food_item))
