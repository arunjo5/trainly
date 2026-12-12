"""Shared pieces for the tests."""

import re
import unittest

import psycopg

import app as trainly
import db

# A valid "Add workout" form: Alex Rivera, Strength, Downtown Fitness,
# 90 minutes, 600 calories, with Deadlift (5 x 5) and Pull-Up (3 x 8).
WORKOUT_FORM = {
    "member_id": "1",
    "type_id": "1",
    "location_id": "2",
    "workout_date": "2026-11-10",
    "duration_min": "90",
    "calories": "600",
    "notes": "Test workout",
    "exercise_ids": ["2", "5"],
    "sets_2": "5", "reps_2": "5",
    "sets_5": "3", "reps_5": "8",
}


def query(sql, *params):
    """Run SQL on a separate connection, the way a second user would."""
    with psycopg.connect(db.DATABASE_URL, autocommit=True) as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchall() if cursor.description else []


def count(table):
    return query(f"SELECT COUNT(*) FROM {table}")[0][0]


def stat(html, label):
    """Read one number from the report's statistics cards."""
    match = re.search(
        r'<span class="value">([^<]*)</span><span class="label">' + re.escape(label), html)
    return match.group(1) if match else None


class TrainlyTestCase(unittest.TestCase):
    """Every test starts from the sample data in seed.sql: 16 workouts."""

    def setUp(self):
        db.init_db()
        trainly.app.testing = True  # errors surface in the test, not as a 500 page
        self.client = trainly.app.test_client()

    def page(self, path, **params):
        return self.client.get(path, query_string=params).get_data(as_text=True)
