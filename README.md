# CS348 Project: Trainly

A gym workout log built with Python, Flask and PostgreSQL (raw SQL through `psycopg`).

- **Workouts** page: add, edit and delete workouts and their exercises.
- **Report** page: filter workouts and see matching rows with statistics.
- Database design and indexes: [DATABASE_DESIGN.md](DATABASE_DESIGN.md) and [schema.sql](schema.sql).

## Run locally

Needs Python 3.11 or newer and [Postgres.app](https://postgresapp.com), which supplies the PostgreSQL programs.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_local.sh
```

`run_local.sh` starts a PostgreSQL server for this project on port 5433 if one is not already running, then starts the app at http://127.0.0.1:5001. The tables and sample data are created the first time the app starts.

Reset the sample data:

```bash
.venv/bin/python db.py
```

Stop the local PostgreSQL server:

```bash
/Applications/Postgres.app/Contents/Versions/latest/bin/pg_ctl -D instance/pgdata stop
```

The app uses `DATABASE_URL` when it is set, and the local server otherwise.

## Tests

The tests run against a separate database (`trainly_test`), so the real data is never touched. The local PostgreSQL server must be running.

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
```

| File | What it checks |
| --- | --- |
| `tests/test_app.py` | Adding, editing and deleting workouts, the report's filters and statistics, and SQL injection attempts. |
| `tests/test_transactions.py` | Isolation levels, rollback when a save fails halfway, a consistent report under REPEATABLE READ, and two users saving the same workout. |

## Where the main concepts are

| Concept | Where to look |
| --- | --- |
| SQL injection protection | Every query in `app.py` uses `%s` placeholders, the report's `WHERE` clause is built only from the fixed text in `REPORT_CONDITIONS`, and all input is validated in `read_workout_form`. |
| Indexes | Defined at the end of `schema.sql` and explained in `DATABASE_DESIGN.md`, with timings from `index_benchmark.py`. |
| Transactions and isolation levels | `transaction()` in `db.py`, used by `create_workout`, `edit_workout` and `report` in `app.py` with a comment on each isolation level. |

## AI Usage
I used Claude Opus/Fable for formatting/styling the README and writing boilerplate code for the SQL queries. I also used Claude for the Flask routes, HTML templates, and the styling. I verified the AI's output by adding test cases that cover add, edit, delete, injection attempts, and transactions. I also looked over the code myself.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Routes and SQL for the workouts pages and the report |
| `db.py` | Database connection, transactions, and reset |
| `schema.sql` | Tables, primary keys, foreign keys, indexes |
| `seed.sql` | Sample data |
| `index_benchmark.py` | Times the main queries with and without the indexes |
| `tests/` | Tests for the app and the transactions |
| `run_local.sh` | Starts the local database and the app |
| `templates/` | HTML pages |
| `public/static/style.css` | Styling |
