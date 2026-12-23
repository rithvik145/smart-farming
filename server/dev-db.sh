#!/usr/bin/env bash
# Private PostgreSQL for development, on localhost:54329. No sudo needed. Usage: ./dev-db.sh start|stop
set -euo pipefail
cd "$(dirname "$0")"; D="$PWD/.pgdata"
case "${1:-start}" in
  start)
    [ -d "$D" ] || initdb -D "$D" -U farm --auth=trust -E UTF8 --locale=C.UTF-8 >/dev/null
    pg_ctl -D "$D" status >/dev/null || pg_ctl -D "$D" -l "$D/log" -w -o "-p 54329 -h 127.0.0.1 -c unix_socket_directories=''" start >/dev/null
    for db in farm farm_test; do
      psql -h 127.0.0.1 -p 54329 -U farm -d postgres -tAc "select 1 from pg_database where datname='$db'" | grep -q 1 || createdb -h 127.0.0.1 -p 54329 -U farm "$db"
    done; echo "database ready";;
  stop) pg_ctl -D "$D" stop;;
esac
