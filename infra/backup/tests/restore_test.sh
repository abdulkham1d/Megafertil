#!/usr/bin/env bash
# Restore test for restore.sh and restore_check.sh (B3-2). It starts a private
# PostgreSQL 16 cluster in a temp directory of the backup container (a unix socket, no
# network) and never connects to the stack's db or MinIO. A database named megafertil
# plays the live one.
#
#   docker compose -f infra/docker-compose.yml run --rm --no-deps --entrypoint bash backup /opt/backup/tests/restore_test.sh
#
# Prints RESTORE TEST OK and exits 0 when every case passes.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
restore="$here/../restore.sh"
check="$here/../restore_check.sh"

if [[ "$(id -u)" != 0 ]] || ! command -v gosu >/dev/null; then
  echo "run this as root in the backup image (it needs gosu and initdb)" >&2
  exit 2
fi

work="$(mktemp -d)"
chmod 755 "$work"
pgdata="$work/data"
sock="$work/sock"
mkdir -p "$pgdata" "$sock"
chown postgres:postgres "$pgdata" "$sock"
stop_cluster() {
  gosu postgres pg_ctl -D "$pgdata" -m immediate stop >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap stop_cluster EXIT
gosu postgres initdb -D "$pgdata" -U postgres --auth=trust -E UTF8 >/dev/null
# the log goes next to the socket: $work belongs to root and postgres cannot write there
gosu postgres pg_ctl -D "$pgdata" -w -l "$sock/pg.log" \
  -o "-k $sock -c listen_addresses='' -p 55432" start >/dev/null

# Only the private cluster; no MinIO at all.
unset MINIO_ENDPOINT MINIO_ROOT_USER MINIO_ROOT_PASSWORD PGSERVICE
export PGHOST="$sock" PGPORT=55432 PGUSER=postgres PGPASSWORD=unused
export PGDATABASE=megafertil POSTGRES_DB=megafertil
export BACKUP_ROOT="$work/backups"
mkdir -p "$BACKUP_ROOT/pg" "$BACKUP_ROOT/minio/recordings"
failures=0

q() {
  psql -X -q -A -t -v ON_ERROR_STOP=1 -d "$1" -c "$2"
}

databases() {
  q postgres "SELECT string_agg(datname, ' ' ORDER BY datname) FROM pg_database WHERE NOT datistemplate"
}

leads() {
  q "$1" "SELECT count(*) FROM leads_lead"
}

expect_eq() {
  local name="$1" expected="$2" actual="$3"
  if [[ "$expected" == "$actual" ]]; then
    echo "ok   $name"
  else
    echo "FAIL $name: expected '$expected', got '$actual'"
    failures=$((failures + 1))
  fi
}

# expect_rc <name> <exit code> <command...>: output goes to $work/out
expect_rc() {
  local name="$1" want="$2" rc=0
  shift 2
  "$@" >"$work/out" 2>&1 || rc=$?
  if [[ "$rc" == "$want" ]]; then
    echo "ok   $name (exit $rc)"
  else
    echo "FAIL $name: exit $rc, expected $want"
    sed 's/^/     | /' "$work/out"
    failures=$((failures + 1))
  fi
}

# ---- fixture: the "live" database, a dump and its manifest ----------------------------
q postgres "CREATE DATABASE megafertil" >/dev/null
psql -X -q -v ON_ERROR_STOP=1 -d megafertil >/dev/null <<'SQL'
CREATE EXTENSION vector;
CREATE TABLE leads_lead (id serial PRIMARY KEY, name text NOT NULL);
CREATE TABLE kb_kbentry (id serial PRIMARY KEY, embedding vector(3));
INSERT INTO leads_lead (name) VALUES ('a'), ('b'), ('c');
INSERT INTO kb_kbentry (embedding) VALUES ('[1,0,0]'), ('[0,1,0]');
SQL
stamp=20260926T000000Z
dump="$BACKUP_ROOT/pg/$stamp.dump"
pg_dump -Fc -d megafertil -f "$dump"
cat >"$BACKUP_ROOT/pg/$stamp.json" <<JSON
{
  "format": 1,
  "stamp": "$stamp",
  "dump": "$stamp.dump",
  "dump_sha256": "$(sha256sum "$dump" | cut -d' ' -f1)",
  "row_counts": {
    "leads_lead": 3,
    "kb_kbentry": 2,
    "calls_call": null
  }
}
JSON
# after the dump: the live database now differs from it
q megafertil "INSERT INTO leads_lead (name) VALUES ('after the dump')" >/dev/null

# ---- 1. the live database is refused without --yes-i-know ------------------------------
expect_rc "live target without --yes-i-know is refused" 2 bash "$restore" latest --target megafertil
grep -q -- "--yes-i-know" "$work/out" || { echo "FAIL the refusal names --yes-i-know"; failures=$((failures + 1)); }
grep -q "stop crm worker" "$work/out" || { echo "FAIL the refusal prints the stop instruction"; failures=$((failures + 1)); }
expect_eq "the live database is untouched" 4 "$(leads megafertil)"
expect_eq "no database was created" "megafertil postgres" "$(databases)"
POSTGRES_DB=other PGDATABASE=other expect_rc "the name megafertil is always live" 2 \
  bash "$restore" latest --target megafertil

# ---- 2. system databases and bad names are refused, even with --yes-i-know -------------
for target in postgres template0 template1 "Bad-Name" "x;drop" "$(printf 'a%.0s' {1..41})"; do
  expect_rc "target '${target:0:12}' refused" 2 bash "$restore" latest --target "$target" --yes-i-know
done
expect_rc "unknown option refused" 2 bash "$restore" latest --force
expect_rc "restore-check takes no target" 2 bash "$check" --target megafertil
expect_rc "restore-check takes no database" 2 bash "$check" megafertil
expect_eq "still no database created" "megafertil postgres" "$(databases)"

# ---- 3. the default target is the scratch database, dropped and recreated -------------
expect_rc "restore into the scratch database" 0 bash "$restore" latest
expect_eq "scratch has the dump's leads" 3 "$(leads megafertil_restore_check)"
expect_eq "scratch has the vector rows" "[0,1,0]" \
  "$(q megafertil_restore_check "SELECT embedding::text FROM kb_kbentry ORDER BY id DESC LIMIT 1")"
q megafertil_restore_check "INSERT INTO leads_lead (name) VALUES ('stale')" >/dev/null
expect_rc "a second restore by stamp" 0 bash "$restore" "$stamp"
expect_eq "the scratch database was recreated" 3 "$(leads megafertil_restore_check)"
expect_eq "the live database is still untouched" 4 "$(leads megafertil)"

# ---- 4. a damaged dump is refused before anything is dropped ---------------------------
cp "$dump" "$BACKUP_ROOT/pg/20260925T000000Z.dump"
printf 'x' >>"$BACKUP_ROOT/pg/20260925T000000Z.dump"
sed "s/$stamp/20260925T000000Z/g" "$BACKUP_ROOT/pg/$stamp.json" >"$BACKUP_ROOT/pg/20260925T000000Z.json"
expect_rc "sha256 mismatch with the manifest" 1 bash "$restore" 20260925T000000Z.dump
head -c 200 "$dump" >"$work/truncated.dump"
expect_rc "unreadable dump" 1 bash "$restore" "$work/truncated.dump"
expect_rc "missing dump" 1 bash "$restore" "$work/nope.dump"
expect_eq "the scratch database survived the refusals" 3 "$(leads megafertil_restore_check)"
rm -f "$BACKUP_ROOT/pg/20260925T000000Z."*

# ---- 5. the manifest comparison of restore_check.sh ------------------------------------
(
  # shellcheck source=../restore_check.sh
  source "$check"
  manifest_copy "$BACKUP_ROOT/pg/$stamp.json" "$work/same.json" 0 >/dev/null
  cmp -s "$BACKUP_ROOT/pg/$stamp.json" "$work/same.json" || { echo "FAIL the plain copy differs"; exit 1; }
  changed="$(manifest_copy "$BACKUP_ROOT/pg/$stamp.json" "$work/bad.json" 1)"
  [[ "$changed" == leads_lead ]] || { echo "FAIL the self-test changed '$changed'"; exit 1; }
  grep -q '"leads_lead": 4,' "$work/bad.json" || { echo "FAIL the self-test count"; exit 1; }
  grep -q '"dump_sha256"' "$work/bad.json" || { echo "FAIL the self-test copy lost fields"; exit 1; }
  compare_counts "$work/same.json" megafertil_restore_check >/dev/null
  ((mismatches == 0)) || { echo "FAIL the matching manifest gave $mismatches mismatches"; exit 1; }
  compare_counts "$work/bad.json" megafertil_restore_check >/dev/null 2>&1
  ((mismatches == 1)) || { echo "FAIL the corrupted manifest gave $mismatches mismatches"; exit 1; }
  q megafertil_restore_check "CREATE TABLE calls_call (id int)" >/dev/null
  mismatches=0
  compare_counts "$work/same.json" megafertil_restore_check >/dev/null 2>&1
  ((mismatches == 1)) || { echo "FAIL a table the manifest calls null was not caught"; exit 1; }
  echo "ok   manifest comparison: match, corrupted count, unexpected table"
) || failures=$((failures + 1))

# ---- 6. the live database with --yes-i-know: refused while a session is open ----------
psql -X -q -d megafertil -c "SELECT pg_sleep(60)" >/dev/null 2>&1 &
sleeper=$!
for _ in $(seq 50); do
  [[ "$(q postgres "SELECT count(*) FROM pg_stat_activity WHERE datname = 'megafertil'")" -ge 1 ]] && break
  sleep 0.1
done
expect_rc "live target with an open session is refused" 2 bash "$restore" latest --target megafertil --yes-i-know
grep -q "open sessions" "$work/out" || { echo "FAIL the refusal names the open sessions"; failures=$((failures + 1)); }
kill "$sleeper" 2>/dev/null || true
wait "$sleeper" 2>/dev/null || true
q postgres "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'megafertil'" >/dev/null
expect_eq "the live database is untouched" 4 "$(leads megafertil)"

# ---- 7. the live database with --yes-i-know and no sessions: swapped, old one kept ----
expect_rc "live restore with --yes-i-know" 0 bash "$restore" latest --target megafertil --yes-i-know
expect_eq "the live database now holds the dump" 3 "$(leads megafertil)"
kept="$(q postgres "SELECT datname FROM pg_database WHERE datname LIKE 'megafertil_pre_%'")"
if [[ -n "$kept" ]]; then
  expect_eq "the previous database is kept" 4 "$(leads "$kept")"
else
  echo "FAIL no megafertil_pre_* database was kept"
  failures=$((failures + 1))
fi
expect_eq "no staging database left" "" \
  "$(q postgres "SELECT datname FROM pg_database WHERE datname LIKE '%\_restoring'")"

# ---- 8. another name: created when new, replaced only with --yes-i-know ---------------
expect_rc "a new database name" 0 bash "$restore" latest --target megafertil_copy
expect_eq "the new database holds the dump" 3 "$(leads megafertil_copy)"
expect_rc "an existing database needs --yes-i-know" 2 bash "$restore" latest --target megafertil_copy

# ---- 9. media arguments are checked before MinIO is contacted --------------------------
printf 'audio' >"$BACKUP_ROOT/minio/recordings/one.wav"
expect_rc "a live bucket without --yes-i-know" 2 bash "$restore" --media recordings --target-bucket recordings
expect_rc "a live media bucket without --yes-i-know" 2 bash "$restore" --media recordings --target-bucket site-media
expect_rc "a bad bucket name" 2 bash "$restore" --media recordings --target-bucket Bad_Bucket
expect_rc "an object key with .." 2 bash "$restore" --media recordings --object ../pg/$stamp.dump
expect_rc "an absolute object key" 2 bash "$restore" --media recordings --object /etc/passwd
expect_rc "media options with a dump" 2 bash "$restore" latest --object one.wav
expect_rc "no MinIO credentials" 1 bash "$restore" --media recordings --object one.wav

# ---- 10. dropping the scratch database -------------------------------------------------
(
  # shellcheck source=../restore.sh
  source "$restore"
  drop_scratch_db >/dev/null
  # fail() exits, so the refusal is tested in a subshell of its own
  if (drop_database megafertil) 2>/dev/null; then echo "FAIL drop_database accepted the live name"; exit 1; fi
  echo "ok   drop_scratch_db; drop_database refuses the live name"
) || { echo "FAIL dropping the scratch database"; failures=$((failures + 1)); }
( source "$restore"; drop_database megafertil_copy ) >/dev/null 2>&1 \
  && { echo "FAIL drop_database accepted an ordinary database"; failures=$((failures + 1)); }
expect_eq "only scratch was dropped" "megafertil megafertil_copy $kept postgres" "$(databases)"

# ---- 11. restore_check.sh drops the scratch database when it fails --------------------
# No MinIO here, so the check restores and compares, then fails at the media step.
expect_rc "the check without MinIO fails" 1 bash "$check" --skip-backup
grep -q "row counts: 3 tables compared" "$work/out" || { echo "FAIL the counts were not compared"; failures=$((failures + 1)); }
if grep -q "MISMATCH" "$work/out"; then echo "FAIL a matching manifest reported a mismatch"; failures=$((failures + 1)); fi
expect_eq "the failed check dropped the scratch database" "megafertil megafertil_copy $kept postgres" "$(databases)"
expect_rc "the self-test fails" 1 bash "$check" --skip-backup --self-test
grep -q "MISMATCH: leads_lead: manifest 4, restored 3" "$work/out" \
  || { echo "FAIL the self-test did not report the corrupted count"; failures=$((failures + 1)); }
expect_eq "the manifest on disk is not corrupted" 1 "$(grep -c '"leads_lead": 3,' "$BACKUP_ROOT/pg/$stamp.json")"
expect_eq "the self-test dropped the scratch database" "megafertil megafertil_copy $kept postgres" "$(databases)"

if ((failures > 0)); then
  echo "RESTORE TEST FAILED ($failures)"
  exit 1
fi
echo "RESTORE TEST OK"
