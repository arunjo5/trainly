"""CS348 Project - Trainly: a gym workout log (Flask + PostgreSQL, raw SQL)."""

import os
from datetime import date

from flask import Flask, abort, flash, redirect, render_template, request, url_for
from psycopg import IsolationLevel

import db

# The stylesheet lives in public/ so the cloud host can serve it directly.
app = Flask(__name__, static_folder="public/static")
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret")  # for flash messages
app.teardown_appcontext(db.close_db)

_database_ready = False


@app.before_request
def ensure_database():
    """On the first request, create the tables and sample data if they are missing."""
    global _database_ready
    if not _database_ready:
        if not db.tables_exist():
            db.init_db()
        _database_ready = True

# How many workouts the Workouts page shows (newest first).
RECENT_LIMIT = 50

# One row per workout, joined to its member, type and location, with the
# exercises from the supporting table collapsed into one column.
# Queries are assembled as WORKOUT_SELECT + where + WORKOUT_ORDER, where every
# piece is fixed text written in this file. User input is never part of the SQL
# text; it is always sent separately through %s placeholders.
WORKOUT_SELECT = """
    SELECT w.workout_id, w.workout_date, w.duration_min, w.calories, w.notes,
           m.name AS member, t.name AS type, l.name AS location,
           (SELECT STRING_AGG(e.name, ', ' ORDER BY e.name)
            FROM workout_exercises we
            JOIN exercises e ON e.exercise_id = we.exercise_id
            WHERE we.workout_id = w.workout_id) AS exercises
    FROM workouts w
    JOIN members m       ON m.member_id   = w.member_id
    JOIN workout_types t ON t.type_id     = w.type_id
    JOIN locations l     ON l.location_id = w.location_id
"""
WORKOUT_ORDER = " ORDER BY w.workout_date DESC, w.workout_id DESC"

STATS_SELECT = """
    SELECT COUNT(*)                      AS workout_count,
           ROUND(AVG(w.duration_min), 1) AS avg_duration,
           ROUND(AVG(w.calories), 1)     AS avg_calories,
           SUM(w.duration_min)           AS total_minutes,
           SUM(w.calories)               AS total_calories,
           ROUND(1.0 * SUM(w.calories) / SUM(w.duration_min), 2) AS calories_per_min,
           ROUND(AVG((SELECT COUNT(*) FROM workout_exercises we
                      WHERE we.workout_id = w.workout_id)), 1) AS avg_exercises
    FROM workouts w
"""

# The report's filters. Each one maps to a fixed condition with a placeholder.
REPORT_CONDITIONS = {
    "date_from": "w.workout_date >= %s",
    "date_to": "w.workout_date <= %s",
    "member_id": "w.member_id = %s",
    "type_id": "w.type_id = %s",
    "location_id": "w.location_id = %s",
    "min_duration": "w.duration_min >= %s",
    "max_duration": "w.duration_min <= %s",
}


# ---------- helpers ----------

