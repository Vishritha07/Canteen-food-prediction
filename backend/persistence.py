"""Small SQLite persistence layer for admin-entered canteen records."""
import json
import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "canteen_records.db"


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL, weekday TEXT NOT NULL, meal_period TEXT NOT NULL,
            food_item TEXT NOT NULL, unit TEXT NOT NULL,
            planned_quantity REAL NOT NULL, predicted_quantity REAL NOT NULL,
            final_quantity REAL NOT NULL, potential_excess REAL NOT NULL,
            event_type TEXT NOT NULL, exam_type TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS daily_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_id INTEGER,
            date TEXT NOT NULL, meal_period TEXT NOT NULL, food_item TEXT NOT NULL,
            unit TEXT NOT NULL, prepared_quantity REAL NOT NULL,
            sold_quantity REAL NOT NULL, wasted_quantity REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(prediction_id) REFERENCES predictions(id)
        );
        CREATE TABLE IF NOT EXISTS food_overrides (
            name TEXT PRIMARY KEY, meal_period TEXT NOT NULL, category TEXT NOT NULL,
            unit TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
        );
        """)


def rows(query, params=()):
    with connect() as db:
        return [dict(r) for r in db.execute(query, params).fetchall()]


def insert_prediction(data):
    with connect() as db:
        values = tuple(data[k] for k in (
            "date", "weekday", "meal_period", "food_item", "unit",
            "planned_quantity", "predicted_quantity", "final_quantity",
            "potential_excess", "event_type", "exam_type"
        )) + (datetime.utcnow().isoformat(timespec="seconds"),)
        cur = db.execute("""INSERT INTO predictions
        (date,weekday,meal_period,food_item,unit,planned_quantity,predicted_quantity,
         final_quantity,potential_excess,event_type,exam_type,created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", values)
        return cur.lastrowid


def insert_daily(data):
    with connect() as db:
        values = tuple(data[k] for k in (
            "prediction_id", "date", "meal_period", "food_item", "unit",
            "prepared_quantity", "sold_quantity", "wasted_quantity"
        )) + (datetime.utcnow().isoformat(timespec="seconds"),)
        cur = db.execute("""INSERT INTO daily_records
        (prediction_id,date,meal_period,food_item,unit,prepared_quantity,sold_quantity,wasted_quantity,created_at)
        VALUES (?,?,?,?,?,?,?,?,?)""", values)
        return cur.lastrowid
