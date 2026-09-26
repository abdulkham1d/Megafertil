#!/usr/bin/env bash
# Mega Fertil restore (B3-2): puts a backup made by backup.sh back into PostgreSQL or
# MinIO. The default target is always a scratch copy; the live database and the live
# buckets are written only with --yes-i-know. Nothing leaves this machine (CLAUDE.md
# rule 12).
#
#   restore.sh <dump> [--target <db>] [--yes-i-know]
#       <dump>: a path, a file name or a stamp in /backups/pg, or "latest".
#       Default target: the scratch database megafertil_restore_check, dropped and
#       recreated. Any other target is restored into <target>_restoring first and then
#       renamed into place, so a failed restore never touches it; a database it replaces
#       is kept as <target>_pre_<UTC stamp>. The live database (PGDATABASE) needs
#       --yes-i-know and no open sessions: stop crm and worker first.
#   restore.sh --media <bucket> [--target-bucket <bucket>] [--object <key>] [--yes-i-know]
#       mc mirror of /backups/minio/<bucket> into the target bucket, never --remove and
#       never --overwrite. Default target: the scratch bucket restore-check, dropped and
#       recreated; the live buckets need --yes-i-know. --object restores one object.
#   restore.sh --drop-scratch
#       drops the scratch database and the scratch bucket.
#
# Exit codes: 0 done, 1 failed, 2 refused or bad arguments (nothing was written).
# In the backup image this script is also `restore`, e.g.
#   docker compose -f infra/docker-compose.yml run --rm backup restore latest
# Credentials come from the environment and are never printed. Sourcing this file only
# defines the functions (restore_check.sh and tests/restore_test.sh do that).
set -euo pipefail

BACKUP_ROOT="${BACKUP_ROOT:-/backups}"
RESTORE_LOG_TAG="${RESTORE_LOG_TAG:-restore}"
# Fixed on purpose: the restore check writes to these and to nothing else.
readonly SCRATCH_DB=megafertil_restore_check
readonly SCRATCH_BUCKET=restore-check
# Short enough for the "_restoring" and "_pre_<stamp>" names (PostgreSQL allows 63).
readonly DB_NAME_RE='^[a-z_][a-z0-9_]{0,39}$'
readonly BUCKET_RE='^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$'
readonly DUMP_STAMP_RE='^[0-9]{8}T[0-9]{6}Z$'

log() {
  printf '%s %s: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$RESTORE_LOG_TAG" "$*"
}

fail() {
  log "FAILED: $*" >&2
  exit 1
}

refuse() {
  log "REFUSED: $*" >&2
  exit 2
}

usage() {
  sed -n '7,21p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

# ---- guards (no connection needed) ----------------------------------------------------
is_live_db() {
  local name="$1" live
  for live in "${PGDATABASE:-}" "${POSTGRES_DB:-}" megafertil; do
    if [[ -n "$live" && "$name" == "$live" ]]; then return 0; fi
  done
  return 1
}

is_live_bucket() {
  [[ "$1" == "${RECORDINGS_BUCKET:-recordings}" || "$1" == "${MEDIA_BUCKET:-site-media}" ]]
}

stop_instruction() {
  log "the live database: stop the services that write to it first, start them after:"
  log "  docker compose -f infra/docker-compose.yml stop crm worker"
  log "  docker compose -f infra/docker-compose.yml run --rm backup restore <dump> --target $1 --yes-i-know"
  log "  docker compose -f infra/docker-compose.yml start crm worker"
}

check_db_target() {
  local target="$1" yes="$2"
  if [[ ! "$target" =~ $DB_NAME_RE ]]; then
    refuse "bad database name '$target' (a-z, 0-9 and _, at most 40 characters)"
  fi
  case "$target" in
    postgres | template0 | template1) refuse "$target is a system database" ;;
  esac
  if is_live_db "$SCRATCH_DB"; then
    refuse "the live database is named like the scratch database $SCRATCH_DB"
  fi
  if is_live_db "$target" && ((yes == 0)); then
    stop_instruction "$target" >&2
    refuse "$target is the live database; restoring over it needs --yes-i-know"
  fi
}

check_bucket_target() {
  local bucket="$1" yes="$2"
  if [[ ! "$bucket" =~ $BUCKET_RE ]]; then refuse "bad bucket name '$bucket'"; fi
  if is_live_bucket "$SCRATCH_BUCKET"; then
    refuse "a live bucket is named like the scratch bucket $SCRATCH_BUCKET"
  fi
  if is_live_bucket "$bucket" && ((yes == 0)); then
    refuse "$bucket is a live bucket; restoring into it needs --yes-i-know"
  fi
}

