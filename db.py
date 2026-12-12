"""Database helpers: one PostgreSQL connection per request, transactions, reset."""

import os
from contextlib import contextmanager

import psycopg
from flask import g
from psycopg.rows import dict_row

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Local development uses the server started by run_local.sh. In the cloud, the
# host sets DATABASE_URL (or POSTGRES_URL) to the hosted PostgreSQL database.
DATABASE_URL = (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
                or "postgresql://localhost:5433/trainly")


def connect():
    # autocommit: a single statement is its own transaction. Work that needs
    # several statements to succeed or fail together goes through transaction().
    # prepare_threshold=None keeps the connection compatible with the hosted
    # database's connection pooler; values are still sent separately from the SQL.
    return psycopg.connect(DATABASE_URL, autocommit=True, row_factory=dict_row,
                           prepare_threshold=None)


def get_db():
    """Return this request's connection, opening it on first use."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction(isolation_level, read_only=False):
    """Run the block as one transaction at the given isolation level.

    Sends BEGIN ISOLATION LEVEL ..., then COMMIT when the block finishes,
    or ROLLBACK if anything inside it raises.
    """
    conn = get_db()
    conn.isolation_level = isolation_level
    conn.read_only = read_only
    try:
        with conn.transaction():
            yield conn
    finally:
        conn.isolation_level = None
        conn.read_only = None


def tables_exist():
    with connect() as conn:
        row = conn.execute("SELECT to_regclass('workouts') AS found").fetchone()
        return row["found"] is not None


def init_db():
    """Create the tables and indexes from schema.sql, then load seed.sql."""
    with connect() as conn:
        for filename in ("schema.sql", "seed.sql"):
            with open(os.path.join(BASE_DIR, filename)) as f:
                conn.execute(f.read())


if __name__ == "__main__":
    init_db()
    print("Database reset with the sample data.")
