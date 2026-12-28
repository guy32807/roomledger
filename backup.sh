#!/bin/bash
# Saves the database to backups/, then restores that file into a temporary database and compares it with the original.
# A backup that nobody has restored is only a hope.
set -e
cd "$(dirname "$0")"
export LC_ALL=C PGHOST=127.0.0.1 PGPORT=5544 PGUSER=roomledger
file="backups/$(date +%Y-%m-%d-%H%M%S).dump"
check="roomledger_check_$$"
mkdir -p backups

pg_dump -Fc -f "$file" roomledger
createdb "$check"
trap 'dropdb "$check"' EXIT
pg_restore --exit-on-error -d "$check" "$file"

count="SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM bookings), (SELECT count(*) FROM history)"
before=$(psql -d roomledger -tAc "$count")
after=$(psql -d "$check" -tAc "$count")
if [ "$before" != "$after" ]; then
  echo "The copy differs: $before in the original, $after in the backup. Did someone book in the meantime?"
  exit 1
fi
echo "Saved $file and restored it safely (users|bookings|history: $after)"
