"""Migrate the local SQLite records into the configured PostgreSQL database."""

import sqlite3
from collections import Counter
from pathlib import Path

import psycopg
from psycopg import sql

if __package__:
    from .persistence import connect
else:
    from persistence import connect


SQLITE_PATH = Path(__file__).resolve().parent.parent / "canteen_records.db"
_UNRESOLVED_ID = object()

TABLES = {
    "predictions": {
        "columns": (
            "id", "date", "weekday", "meal_period", "food_item", "unit",
            "planned_quantity", "predicted_quantity", "final_quantity",
            "potential_excess", "event_type", "exam_type", "created_at",
        ),
        "primary_key": ("id",),
        "unique_keys": (("id",),),
        "identity": "id",
    },
    "daily_dates": {
        "columns": ("date", "event_type", "exam_type", "updated_at"),
        "primary_key": ("date",),
        "unique_keys": (("date",),),
    },
    "food_overrides": {
        "columns": ("name", "meal_period", "category", "unit", "active"),
        "primary_key": ("name",),
        "unique_keys": (("name",),),
    },
    "daily_records": {
        "columns": (
            "id", "prediction_id", "date", "meal_period", "food_item", "unit",
            "prepared_quantity", "sold_quantity", "wasted_quantity", "created_at",
        ),
        "primary_key": ("id",),
        "unique_keys": (("id",),),
        "identity": "id",
    },
    "daily_food_entries": {
        "columns": (
            "id", "date", "food_item", "quantity_available", "quantity_wasted",
            "quantity_demand", "actual_preparation", "updated_at",
        ),
        "primary_key": ("id",),
        "unique_keys": (("id",), ("date", "food_item")),
        "identity": "id",
    },
}

BOOLEAN_COLUMNS = {"food_overrides": ("active",)}
FOREIGN_KEYS = (
    ("daily_records", "prediction_id", "predictions", "id"),
    ("daily_food_entries", "date", "daily_dates", "date"),
)


class MigrationConflictError(RuntimeError):
    def __init__(self, source_counts, skipped, remapped, conflicts):
        super().__init__("Existing PostgreSQL rows conflict with SQLite data.")
        self.source_counts = source_counts
        self.skipped = skipped
        self.remapped = remapped
        self.conflicts = conflicts


class MigrationFailureError(RuntimeError):
    def __init__(self, source_counts, skipped, remapped, error_type):
        super().__init__("The migration transaction failed.")
        self.source_counts = source_counts
        self.skipped = skipped
        self.remapped = remapped
        self.error_type = error_type