# An object key inside the mirror: relative, no "." or ".." segment.
check_object_key() {
  local key="$1" part
  local -a parts
  if [[ -z "$key" || "$key" == /* || "$key" == *$'\n'* ]]; then refuse "bad object key"; fi
  IFS=/ read -r -a parts <<<"$key"
  for part in "${parts[@]}"; do
    if [[ -z "$part" || "$part" == . || "$part" == .. ]]; then refuse "bad object key '$key'"; fi
  done
}

# ---- dumps ----------------------------------------------------------------------------
resolve_dump() {
  local arg="$1" name
  if [[ "$arg" == latest ]]; then
    name="$(find "$BACKUP_ROOT/pg" -maxdepth 1 -type f -name '*.dump' -printf '%f\n' 2>/dev/null \
      | sed 's/\.dump$//' | grep -E "$DUMP_STAMP_RE" | sort | sed -n '$p' || true)"
    if [[ -z "$name" ]]; then fail "no dump in $BACKUP_ROOT/pg"; fi
    printf '%s\n' "$BACKUP_ROOT/pg/$name.dump"
  elif [[ -f "$arg" ]]; then
    printf '%s\n' "$arg"
  elif [[ "$arg" != */* && -f "$BACKUP_ROOT/pg/$arg" ]]; then
    printf '%s\n' "$BACKUP_ROOT/pg/$arg"
  elif [[ "$arg" != */* && -f "$BACKUP_ROOT/pg/$arg.dump" ]]; then
    printf '%s\n' "$BACKUP_ROOT/pg/$arg.dump"
  else
    fail "dump not found: $arg"
  fi
}

# pg_restore --list, and the sha256 of the manifest next to the dump when there is one.
verify_dump() {
  local dump="$1" manifest="${1%.dump}.json" expected actual
  if [[ ! -s "$dump" ]]; then fail "empty or missing dump $dump"; fi
  if ! pg_restore --list "$dump" >/dev/null; then fail "pg_restore --list cannot read $dump"; fi
  if [[ ! -f "$manifest" ]]; then
    log "WARNING: no manifest next to $(basename "$dump"); sha256 not checked"
    return 0
  fi
  expected="$(sed -n 's/.*"dump_sha256": *"\([0-9a-f]\{64\}\)".*/\1/p' "$manifest")"
  actual="$(sha256sum "$dump" | cut -d' ' -f1)"
  if [[ -z "$expected" ]]; then fail "the manifest $(basename "$manifest") has no dump_sha256"; fi
  if [[ "$expected" != "$actual" ]]; then
    fail "$(basename "$dump") does not match the sha256 in its manifest"
  fi
  log "dump $(basename "$dump"): pg_restore --list OK, sha256 matches the manifest"
}

# ---- PostgreSQL -----------------------------------------------------------------------
setup_pg_env() {
  export PGHOST="${PGHOST:-db}" PGPORT="${PGPORT:-5432}"
  export PGUSER="${PGUSER:-${POSTGRES_USER:-megafertil}}"
  export PGPASSWORD="${PGPASSWORD:-${POSTGRES_PASSWORD:-}}"
  export PGCONNECT_TIMEOUT="${PGCONNECT_TIMEOUT:-15}" PGAPPNAME=megafertil-restore
  if [[ -z "$PGPASSWORD" ]]; then fail "PGPASSWORD / POSTGRES_PASSWORD is not set"; fi
  MAINT_DB="${RESTORE_MAINTENANCE_DB:-postgres}"
  pg_ready=1
}

# psql on the maintenance database; statements on stdin, names passed as -v variables.
# Warnings and errors only: no "does not exist, skipping" notice from DROP IF EXISTS.
sql() {
  PGOPTIONS="${PGOPTIONS:-} -c client_min_messages=warning" \
    psql -X -q -A -t -v ON_ERROR_STOP=1 -d "$MAINT_DB" "$@"
}

db_exists() {
  [[ "$(sql -v db="$1" <<<"SELECT 1 FROM pg_database WHERE datname = :'db';")" == 1 ]]
}

# "" when nobody else is connected to $1, else "<count> (<application names>)".
other_sessions() {
  sql -v db="$1" <<'SQL'
SELECT count(*) || ' (' || string_agg(DISTINCT coalesce(nullif(application_name, ''), '?'), ', ') || ')'
FROM pg_stat_activity WHERE datname = :'db' AND pid <> pg_backend_pid()
HAVING count(*) > 0;
SQL
}

# Only the scratch database or a staging copy of this script is ever dropped.
drop_database() {
  local db="$1"
  if is_live_db "$db" || [[ "$db" != "$SCRATCH_DB" && "$db" != *_restoring ]]; then
    fail "internal: will not drop database $db"
  fi
  sql -v db="$db" <<<'DROP DATABASE IF EXISTS :"db" WITH (FORCE);'
}

create_database() {
  sql -v db="$1" <<<'CREATE DATABASE :"db" TEMPLATE template0;'
}

# Objects end up owned by the restoring user (the stack's user, who owned them before).
pg_restore_into() {
  pg_restore --no-owner --no-privileges --single-transaction -d "$1" "$2"
}

restore_scratch() {
  local dump="$1"
  log "restoring $(basename "$dump") into the scratch database $SCRATCH_DB"
  drop_database "$SCRATCH_DB"
  create_database "$SCRATCH_DB"
  if ! pg_restore_into "$SCRATCH_DB" "$dump"; then
    drop_database "$SCRATCH_DB"
    fail "pg_restore into $SCRATCH_DB failed; the scratch database was dropped"
  fi
  log "restored into $SCRATCH_DB"
  if [[ "$RESTORE_LOG_TAG" == restore ]]; then # restore-check drops it itself
    log "look at it, then drop it with: restore --drop-scratch"
  fi
}

# Restore into <target>_restoring, then rename it into place in one transaction.
replace_database() {
  local dump="$1" target="$2" yes="$3" staging="$2_restoring" kept="" busy
  if is_live_db "$target"; then stop_instruction "$target"; fi
  if db_exists "$target"; then
    if ((yes == 0)); then refuse "database $target exists and would be replaced; add --yes-i-know"; fi
    busy="$(other_sessions "$target")"
    if [[ -n "$busy" ]]; then
      refuse "$target has open sessions: $busy. Stop crm and worker first."
    fi
    kept="${target}_pre_$(date -u +%Y%m%d%H%M%S)"
  fi
  log "restoring $(basename "$dump") into $staging"
  drop_database "$staging"
  create_database "$staging"
  if ! pg_restore_into "$staging" "$dump"; then
    drop_database "$staging"
    fail "pg_restore into $staging failed; $target was not touched"
  fi
  if [[ -z "$kept" ]]; then
    sql -v s="$staging" -v t="$target" <<<'ALTER DATABASE :"s" RENAME TO :"t";'
    log "restored into the new database $target"
    return 0
  fi
  busy="$(other_sessions "$target")" # the restore may have taken minutes
  if [[ -n "$busy" ]]; then
    drop_database "$staging"
    refuse "$target has open sessions again: $busy. Nothing was replaced."
  fi
  sql -v s="$staging" -v t="$target" -v k="$kept" <<'SQL'
BEGIN;
ALTER DATABASE :"t" RENAME TO :"k";
ALTER DATABASE :"s" RENAME TO :"t";
COMMIT;
SQL
  log "restored into $target; the previous $target is kept as $kept"
  log "drop it once everything is checked: DROP DATABASE $kept;"
}

restore_database() {
  local dump target="$2" yes="$3"
  check_db_target "$target" "$yes"
  dump="$(resolve_dump "$1")"
  verify_dump "$dump"
  setup_pg_env
  if [[ "$target" == "$SCRATCH_DB" ]]; then
    restore_scratch "$dump"
  else
    replace_database "$dump" "$target" "$yes"
  fi
}

drop_scratch_db() {
  if [[ -z "${pg_ready:-}" ]]; then setup_pg_env; fi
  drop_database "$SCRATCH_DB"
  log "scratch database $SCRATCH_DB dropped"
}

# ---- MinIO ----------------------------------------------------------------------------
mc_setup() {
  local scheme=http
  if [[ -n "${mc_dir:-}" ]]; then return 0; fi
  if [[ "${MINIO_SECURE:-0}" == 1 ]]; then scheme=https; fi
  if [[ -z "${MINIO_ROOT_USER:-}" || -z "${MINIO_ROOT_PASSWORD:-}" ]]; then
    fail "MINIO_ROOT_USER / MINIO_ROOT_PASSWORD is not set"
  fi
  mc_dir="$(mktemp -d)"
  # Keys on stdin, not in the argument list (mc reads them when stdin is not a terminal).
  printf '%s\n%s\n' "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" \
    | mc --config-dir "$mc_dir" --quiet alias set restoredst \
      "$scheme://${MINIO_ENDPOINT:-minio:9000}" >/dev/null
}

mcq() {
  mc --config-dir "$mc_dir" --quiet "$@"
}

bucket_exists() {
  mcq stat "restoredst/$1" >/dev/null 2>&1
}

drop_scratch_bucket() {
  mc_setup
  if is_live_bucket "$SCRATCH_BUCKET"; then fail "internal: will not drop a live bucket"; fi
  if bucket_exists "$SCRATCH_BUCKET"; then
    mcq rb --force "restoredst/$SCRATCH_BUCKET" >/dev/null
  fi
  log "scratch bucket $SCRATCH_BUCKET dropped"
}

restore_media() {
  local bucket="$1" target="$2" object="$3" yes="$4" src
  check_bucket_target "$target" "$yes"
  if [[ ! "$bucket" =~ $BUCKET_RE ]]; then refuse "bad bucket name '$bucket'"; fi
  if [[ -n "$object" ]]; then check_object_key "$object"; fi
  src="$BACKUP_ROOT/minio/$bucket"
  if [[ ! -d "$src" ]]; then fail "no mirror of $bucket in $BACKUP_ROOT/minio"; fi
  if [[ -n "$object" && ! -f "$src/$object" ]]; then fail "$object is not in the mirror of $bucket"; fi
  mc_setup
  if [[ "$target" == "$SCRATCH_BUCKET" ]]; then
    drop_scratch_bucket >/dev/null
    mcq mb "restoredst/$target" >/dev/null
  else
    mcq mb --ignore-existing "restoredst/$target" >/dev/null
  fi
  if [[ -n "$object" ]]; then
    mcq cp "$src/$object" "restoredst/$target/$object" >/dev/null
    log "media: $bucket/$object -> $target"
  else
    # Never --remove and never --overwrite: objects already in the bucket stay as they are.
    mcq mirror "$src" "restoredst/$target" >/dev/null
    log "media: minio/$bucket ($(find "$src" -type f | wc -l) files) -> $target"
  fi
}

# ---- entry point ----------------------------------------------------------------------
take_restore_lock() {
  mkdir -p "$BACKUP_ROOT"
  exec {restore_lock}>"$BACKUP_ROOT/.restore.lock"
  flock -n "$restore_lock" || refuse "another restore or restore-check is running"
}

cleanup_restore() {
  if [[ -n "${mc_dir:-}" ]]; then rm -rf -- "$mc_dir"; fi
}

main() {
  local mode="" dump="" target="$SCRATCH_DB" target_bucket="$SCRATCH_BUCKET" bucket=""
  local object="" yes=0 db_opts=0 media_opts=0
  while (($#)); do
    case "$1" in
      --target | --media | --target-bucket | --object)
        if (($# < 2)) || [[ -z "$2" ]]; then refuse "$1 needs a value"; fi ;;&
      --target) target="$2" db_opts=1 && shift 2 ;;
      --media) mode=media bucket="$2" && shift 2 ;;
      --target-bucket) target_bucket="$2" media_opts=1 && shift 2 ;;
      --object) object="$2" media_opts=1 && shift 2 ;;
      --yes-i-know) yes=1 && shift ;;
      --drop-scratch) mode=drop && shift ;;
      -h | --help) usage && exit 0 ;;
      -*) refuse "unknown option $1 (see --help)" ;;
      *)
        if [[ -n "$dump" ]]; then refuse "one dump at a time"; fi
        dump="$1" mode="${mode:-db}" && shift ;;
    esac
  done
  trap cleanup_restore EXIT
  restore_pid="$BASHPID"
  # errtrace passes the trap into $(...) too; only this process reports the failure
  trap '[[ "$BASHPID" != "$restore_pid" ]] || log "FAILED (line $LINENO)" >&2' ERR
  set -o errtrace
  case "$mode" in
    db)
      if ((media_opts)); then refuse "--target-bucket and --object belong to --media"; fi
      check_db_target "$target" "$yes"
      take_restore_lock
      restore_database "$dump" "$target" "$yes"
      ;;
    media)
      if [[ -n "$dump" ]] || ((db_opts)); then refuse "--media takes no dump and no --target"; fi
      take_restore_lock
      restore_media "$bucket" "$target_bucket" "$object" "$yes"
      ;;
    drop)
      if [[ -n "$dump" ]] || ((db_opts || media_opts)); then refuse "--drop-scratch takes no other argument"; fi
      take_restore_lock
      drop_scratch_db
      drop_scratch_bucket
      ;;
    *) usage >&2 && exit 2 ;;
  esac
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
