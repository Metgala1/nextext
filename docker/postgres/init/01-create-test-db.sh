#!/bin/bash
set -e

echo "Creating NexText test database..."

psql \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 \
  --command="CREATE DATABASE nextext_test OWNER \"$POSTGRES_USER\";"

echo "NexText test database created."

chmod +x docker/postgres/init/01-create-test-db.sh