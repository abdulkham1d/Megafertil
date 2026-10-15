#!/usr/bin/env bash
# Mega Fertil backups (B3): a PostgreSQL dump with a row-count manifest, a mirror of the
# MinIO buckets, and retention. Everything is written to /backups, a directory on the
# host (BACKUP_DIR in infra/.env); nothing leaves the machine (CLAUDE.md rule 12).
#
#   backup.sh loop    (default) sleep until BACKUP_AT (HH:MM in BACKUP_TZ), back up, repeat
#   backup.sh once    one backup now; exit 0, or non-zero with a "FAILED" log line
#   backup.sh <cmd>   anything else is executed (e.g. bash for the tests)
#
# Layout under /backups:
#   pg/<UTC stamp>.dump    pg_dump -Fc, checked with pg_restore --list
#   pg/<UTC stamp>.json    manifest: dump size + sha256, row counts of the key tables
#                          taken in the same snapshot as the dump
#   minio/<bucket>/        mc mirror --overwrite, never --remove (objects deleted in
#                          MinIO stay in the mirror)
#
# Credentials come from the environment (compose passes them from infra/.env) and are
# never printed. Sourcing this file defines the functions without running anything
# (tests/rotation_test.sh does that).
set -euo pipefail

BACKUP_ROOT="${BACKUP_ROOT:-/backups}"
# The tables whose row counts go into the manifest (restore-check compares them).
MANIFEST_TABLES=(
  leads_lead calls_call calls_turn escalations_escalation kb_kbentry
  website_order website_testsubmission website_visit auth_user django_admin_log
)
STAMP_RE='^[0-9]{8}T[0-9]{6}Z$'

log() {
  printf '%s backup: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"
}

fail() {
  log "FAILED: $*" >&2
  exit 1
}

# 20260926T213000Z -> "2026-09-26 21:30:00 UTC" (a string GNU date understands)
ts_to_date() {
  local ts="$1"
  printf '%s-%s-%s %s:%s:%s UTC' "${ts:0:4}" "${ts:4:2}" "${ts:6:2}" \
    "${ts:9:2}" "${ts:11:2}" "${ts:13:2}"
}

# A whole number >= $3 without a leading zero (bash would read "08" as octal), or fail.
require_count() {
  local name="$1" value="$2" min="$3"
  if [[ ! "$value" =~ ^(0|[1-9][0-9]{0,5})$ ]] || ((value < min)); then
    fail "$name must be a whole number >= $min"
  fi
}

# ---- retention -----------------------------------------------------------------------
# Keep the newest dump of each of the newest BACKUP_KEEP_DAILY days, plus the newest dump
# of each of the newest BACKUP_KEEP_WEEKLY ISO weeks (Monday to Sunday, so the Sunday
# night dump when it exists). Days and weeks are taken in BACKUP_TZ, not from the UTC
# names: the Sunday 02:30 Tashkent dump is named after Saturday 21:30 UTC. Every other
# dump is deleted together with its manifest; files that are not dumps are left alone.
rotate_dumps() {
  local dir="$1"
  local keep_daily="${BACKUP_KEEP_DAILY:-14}" keep_weekly="${BACKUP_KEEP_WEEKLY:-8}"
  local tz="${BACKUP_TZ:-Asia/Tashkent}"
  require_count BACKUP_KEEP_DAILY "$keep_daily" 1
  require_count BACKUP_KEEP_WEEKLY "$keep_weekly" 0

  local -a stamps=()
  local name
  while IFS= read -r name; do
    if [[ "${name%.dump}" =~ $STAMP_RE ]]; then stamps+=("${name%.dump}"); fi
  done < <(find "$dir" -maxdepth 1 -type f -name '*.dump' -printf '%f\n' | sort -r)

  # Every dump of the current local day stays until the next day's rotation: a manual run
  # before a risky change must never delete the nightly (or an earlier manual) dump.
  local today="${BACKUP_TODAY:-$(TZ="$tz" date +%F)}"
  local -A days=() weeks=() keep=()
  local n_daily=0 n_weekly=0 ts local_day_week day week
  for ts in "${stamps[@]}"; do # newest first: the UTC stamps sort chronologically
    local_day_week="$(TZ="$tz" date -d "$(ts_to_date "$ts")" '+%F %G-W%V')"
    day="${local_day_week% *}"
    week="${local_day_week#* }"
    if [[ "$day" == "$today" ]]; then
      keep[$ts]=1
    fi
    if ((n_daily < keep_daily)) && [[ -z "${days[$day]:-}" ]]; then
      days[$day]=1
      keep[$ts]=1
      n_daily=$((n_daily + 1))
    fi
    if ((n_weekly < keep_weekly)) && [[ -z "${weeks[$week]:-}" ]]; then
      weeks[$week]=1
      keep[$ts]=1
      n_weekly=$((n_weekly + 1))
    fi
  done

  local removed=0
  for ts in "${stamps[@]}"; do
    if [[ -z "${keep[$ts]:-}" ]]; then
      rm -f -- "$dir/$ts.dump" "$dir/$ts.json"
      removed=$((removed + 1))
    fi
  done
  log "rotation: kept ${#keep[@]} dumps ($n_daily days, $n_weekly weeks), removed $removed"
}

