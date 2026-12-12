"""Measures what the indexes in schema.sql buy, on 200,000 generated workouts.

Builds a scratch database (trainly_bench) on the local PostgreSQL server, runs
the Workouts page query and the report queries with the indexes and again
without them, prints the timings and the index each query used, then drops
the scratch database. The real database is never touched.

Run:  .venv/bin/python index_benchmark.py
"""

import os
import re
from datetime import date

import psycopg

SERVER = "postgresql://localhost:5433/"
os.environ["DATABASE_URL"] = SERVER + "trainly_bench"  # before importing app

with psycopg.connect(SERVER + "postgres", autocommit=True) as admin:
    admin.execute("DROP DATABASE IF EXISTS trainly_bench")
    admin.execute("CREATE DATABASE trainly_bench")

import app
import db

db.init_db()

OCTOBER = [date(2026, 10, 1), date(2026, 10, 31)]
BY_DATE = " WHERE w.workout_date >= %s AND w.workout_date <= %s"
BY_MEMBER = " WHERE w.member_id = %s"

# The same SQL the app runs.
QUERIES = [
    ("Workouts page (newest 50)",
     app.WORKOUT_SELECT + app.WORKOUT_ORDER + " LIMIT %s", [app.RECENT_LIMIT]),
    ("Report: one month",
     app.WORKOUT_SELECT + BY_DATE + app.WORKOUT_ORDER, OCTOBER),
    ("Report: one member",
     app.WORKOUT_SELECT + BY_MEMBER + app.WORKOUT_ORDER, [777]),
    ("Report: one member, one month",
     app.WORKOUT_SELECT + BY_MEMBER + " AND w.workout_date >= %s AND w.workout_date <= %s"
     + app.WORKOUT_ORDER, [777] + OCTOBER),
]


def measure(conn, sql, params):
    """Return (fastest run in ms, how PostgreSQL reached the workouts table)."""
    best, access = None, "sequential scan"
    for _ in range(4):
        cursor = psycopg.ClientCursor(conn)
        plan = [row[0] for row in cursor.execute(
            "EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF) " + sql, params)]
        ms = float(re.search(r"Execution Time: ([\d.]+)", plan[-1]).group(1))
        best = ms if best is None else min(best, ms)
        used = re.search(r"(idx_workouts_\w+)", "\n".join(plan))
        if used:
            access = used.group(1)
    return best, access


with psycopg.connect(SERVER + "trainly_bench", autocommit=True) as conn:
    conn.execute(
        "INSERT INTO members (name, email) "
        "SELECT 'Member ' || g, 'member' || g || '@example.com' "
        "FROM generate_series(1, 2000) g")
    conn.execute(
        "INSERT INTO workouts (member_id, type_id, location_id, workout_date, "
        "                      duration_min, calories) "
        "SELECT 1 + floor(random() * 2005)::int, 1 + floor(random() * 5)::int, "
        "       1 + floor(random() * 4)::int, "
        "       DATE '2024-01-01' + floor(random() * 1075)::int, "
        "       15 + floor(random() * 90)::int, 100 + floor(random() * 600)::int "
        "FROM generate_series(1, 200000)")
    conn.execute(
        "INSERT INTO workout_exercises (workout_id, exercise_id, sets, reps) "
        "SELECT workout_id, (workout_id % 12) + 1, 3, 10 FROM workouts WHERE workout_id > 16 "
        "UNION ALL "
        "SELECT workout_id, ((workout_id + 5) % 12) + 1, 3, 10 FROM workouts WHERE workout_id > 16")
    conn.execute("ANALYZE")
    workouts = conn.execute("SELECT COUNT(*) FROM workouts").fetchone()[0]

    with_indexes = [measure(conn, sql, params) for _, sql, params in QUERIES]
    conn.execute("DROP INDEX idx_workouts_date, idx_workouts_member_date")
    conn.execute("ANALYZE")
    without_indexes = [measure(conn, sql, params) for _, sql, params in QUERIES]

print(f"\n{workouts:,} workouts in the scratch database\n")
print(f"{'Query':32}{'With indexes':>14}{'Without':>12}   Index used")
for (label, _, _), (fast, access), (slow, _) in zip(QUERIES, with_indexes, without_indexes):
    print(f"{label:32}{fast:>11.2f} ms{slow:>9.2f} ms   {access}")

with psycopg.connect(SERVER + "postgres", autocommit=True) as admin:
    admin.execute("DROP DATABASE trainly_bench")
