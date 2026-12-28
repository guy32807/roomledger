#!/bin/bash
# A PostgreSQL server for this project only. Its data is in .postgres/, and it uses port 5544, so it never touches
# another PostgreSQL on this computer.   ./db.sh start | stop | psql
set -e
cd "$(dirname "$0")"
export LC_ALL=C PGHOST=127.0.0.1 PGPORT=5544 PGUSER=roomledger
DATA="$PWD/.postgres"

command -v initdb >/dev/null || { echo "PostgreSQL isn't installed. On a Mac: brew install postgresql@17"; exit 1; }

case "$1" in
  start)
    if [ ! -d "$DATA" ]; then
      # "trust" means no password. That is acceptable only because the server listens to this computer alone.
      initdb -D "$DATA" -U roomledger -A trust -E UTF8 >/dev/null
      echo "Created a new database server in .postgres/"
    fi
    if ! pg_ctl -D "$DATA" status >/dev/null; then
      pg_ctl -D "$DATA" -l "$DATA/server.log" -w \
        -o "-p $PGPORT -c listen_addresses=127.0.0.1 -c unix_socket_directories=''" start >/dev/null
    fi
    psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'roomledger'" | grep -q 1 || createdb roomledger
    echo "PostgreSQL is running on port $PGPORT."
    ;;
  stop) pg_ctl -D "$DATA" -m fast stop ;;
  psql) shift; exec psql -d roomledger "$@" ;;
  *) echo "Usage: ./db.sh start | stop | psql"; exit 1 ;;
esac