def _read_sqlite_source():
    if not SQLITE_PATH.is_file():
        raise FileNotFoundError(f"SQLite database not found: {SQLITE_PATH}")

    source_rows = {}
    with sqlite3.connect(SQLITE_PATH.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")

        for table, definition in TABLES.items():
            columns = tuple(
                row["name"]
                for row in db.execute(f'PRAGMA table_info("{table}")')
            )
            if columns != definition["columns"]:
                raise RuntimeError(
                    f"Unexpected SQLite columns in {table}; migration stopped."
                )

            source_rows[table] = [
                dict(row) for row in db.execute(f'SELECT * FROM "{table}"')
            ]

        violations = db.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(
                "SQLite foreign-key check failed; migration stopped."
            )

    return source_rows


def _postgres_values(table, row):
    values = dict(row)
    for column in BOOLEAN_COLUMNS.get(table, ()):
        value = values[column]
        if value not in (0, 1, False, True):
            raise RuntimeError(
                f"Unexpected SQLite boolean value in {table}.{column}."
            )
        values[column] = bool(value)
    return values


def _equal(left, right):
    if left == right:
        return True
    if isinstance(left, float) and isinstance(right, float):
        return left != left and right != right
    return False


def _different_columns(table, expected, actual):
    return [
        column
        for column in TABLES[table]["columns"]
        if not _equal(expected[column], actual[column])
    ]


def _key_description(table, row):
    return {
        "+".join(key): tuple(row[column] for column in key)
        for key in TABLES[table]["unique_keys"]
    }


def _translated_source_values(
    table, source, id_maps, include_row_id=False, allow_unresolved=False
):
    values = _postgres_values(table, source)

    if table == "daily_records" and values["prediction_id"] is not None:
        parent_id = id_maps["predictions"].get(
            values["prediction_id"], values["prediction_id"]
        )
        if parent_id is _UNRESOLVED_ID and not allow_unresolved:
            raise RuntimeError(
                "Prediction ID mapping is unresolved; migration stopped."
            )
        values["prediction_id"] = parent_id

    identity = TABLES[table].get("identity")
    if include_row_id and identity:
        target_id = id_maps[table].get(source[identity], source[identity])
        if target_id is _UNRESOLVED_ID and not allow_unresolved:
            raise RuntimeError(
                f"ID mapping is unresolved for {table}; migration stopped."
            )
        values[identity] = target_id

    return values


def _matches_on_keys(db, table, row):
    definition = TABLES[table]
    columns = sql.SQL(", ").join(
        sql.Identifier(column) for column in definition["columns"]
    )
    matches = {}

    for key in definition["unique_keys"]:
        predicate = sql.SQL(" AND ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column))
            for column in key
        )
        query = sql.SQL("SELECT {} FROM {} WHERE {}").format(
            columns, sql.Identifier(table), predicate
        )
        for result in db.execute(query, tuple(row[column] for column in key)):
            identity = tuple(
                result[column] for column in definition["primary_key"]
            )
            match = matches.setdefault(
                identity, {"row": dict(result), "matched_keys": []}
            )
            match["matched_keys"].append(key)

    return list(matches.values())


def _preflight(db, source_rows, source_counts):
    pending = {table: [] for table in TABLES}
    skipped = Counter()
    remapped = Counter()
    conflicts = []
    id_maps = {
        table: {}
        for table, definition in TABLES.items()
        if definition.get("identity")
    }

    for table, rows in source_rows.items():
        definition = TABLES[table]
        primary_key = definition["primary_key"]
        natural_keys = tuple(
            key for key in definition["unique_keys"] if key != primary_key
        )
        identity = definition.get("identity")

        for source in rows:
            expected = _translated_source_values(
                table,
                source,
                id_maps,
                allow_unresolved=True,
            )
            matches = _matches_on_keys(db, table, expected)
            natural_matches = [
                match
                for match in matches
                if any(key in natural_keys for key in match["matched_keys"])
            ]

            if natural_matches:
                if len(matches) == 1 and not _different_columns(
                    table, expected, matches[0]["row"]
                ):
                    skipped[table] += 1
                    if identity:
                        id_maps[table][source[identity]] = matches[0]["row"][
                            identity
                        ]
                else:
                    differences = (
                        _different_columns(
                            table, expected, natural_matches[0]["row"]
                        )
                        if len(natural_matches) == 1
                        else ["multiple rows match unique keys"]
                    )
                    conflicts.append((
                        table,
                        _key_description(table, source),
                        differences or ["multiple rows match unique keys"],
                    ))
                    if identity:
                        id_maps[table][source[identity]] = _UNRESOLVED_ID
                continue

            if matches:
                if len(matches) != 1:
                    conflicts.append((
                        table,
                        _key_description(table, source),
                        ["multiple rows match primary keys"],
                    ))
                    if identity:
                        id_maps[table][source[identity]] = _UNRESOLVED_ID
                    continue

                differences = _different_columns(
                    table, expected, matches[0]["row"]
                )
                if not differences:
                    skipped[table] += 1
                    if identity:
                        id_maps[table][source[identity]] = matches[0]["row"][
                            identity
                        ]
                elif identity:
                    pending[table].append({
                        "source": source,
                        "remap_id": True,
                    })
                    id_maps[table][source[identity]] = _UNRESOLVED_ID
                    remapped[table] += 1
                else:
                    conflicts.append((
                        table,
                        _key_description(table, source),
                        differences,
                    ))
                continue

            pending[table].append({"source": source, "remap_id": False})
            if identity:
                id_maps[table][source[identity]] = source[identity]

    if not conflicts:
        for table in TABLES:
            accounted_for = len(pending[table]) + skipped[table]
            if accounted_for != source_counts[table]:
                raise RuntimeError(
                    f"Preflight accounting failed for {table}; migration stopped."
                )

    return pending, id_maps, skipped, remapped, conflicts


def _check_postgres_columns(db):
    for table, definition in TABLES.items():
        rows = db.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = %s
            ORDER BY ordinal_position
            """,
            (table,),
        ).fetchall()
        columns = tuple(row["column_name"] for row in rows)
        if table == "daily_food_entries":
            source_columns_in_postgres = tuple(
                column for column in columns if column != "quantity_excess"
            )
            extra_column = db.execute(
                """
                SELECT data_type, is_nullable, column_default
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = %s
                  AND column_name = 'quantity_excess'
                """,
                (table,),
            ).fetchone()
            if (
                source_columns_in_postgres != definition["columns"]
                or extra_column is None
                or extra_column["data_type"] != "double precision"
                or extra_column["is_nullable"] != "NO"
                or extra_column["column_default"] is None
            ):
                raise RuntimeError(
                    "Unexpected PostgreSQL columns in daily_food_entries; "
                    "migration stopped."
                )
        elif columns != definition["columns"]:
            raise RuntimeError(
                f"Unexpected PostgreSQL columns in {table}; migration stopped."
            )

        identity = definition.get("identity")
        if identity:
            column = db.execute(
                """
                SELECT is_identity, identity_generation
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = %s
                  AND column_name = %s
                """,
                (table, identity),
            ).fetchone()
            if (
                column is None
                or column["is_identity"] != "YES"
                or column["identity_generation"] != "BY DEFAULT"
            ):
                raise RuntimeError(
                    f"{table}.{identity} must be BY DEFAULT identity; "
                    "migration stopped."
                )


def _verify_source_rows(db, source_rows, id_maps):
    for table, definition in TABLES.items():
        columns = sql.SQL(", ").join(
            sql.Identifier(column) for column in definition["columns"]
        )
        key = definition["primary_key"]
        predicate = sql.SQL(" AND ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column))
            for column in key
        )
        query = sql.SQL("SELECT {} FROM {} WHERE {}").format(
            columns, sql.Identifier(table), predicate
        )

        for source in source_rows[table]:
            expected = _translated_source_values(
                table, source, id_maps, include_row_id=True
            )
            actual = db.execute(
                query, tuple(expected[column] for column in key)
            ).fetchone()
            if actual is None:
                raise RuntimeError(
                    f"PostgreSQL verification failed for {table}; "
                    "migration rolled back."
                )

            differences = _different_columns(table, expected, actual)
            if differences:
                raise RuntimeError(
                    f"PostgreSQL verification found differing values in "
                    f"{table}; migration rolled back."
                )

    for child, child_column, parent, parent_column in FOREIGN_KEYS:
        query = sql.SQL("SELECT 1 FROM {} WHERE {} = %s").format(
            sql.Identifier(parent), sql.Identifier(parent_column)
        )
        for source in source_rows[child]:
            parent_value = source[child_column]
            if child == "daily_records" and parent_value is not None:
                parent_value = id_maps["predictions"].get(
                    parent_value, parent_value
                )
            if parent_value is None:
                continue
            if db.execute(query, (parent_value,)).fetchone() is None:
                raise RuntimeError(
                    f"PostgreSQL relationship verification failed for "
                    f"{child}; migration rolled back."
                )

    for source in source_rows["daily_food_entries"]:
        count = db.execute(
            """
            SELECT COUNT(*) AS count
            FROM daily_food_entries
            WHERE date = %s AND food_item = %s
            """,
            (source["date"], source["food_item"]),
        ).fetchone()["count"]
        if count != 1:
            raise RuntimeError(
                "PostgreSQL natural-key verification failed for "
                "daily_food_entries; migration rolled back."
            )


def _restart_identity_sequences(db, schema_name, source_rows):
    for table, definition in TABLES.items():
        identity = definition.get("identity")
        if not identity:
            continue

        qualified_table = f"{schema_name}.{table}"
        sequence_name = db.execute(
            "SELECT pg_get_serial_sequence(%s, %s) AS sequence_name",
            (qualified_table, identity),
        ).fetchone()["sequence_name"]
        if not sequence_name:
            raise RuntimeError(
                f"Identity sequence not found for {table}; migration stopped."
            )

        state = db.execute(
            """
            SELECT sequence_info.last_value, sequence_info.increment_by,
                   sequence_info.start_value, sequence_info.cache_size,
                   sequence_info.min_value, sequence_info.max_value,
                   sequence_info.cycle,
                   namespace.nspname, relation.relname,
                   (
                       has_sequence_privilege(current_user, %s, 'SELECT')
                       OR has_sequence_privilege(current_user, %s, 'USAGE')
                   ) AS can_inspect
            FROM pg_class AS relation
            JOIN pg_namespace AS namespace
              ON namespace.oid = relation.relnamespace
            JOIN pg_sequences AS sequence_info
              ON sequence_info.schemaname = namespace.nspname
             AND sequence_info.sequencename = relation.relname
            WHERE relation.oid = to_regclass(%s)
            """,
            (sequence_name, sequence_name, sequence_name),
        ).fetchone()
        if (
            state is None
            or not state["can_inspect"]
            or state["increment_by"] <= 0
            or state["cycle"]
            or state["cache_size"] != 1
        ):
            raise RuntimeError(
                f"Identity sequence for {table} must be ascending, "
                "non-cycling, and safely inspectable with cache size 1; "
                "migration stopped."
            )

        max_id = db.execute(
            sql.SQL("SELECT MAX({}) AS max_id FROM {}").format(
                sql.Identifier(identity), sql.Identifier(table)
            )
        ).fetchone()["max_id"]
        source_max_id = max(
            (row[identity] for row in source_rows[table]),
            default=None,
        )
        current_value = state["last_value"]
        if current_value is None:
            current_value = state["start_value"] - state["increment_by"]
        high_water_mark = max(
            value
            for value in (max_id, source_max_id, current_value)
            if value is not None
        )
        restart_at = high_water_mark + state["increment_by"]
        if not state["min_value"] <= restart_at <= state["max_value"]:
            raise RuntimeError(
                f"Calculated restart value for {table} is outside the "
                "identity sequence bounds; migration stopped."
            )

        # ALTER ... RESTART is transactional; unlike setval, it rolls back.
        db.execute(
            sql.SQL(
                "ALTER TABLE {}.{} ALTER COLUMN {} RESTART WITH {}"
            ).format(
                sql.Identifier(state["nspname"]),
                sql.Identifier(table),
                sql.Identifier(identity),
                sql.Literal(restart_at),
            )
        )


def migrate():
    source_rows = _read_sqlite_source()
    source_counts = {
        table: len(rows) for table, rows in source_rows.items()
    }
    skipped = Counter()
    remapped = Counter()

    try:
        with connect() as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            _check_postgres_columns(db)
            pending, id_maps, skipped, remapped, conflicts = _preflight(
                db, source_rows, source_counts
            )
            if conflicts:
                raise MigrationConflictError(
                    source_counts, skipped, remapped, conflicts
                )

            schema_name = db.execute(
                "SELECT current_schema() AS schema_name"
            ).fetchone()["schema_name"]

            # Reserve IDs above every explicit source ID before generating remapped IDs.
            _restart_identity_sequences(db, schema_name, source_rows)

            inserted = Counter()
            for table, rows in pending.items():
                identity = TABLES[table].get("identity")
                for plan in rows:
                    source = plan["source"]
                    values = _translated_source_values(
                        table, source, id_maps
                    )
                    columns = list(TABLES[table]["columns"])

                    if plan["remap_id"]:
                        columns.remove(identity)

                    column_list = sql.SQL(", ").join(
                        sql.Identifier(column) for column in columns
                    )
                    placeholders = sql.SQL(", ").join(
                        sql.Placeholder() for _ in columns
                    )
                    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                        sql.Identifier(table), column_list, placeholders
                    )
                    if plan["remap_id"]:
                        query += sql.SQL(" RETURNING {}").format(
                            sql.Identifier(identity)
                        )

                    result = db.execute(
                        query, tuple(values[column] for column in columns)
                    )
                    if plan["remap_id"]:
                        id_maps[table][source[identity]] = result.fetchone()[
                            identity
                        ]
                    inserted[table] += 1

            _verify_source_rows(db, source_rows, id_maps)
            _restart_identity_sequences(db, schema_name, source_rows)

    except MigrationConflictError:
        raise
    except psycopg.errors.UniqueViolation as error:
        conflict = (
            error.diag.table_name or "unknown table",
            {"constraint": error.diag.constraint_name or "unique constraint"},
            ["concurrent insert detected"],
        )
        raise MigrationConflictError(
            source_counts, skipped, remapped, [conflict]
        ) from None
    except Exception as error:
        raise MigrationFailureError(
            source_counts, skipped, remapped, type(error).__name__
        ) from None

    return source_counts, inserted, skipped, remapped, []


def _print_summary(source_counts, inserted, skipped, remapped, conflicts):
    conflict_counts = Counter(conflict[0] for conflict in conflicts)
    print("Migration summary:")
    for table in TABLES:
        print(
            f"  {table}: source={source_counts.get(table, 0)}, "
            f"inserted={inserted.get(table, 0)}, "
            f"skipped_identical={skipped.get(table, 0)}, "
            f"remapped_ids={remapped.get(table, 0)}, "
            f"conflicts={conflict_counts[table]}"
        )


def main():
    try:
        source_counts, inserted, skipped, remapped, conflicts = migrate()
    except MigrationConflictError as error:
        print("Migration aborted; transaction rolled back.")
        _print_summary(
            error.source_counts,
            {},
            error.skipped,
            error.remapped,
            error.conflicts,
        )
        for table, key, differences in error.conflicts:
            print(
                f"  Conflict in {table} at {key}: "
                f"differing fields: {', '.join(differences)}"
            )
        return 1
    except MigrationFailureError as error:
        print(
            "Migration failed; transaction rolled back "
            f"({error.error_type})."
        )
        _print_summary(
            error.source_counts, {}, error.skipped, error.remapped, []
        )
        return 1
    except Exception as error:
        print(
            "Migration failed; transaction rolled back "
            f"({type(error).__name__})."
        )
        return 1

    _print_summary(source_counts, inserted, skipped, remapped, conflicts)
    print("Migration committed; source values and relationships verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