# ---- PostgreSQL ----------------------------------------------------------------------
setup_pg_env() {
  export PGHOST="${PGHOST:-db}" PGPORT="${PGPORT:-5432}"
  export PGUSER="${PGUSER:-${POSTGRES_USER:-megafertil}}"
  export PGDATABASE="${PGDATABASE:-${POSTGRES_DB:-megafertil}}"
  export PGPASSWORD="${PGPASSWORD:-${POSTGRES_PASSWORD:-}}"
  export PGCONNECT_TIMEOUT="${PGCONNECT_TIMEOUT:-15}" PGAPPNAME=megafertil-backup
  if [[ -z "$PGPASSWORD" ]]; then fail "PGPASSWORD / POSTGRES_PASSWORD is not set"; fi
}

# A session that holds a REPEATABLE READ transaction open and exports its snapshot, so
# pg_dump and the row counts see exactly the same data (restore-check compares them).
# The session reads its two statements, then a FIFO that this shell only ever closes
# (never writes: a write to a psql that failed to connect would raise SIGPIPE here).
open_snapshot() {
  snapshot_dir="$(mktemp -d)"
  mkfifo "$snapshot_dir/in"
  exec {snapshot_in}<>"$snapshot_dir/in" # read-write: opening does not block
  (
    exec {snapshot_in}>&- # else this side would hold a writer and cat never sees EOF
    trap - ERR
    set +e
    {
      printf '%s\n' "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;" "SELECT pg_export_snapshot();"
      cat "$snapshot_dir/in"
    } | psql -X -q -A -t -v ON_ERROR_STOP=1 >"$snapshot_dir/out" 2>&1
  ) &
  snapshot_pid=$!
  local i line=""
  for ((i = 0; i < 600; i++)); do
    if [[ -s "$snapshot_dir/out" ]] && [[ "$(wc -l <"$snapshot_dir/out")" -ge 1 ]]; then break; fi
    if ! kill -0 "$snapshot_pid" 2>/dev/null; then break; fi
    sleep 0.1
  done
  if [[ -s "$snapshot_dir/out" ]]; then IFS= read -r line <"$snapshot_dir/out" || true; fi
  if [[ ! "$line" =~ ^[0-9A-Fa-f]+-[0-9A-Fa-f]+(-[0-9]+)?$ ]]; then
    fail "could not open a snapshot on $PGHOST:$PGPORT/$PGDATABASE: ${line:-no answer in 60 s}"
  fi
  snapshot="$line"
}

# End of input: psql ends the read-only transaction and exits.
close_snapshot() {
  if [[ -n "${snapshot_in:-}" ]]; then
    exec {snapshot_in}>&-
    snapshot_in=""
  fi
  if [[ -n "${snapshot_pid:-}" ]]; then
    wait "$snapshot_pid" 2>/dev/null || true
    snapshot_pid=""
  fi
  if [[ -n "${snapshot_dir:-}" ]]; then
    rm -rf -- "$snapshot_dir"
    snapshot_dir=""
  fi
}

# "table count" lines for MANIFEST_TABLES in the exported snapshot; "null" for a table
# that does not exist (a renamed table must not stop the backup, but it is logged).
count_rows() {
  local list
  list="$(printf "'%s'," "${MANIFEST_TABLES[@]}")"
  psql -X -q -A -t -v ON_ERROR_STOP=1 -F ' ' <<SQL
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET TRANSACTION SNAPSHOT '$snapshot';
SELECT t.name,
       CASE WHEN to_regclass(quote_ident(t.name)) IS NULL THEN 'null'
            ELSE (xpath('/row/c/text()', query_to_xml(
                   format('SELECT count(*) AS c FROM %I', t.name), false, true, '')))[1]::text
       END
FROM unnest(ARRAY[${list%,}]) WITH ORDINALITY AS t(name, pos)
ORDER BY t.pos;
COMMIT;
SQL
}