def to_int(value):
    """Return an int, or None if the text is missing or not a sensible number."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if abs(number) <= 1_000_000 else None


def to_date(value):
    """Return a date, or None if the text is not a real YYYY-MM-DD date."""
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def load_lookups():
    """Rows that build the drop-downs and check-box list. Nothing is hard-coded."""
    conn = db.get_db()
    return {
        "members": conn.execute(
            "SELECT member_id, name FROM members ORDER BY name").fetchall(),
        "types": conn.execute(
            "SELECT type_id, name FROM workout_types ORDER BY name").fetchall(),
        "locations": conn.execute(
            "SELECT location_id, name FROM locations ORDER BY name").fetchall(),
        "exercises": conn.execute(
            "SELECT exercise_id, name, muscle_group FROM exercises "
            "ORDER BY muscle_group, name").fetchall(),
    }


def read_workout_form(lookups):
    """Validate the posted form. Returns (workout, selected exercises, errors).

    Every value is converted to an int or a date, range-checked, and the ids
    are checked against the rows that exist in the database.
    """
    form = request.form
    workout = {
        "member_id": to_int(form.get("member_id")),
        "type_id": to_int(form.get("type_id")),
        "location_id": to_int(form.get("location_id")),
        "workout_date": to_date(form.get("workout_date")),
        "duration_min": to_int(form.get("duration_min")),
        "calories": to_int(form.get("calories")),
        "notes": form.get("notes", "").strip()[:500] or None,
    }

    errors = []
    if workout["member_id"] not in {m["member_id"] for m in lookups["members"]}:
        errors.append("Choose a member.")
    if workout["type_id"] not in {t["type_id"] for t in lookups["types"]}:
        errors.append("Choose a workout type.")
    if workout["location_id"] not in {l["location_id"] for l in lookups["locations"]}:
        errors.append("Choose a location.")
    if workout["workout_date"] is None:
        errors.append("Enter a valid date.")
    if workout["duration_min"] is None or not 1 <= workout["duration_min"] <= 1440:
        errors.append("Duration must be between 1 and 1440 minutes.")
    if workout["calories"] is None or not 0 <= workout["calories"] <= 20000:
        errors.append("Calories must be between 0 and 20000.")

    # Each ticked exercise becomes one row in workout_exercises.
    ticked = set(form.getlist("exercise_ids"))
    selected = {}
    for exercise in lookups["exercises"]:
        exercise_id = exercise["exercise_id"]
        if str(exercise_id) not in ticked:
            continue
        sets = to_int(form.get(f"sets_{exercise_id}"))
        reps = to_int(form.get(f"reps_{exercise_id}"))
        selected[exercise_id] = {"sets": sets, "reps": reps}
        if sets is None or reps is None or not 1 <= sets <= 100 or not 1 <= reps <= 1000:
            errors.append(f"Enter sets (1-100) and reps (1-1000) for {exercise['name']}.")

    return workout, selected, errors


def replace_exercises(conn, workout_id, selected):
    """Make the workout's rows in workout_exercises match the ticked boxes."""
    conn.execute("DELETE FROM workout_exercises WHERE workout_id = %s", (workout_id,))
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO workout_exercises (workout_id, exercise_id, sets, reps) "
            "VALUES (%s, %s, %s, %s)",
            [(workout_id, exercise_id, row["sets"], row["reps"])
             for exercise_id, row in selected.items()],
        )


def show_form(lookups, workout, selected, workout_id=None, status=200):
    return render_template("workout_form.html", workout=workout, selected=selected,
                           workout_id=workout_id, **lookups), status


# ---------- Requirement 1: add, edit and delete workouts ----------

@app.route("/")
def index():
    return redirect(url_for("list_workouts"))


@app.route("/workouts")
def list_workouts():
    rows = db.get_db().execute(
        WORKOUT_SELECT + WORKOUT_ORDER + " LIMIT %s", (RECENT_LIMIT,)).fetchall()
    return render_template("workouts.html", workouts=rows, limit=RECENT_LIMIT)


@app.route("/workouts/new", methods=["GET", "POST"])
def create_workout():
    lookups = load_lookups()
    if request.method == "GET":
        return show_form(lookups, {}, {})

    workout, selected, errors = read_workout_form(lookups)
    if errors:
        for message in errors:
            flash(message, "error")
        return show_form(lookups, workout, selected, status=400)

    # One transaction: the workout row and its exercise rows are saved together,
    # or not at all. READ COMMITTED is enough because the transaction only
    # inserts new rows and never decides anything from data it read earlier.
    with db.transaction(IsolationLevel.READ_COMMITTED) as conn:
        workout_id = conn.execute(
            "INSERT INTO workouts (member_id, type_id, location_id, workout_date, "
            "duration_min, calories, notes) VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "RETURNING workout_id",
            (workout["member_id"], workout["type_id"], workout["location_id"],
             workout["workout_date"], workout["duration_min"], workout["calories"],
             workout["notes"]),
        ).fetchone()["workout_id"]
        replace_exercises(conn, workout_id, selected)
    flash("Workout added.", "success")
    return redirect(url_for("list_workouts"))


