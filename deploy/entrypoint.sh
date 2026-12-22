#!/bin/sh
# Brings the database up to date before every start; both steps do nothing when there is nothing to do.
set -e
alembic upgrade head
python -m app.cli seed
exec "$@"
