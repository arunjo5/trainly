#!/bin/bash
# Local development: start the project's PostgreSQL server if it is not already
# running, then start the Flask app. Uses the binaries that ship with Postgres.app.
set -e
cd "$(dirname "$0")"

PG_BIN=/Applications/Postgres.app/Contents/Versions/latest/bin
PG_DATA=instance/pgdata
PG_PORT=5433

if [ ! -d "$PG_DATA" ]; then
    mkdir -p instance
    "$PG_BIN/initdb" -D "$PG_DATA" --auth=trust --encoding=UTF8 > /dev/null
fi

if ! "$PG_BIN/pg_isready" -q -h localhost -p "$PG_PORT"; then
    "$PG_BIN/pg_ctl" -D "$PG_DATA" -l "$PG_DATA/server.log" -w \
        -o "-p $PG_PORT -c listen_addresses=localhost" start > /dev/null
fi

# Create the database on first run (ignored if it already exists).
"$PG_BIN/createdb" -h localhost -p "$PG_PORT" trainly 2> /dev/null || true

if [ "$1" = "--db-only" ]; then
    echo "PostgreSQL is running on localhost:$PG_PORT (database: trainly)"
    exit 0
fi

exec .venv/bin/python app.py