@app.route("/workouts/<int:workout_id>/edit", methods=["GET", "POST"])
def edit_workout(workout_id):
    conn = db.get_db()
    existing = conn.execute(
        "SELECT * FROM workouts WHERE workout_id = %s", (workout_id,)).fetchone()
    if existing is None:
        abort(404)

    lookups = load_lookups()
    if request.method == "GET":
        rows = conn.execute(
            "SELECT exercise_id, sets, reps FROM workout_exercises WHERE workout_id = %s",
            (workout_id,)).fetchall()
        selected = {r["exercise_id"]: {"sets": r["sets"], "reps": r["reps"]} for r in rows}
        return show_form(lookups, existing, selected, workout_id)

    workout, selected, errors = read_workout_form(lookups)
    if errors:
        for message in errors:
            flash(message, "error")
        return show_form(lookups, workout, selected, workout_id, status=400)

    # One transaction for the workout row and its exercise rows. The UPDATE locks
    # the workout row until COMMIT, so if two people save the same workout at the
    # same moment, the second waits for the first and the exercise rows of the
    # two saves can never be mixed together. READ COMMITTED is enough for that.
    with db.transaction(IsolationLevel.READ_COMMITTED) as conn:
        updated = conn.execute(
            "UPDATE workouts SET member_id = %s, type_id = %s, location_id = %s, "
            "workout_date = %s, duration_min = %s, calories = %s, notes = %s "
            "WHERE workout_id = %s",
            (workout["member_id"], workout["type_id"], workout["location_id"],
             workout["workout_date"], workout["duration_min"], workout["calories"],
             workout["notes"], workout_id),
        ).rowcount
        if updated:
            replace_exercises(conn, workout_id, selected)

    if updated:
        flash("Workout updated.", "success")
    else:  # someone else deleted it while this form was open
        flash("That workout no longer exists.", "error")
    return redirect(url_for("list_workouts"))


@app.route("/workouts/<int:workout_id>/delete", methods=["POST"])
def delete_workout(workout_id):
    # A single statement is atomic on its own: ON DELETE CASCADE removes the
    # workout's workout_exercises rows as part of the same DELETE.
    deleted = db.get_db().execute(
        "DELETE FROM workouts WHERE workout_id = %s", (workout_id,)).rowcount
    if deleted:
        flash("Workout deleted.", "success")
    else:
        flash("That workout no longer exists.", "error")
    return redirect(url_for("list_workouts"))


# ---------- Requirement 2: filtered report with statistics ----------

@app.route("/report")
def report():
    args = request.args
    filters = {
        "date_from": to_date(args.get("date_from")),
        "date_to": to_date(args.get("date_to")),
        "member_id": to_int(args.get("member_id")),
        "type_id": to_int(args.get("type_id")),
        "location_id": to_int(args.get("location_id")),
        "min_duration": to_int(args.get("min_duration")),
        "max_duration": to_int(args.get("max_duration")),
    }
    # Only the filters the user filled in become part of the WHERE clause, and
    # the text comes from REPORT_CONDITIONS. The values travel separately as
    # parameters, so they are never run as SQL.
    used = [name for name, value in filters.items() if value is not None]
    where = " WHERE " + " AND ".join(REPORT_CONDITIONS[name] for name in used) if used else ""
    params = [filters[name] for name in used]

    # The report runs two queries: the matching rows and the statistics.
    # REPEATABLE READ makes both read the same snapshot of the database, so the
    # statistics always describe exactly the rows in the table, even if someone
    # adds or edits a workout between the two queries.
    with db.transaction(IsolationLevel.REPEATABLE_READ, read_only=True) as conn:
        rows = conn.execute(WORKOUT_SELECT + where + WORKOUT_ORDER, params).fetchall()
        stats = conn.execute(STATS_SELECT + where, params).fetchone()

    return render_template("report.html", filters=filters, workouts=rows, stats=stats,
                           **load_lookups())


if __name__ == "__main__":
    app.run(debug=True, port=5001)
