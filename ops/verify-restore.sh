#!/bin/sh
set -eu
# Never accept an existing/main database name or an arbitrary filesystem target.
printf '%s\n' "${VERIFY_DATABASE:-}" | grep -Eq '^kairos_restorecheck_[0-9a-f]{32}$' || exit 2
dump="/tmp/${VERIFY_DATABASE}.dump"
[ "${1:-}" = "$dump" ] || exit 2
[ -f "$dump" ] || exit 2
export PGUSER="$POSTGRES_USER" PGDATABASE="$POSTGRES_DB" PGPASSWORD="$POSTGRES_PASSWORD" PGHOST=127.0.0.1
createdb "$VERIFY_DATABASE"
cleanup() { dropdb --if-exists "$VERIFY_DATABASE"; rm -f -- "$dump"; }
trap cleanup EXIT
pg_restore --exit-on-error --no-owner --dbname="$VERIFY_DATABASE" "$dump"
psql --dbname="$VERIFY_DATABASE" --tuples-only --no-align --command='SELECT count(*) AS facturas_restauradas FROM billing_invoice;'
psql --dbname="$VERIFY_DATABASE" --tuples-only --no-align --command='SELECT count(*) AS migraciones_restauradas FROM django_migrations;'
printf 'Restauración verificada en base temporal aislada. La base principal no fue modificada.\n'