json_string() {
  local s="${1//\\/\\\\}"
  printf '"%s"' "${s//\"/\\\"}"
}

# $1 = stamp, $2 = dump path, $3 = "table count" lines; writes pg/<stamp>.json
write_manifest() {
  local ts="$1" dump="$2" counts="$3" out="$BACKUP_ROOT/pg/$1.json"
  local bytes sha version table count first=1
  while read -r table count; do
    if [[ -z "$table" ]]; then continue; fi
    if [[ ! "$count" =~ ^([0-9]+|null)$ ]]; then fail "bad row count for $table"; fi
    if [[ "$count" == null ]]; then log "WARNING: table $table not found; manifest says null"; fi
  done <<<"$counts"
  bytes="$(stat -c %s "$dump")"
  sha="$(sha256sum "$dump" | cut -d' ' -f1)"
  version="$(psql -X -q -A -t -c 'SHOW server_version')"
  {
    printf '{\n  "format": 1,\n'
    printf '  "stamp": %s,\n' "$(json_string "$ts")"
    printf '  "created_at": %s,\n' "$(json_string "$(date -u -d "$(ts_to_date "$ts")" +%Y-%m-%dT%H:%M:%SZ)")"
    printf '  "dump": %s,\n' "$(json_string "$ts.dump")"
    printf '  "dump_bytes": %s,\n' "$bytes"
    printf '  "dump_sha256": %s,\n' "$(json_string "$sha")"
    printf '  "database": %s,\n' "$(json_string "$PGDATABASE")"
    printf '  "server_version": %s,\n' "$(json_string "$version")"
    printf '  "same_snapshot": true,\n'
    printf '  "row_counts": {'
    while read -r table count; do
      if [[ -z "$table" ]]; then continue; fi
      if ((first)); then first=0; else printf ','; fi
      printf '\n    %s: %s' "$(json_string "$table")" "$count"
    done <<<"$counts"
    printf '\n  }\n}\n'
  } >"$out.partial"
  mv -f -- "$out.partial" "$out"
}

backup_postgres() {
  local ts="$1" dump="$BACKUP_ROOT/pg/$1.dump" counts
  step="postgres snapshot"
  open_snapshot
  step="pg_dump"
  pg_dump -Fc --snapshot="$snapshot" -f "$dump.partial"
  step="row counts"
  counts="$(count_rows)"
  close_snapshot
  step="pg_restore --list"
  pg_restore --list "$dump.partial" >/dev/null
  mv -f -- "$dump.partial" "$dump"
  step="manifest"
  write_manifest "$ts" "$dump" "$counts"
  log "postgres: pg/$ts.dump ($(stat -c %s "$dump") bytes) + pg/$ts.json, pg_restore --list OK"
}

# ---- MinIO ---------------------------------------------------------------------------
backup_minio() {
  local scheme=http bucket dst
  if [[ "${MINIO_SECURE:-0}" == 1 ]]; then scheme=https; fi
  if [[ -z "${MINIO_ROOT_USER:-}" || -z "${MINIO_ROOT_PASSWORD:-}" ]]; then
    fail "MINIO_ROOT_USER / MINIO_ROOT_PASSWORD is not set"
  fi
  step="mc alias"
  mc_dir="$(mktemp -d)"
  # Keys on stdin, not in the argument list (mc reads them when stdin is not a terminal).
  printf '%s\n%s\n' "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" \
    | mc --config-dir "$mc_dir" --quiet alias set backupsrc \
      "$scheme://${MINIO_ENDPOINT:-minio:9000}" >/dev/null
  for bucket in "${RECORDINGS_BUCKET:-recordings}" "${MEDIA_BUCKET:-site-media}"; do
    step="mc mirror $bucket"
    # The recordings bucket belonged to the voice agent (removed 2026-10-15): a fresh
    # install has none. Mirror it while it exists; the media bucket is always required.
    if [[ "$bucket" != "${MEDIA_BUCKET:-site-media}" ]]       && ! mc --config-dir "$mc_dir" --quiet ls "backupsrc/$bucket" >/dev/null 2>&1; then
      log "minio: bucket $bucket does not exist; skipped"
      continue
    fi
    dst="$BACKUP_ROOT/minio/$bucket"
    mkdir -p "$dst"
    mc --config-dir "$mc_dir" --quiet mirror --overwrite "backupsrc/$bucket" "$dst" >/dev/null
    log "minio: $bucket -> minio/$bucket ($(find "$dst" -type f | wc -l) files," \
      "$(find "$dst" -type f -printf '%s\n' | awk '{ s += $1 } END { print s + 0 }') bytes)"
  done
  rm -rf -- "$mc_dir"
  mc_dir=""
}

