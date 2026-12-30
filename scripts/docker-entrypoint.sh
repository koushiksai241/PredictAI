#!/bin/sh
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "Running Alembic database migrations..."
    alembic upgrade head
else
    echo "Skipping Alembic migrations (RUN_MIGRATIONS=${RUN_MIGRATIONS})."
fi

exec "$@"
