"""Tests for Trainly.

They run against their own database (trainly_test) on the local PostgreSQL
server, so the real data is never touched.

Run from the project folder, with the local server running (./run_local.sh):

    .venv/bin/python -m unittest discover -s tests -t . -v
"""

import os

import psycopg

SERVER = "postgresql://localhost:5433/"

# Must be set before db.py is imported, because it reads DATABASE_URL on import.
os.environ["DATABASE_URL"] = SERVER + "trainly_test"

with psycopg.connect(SERVER + "postgres", autocommit=True) as admin:
    found = admin.execute(
        "SELECT 1 FROM pg_database WHERE datname = 'trainly_test'").fetchone()
    if not found:
        admin.execute("CREATE DATABASE trainly_test")