# ---- modes ---------------------------------------------------------------------------
cleanup() {
  close_snapshot
  if [[ -n "${mc_dir:-}" ]]; then rm -rf -- "$mc_dir"; fi
}

run_once() {
  umask 077 # dumps hold personal data: owner-only files on the host
  step="setup"
  backup_pid="$BASHPID"
  # errtrace passes the trap into $(...) too; only this process reports the failure
  trap '[[ "$BASHPID" != "$backup_pid" ]] || log "FAILED during ${step:-setup} (line $LINENO)" >&2' ERR
  trap cleanup EXIT
  set -o errtrace
  require_count BACKUP_KEEP_DAILY "${BACKUP_KEEP_DAILY:-14}" 1
  require_count BACKUP_KEEP_WEEKLY "${BACKUP_KEEP_WEEKLY:-8}" 0
  mkdir -p "$BACKUP_ROOT/pg" "$BACKUP_ROOT/minio"
  exec 9>"$BACKUP_ROOT/.backup.lock"
  flock -n 9 || fail "another backup is running (lock $BACKUP_ROOT/.backup.lock)"
  rm -f -- "$BACKUP_ROOT"/pg/*.partial # left by an interrupted run
  setup_pg_env

  local ts started
  ts="$(date -u +%Y%m%dT%H%M%SZ)"
  started="$(date +%s)"
  log "start $ts"
  backup_postgres "$ts"
  backup_minio
  step="rotation"
  rotate_dumps "$BACKUP_ROOT/pg"
  log "OK $ts in $(($(date +%s) - started)) s"
}

# Epoch seconds of the next BACKUP_AT in BACKUP_TZ.
next_run_epoch() {
  local at="${BACKUP_AT:-02:30}" tz="${BACKUP_TZ:-Asia/Tashkent}" now today target
  now="$(date +%s)"
  today="$(TZ="$tz" date +%F)"
  target="$(TZ="$tz" date -d "$today $at" +%s)"
  if ((target <= now)); then
    target="$(TZ="$tz" date -d "$(TZ="$tz" date -d "$today +1 day" +%F) $at" +%s)"
  fi
  echo "$target"
}

run_loop() {
  local next wait_s sleeper tz="${BACKUP_TZ:-Asia/Tashkent}"
  trap 'log "stopping"; exit 0' TERM INT
  # A wrong setting stops the service now, not at the first run hours later.
  if [[ ! "${BACKUP_AT:-02:30}" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then
    fail "BACKUP_AT must be HH:MM (24 h)"
  fi
  if ! TZ="$tz" date >/dev/null 2>&1 || [[ ! -e "/usr/share/zoneinfo/$tz" ]]; then
    fail "BACKUP_TZ is not a known time zone"
  fi
  require_count BACKUP_KEEP_DAILY "${BACKUP_KEEP_DAILY:-14}" 1
  require_count BACKUP_KEEP_WEEKLY "${BACKUP_KEEP_WEEKLY:-8}" 0
  log "scheduled daily at ${BACKUP_AT:-02:30} $tz; keeping ${BACKUP_KEEP_DAILY:-14} daily" \
    "+ ${BACKUP_KEEP_WEEKLY:-8} weekly dumps in $BACKUP_ROOT/pg"
  while true; do
    next="$(next_run_epoch)"
    log "next backup at $(TZ="$tz" date -d "@$next" '+%Y-%m-%d %H:%M %Z')"
    wait_s=$((next - $(date +%s)))
    if ((wait_s < 0)); then wait_s=0; fi
    sleep "$wait_s" &
    sleeper=$!
    wait "$sleeper"
    # A separate process: errexit is ignored inside a function or subshell tested with ||.
    if ! bash "${BASH_SOURCE[0]}" once; then
      log "FAILED: the backup did not complete; see the lines above. Next attempt tomorrow." >&2
    fi
  done
}

main() {
  case "${1:-loop}" in
    loop) run_loop ;;
    once) run_once ;;
    *) exec "$@" ;;
  esac
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
