"""Transactions: isolation levels, rollback, and two users at the same time."""

import threading
import time
from unittest import mock

import psycopg
from psycopg import IsolationLevel

import app as trainly
import db
from tests.helpers import WORKOUT_FORM, TrainlyTestCase, count, query


class IsolationLevels(TrainlyTestCase):

    def test_the_chosen_level_reaches_postgresql(self):
        with trainly.app.app_context():
            with db.transaction(IsolationLevel.READ_COMMITTED) as conn:
                level = conn.execute("SHOW transaction_isolation").fetchone()
                self.assertEqual(level["transaction_isolation"], "read committed")

            with db.transaction(IsolationLevel.REPEATABLE_READ, read_only=True) as conn:
                level = conn.execute("SHOW transaction_isolation").fetchone()
                read_only = conn.execute("SHOW transaction_read_only").fetchone()
                self.assertEqual(level["transaction_isolation"], "repeatable read")
                self.assertEqual(read_only["transaction_read_only"], "on")

    def test_a_read_only_transaction_refuses_writes(self):
        with trainly.app.app_context():
            with self.assertRaises(psycopg.errors.ReadOnlySqlTransaction):
                with db.transaction(IsolationLevel.REPEATABLE_READ, read_only=True) as conn:
                    conn.execute("DELETE FROM workouts")
        self.assertEqual(count("workouts"), 16)


class Rollback(TrainlyTestCase):
    """A workout and its exercises are saved together, or not at all."""

    def crash_while_saving_exercises(self):
        return mock.patch.object(
            trainly, "replace_exercises", side_effect=RuntimeError("simulated crash"))

    def test_add_saves_nothing_if_the_exercise_rows_fail(self):
        with self.crash_while_saving_exercises():
            with self.assertRaises(RuntimeError):
                self.client.post("/workouts/new", data=WORKOUT_FORM)
        self.assertEqual(count("workouts"), 16)  # the INSERT was rolled back

    def test_edit_changes_nothing_if_the_exercise_rows_fail(self):
        with self.crash_while_saving_exercises():
            with self.assertRaises(RuntimeError):
                self.client.post("/workouts/1/edit", data=WORKOUT_FORM)
        self.assertEqual(  # the UPDATE was rolled back: still 60 minutes
            query("SELECT duration_min FROM workouts WHERE workout_id = 1"), [(60,)])


class ReportSnapshot(TrainlyTestCase):
    """The report runs two queries: the rows, then the statistics.

    These tests run the same two queries the report runs, and have a second
    user insert a workout in between them.
    """

    def rows_and_counted(self, isolation_level):
        with trainly.app.app_context():
            with db.transaction(isolation_level, read_only=True) as conn:
                rows = conn.execute(trainly.WORKOUT_SELECT + trainly.WORKOUT_ORDER).fetchall()
                query("INSERT INTO workouts (member_id, type_id, location_id, "
                      "workout_date, duration_min, calories) "
                      "VALUES (1, 1, 1, '2026-12-01', 10, 10)")
                stats = conn.execute(trainly.STATS_SELECT).fetchone()
        return len(rows), stats["workout_count"]

    def test_repeatable_read_keeps_rows_and_statistics_in_step(self):
        self.assertEqual(self.rows_and_counted(IsolationLevel.REPEATABLE_READ), (16, 16))

    def test_read_committed_would_let_them_disagree(self):
        # This is the problem REPEATABLE READ solves: 16 rows shown, 17 counted.
        self.assertEqual(self.rows_and_counted(IsolationLevel.READ_COMMITTED), (16, 17))


class TwoUsersSavingTheSameWorkout(TrainlyTestCase):

    def test_the_second_save_waits_for_the_first(self):
        # User 1 has changed workout 1 but has not committed yet.
        first = psycopg.connect(db.DATABASE_URL)
        first.execute("UPDATE workouts SET duration_min = 11 WHERE workout_id = 1")
        first.execute("DELETE FROM workout_exercises WHERE workout_id = 1")
        first.execute("INSERT INTO workout_exercises VALUES (1, 3, 1, 1)")

        # User 2 saves the same workout through the app.
        form = dict(WORKOUT_FORM, duration_min="22", exercise_ids=["5", "8"],
                    sets_5="2", reps_5="2", sets_8="2", reps_8="2")
        second = threading.Thread(
            target=lambda: trainly.app.test_client().post("/workouts/1/edit", data=form))
        second.start()
        try:
            self.assertTrue(self.someone_is_waiting_for_a_lock(),
                            "user 2 should be waiting for user 1 to commit")
        finally:
            first.commit()
            first.close()
            second.join(timeout=10)

        # User 2 went last, so workout 1 holds exactly user 2's values.
        self.assertEqual(
            query("SELECT duration_min FROM workouts WHERE workout_id = 1"), [(22,)])
        self.assertEqual(
            query("SELECT exercise_id, sets FROM workout_exercises "
                  "WHERE workout_id = 1 ORDER BY exercise_id"),
            [(5, 2), (8, 2)])

    @staticmethod
    def someone_is_waiting_for_a_lock(timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            waiting = query("SELECT COUNT(*) FROM pg_stat_activity "
                            "WHERE datname = current_database() AND wait_event_type = 'Lock'")
            if waiting[0][0]:
                return True
            time.sleep(0.05)
        return False
