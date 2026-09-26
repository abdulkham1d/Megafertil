#!/usr/bin/env bash
# Restore check (B3-2): proves that a backup restores, end to end, without touching the
# live database or the live buckets.
#
#   restore_check.sh [--self-test] [--skip-backup | --dump <dump>]
#
#   1. runs backup.sh once (a fresh dump, manifest and bucket mirror); --skip-backup
#      takes the newest dump already there, --dump a given one (see restore.sh)
#   2. restores it into the scratch database megafertil_restore_check (dropped and
#      recreated; never any other database)
#   3. compares every row count in the manifest with SELECT count(*) in the restored copy
#   4. restores one mirrored object into the scratch bucket restore-check and compares
#      its sha256 with the mirror file and with the original object in MinIO
#   5. drops the scratch database and bucket (on failure too) and prints RESTORE OK
#
# --self-test raises one manifest count by one, in a temporary copy of the manifest:
# the check must then fail with exit 1. Exit codes: 0 RESTORE OK, 1 a mismatch or a
# failure, 2 bad arguments or refused, 3 the self-test did not catch the corrupted count.
# In the backup image this script is also `restore-check`:
#   docker compose -f infra/docker-compose.yml run --rm backup restore-check
set -euo pipefail

# readlink: in the image this script is also the symlink /usr/local/bin/restore-check
check_here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
# shellcheck source=restore.sh
source "$check_here/restore.sh"
RESTORE_LOG_TAG=restore-check

mismatches=0

mismatch() {
  log "MISMATCH: $*" >&2
  mismatches=$((mismatches + 1))
}

# The manifest of a dump, with one row count raised by one when $3 is 1 (the self-test).
# Writes the copy to $2 and prints the table it changed.
manifest_copy() {
  local src="$1" dst="$2" corrupt="$3" line in_counts=0 changed=""
  while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" =~ ^\ *\"row_counts\":\ *\{ ]]; then in_counts=1; fi
    if ((corrupt && in_counts)) && [[ -z "$changed" ]] \
      && [[ "$line" =~ ^(\ +\"([a-z0-9_]+)\":\ *)([0-9]+)(,?)$ ]]; then
      changed="${BASH_REMATCH[2]}"
      line="${BASH_REMATCH[1]}$((10#${BASH_REMATCH[3]} + 1))${BASH_REMATCH[4]}"
    fi
    printf '%s\n' "$line"
  done <"$src" >"$dst"
  if ((corrupt)) && [[ -z "$changed" ]]; then fail "self-test: no row count to corrupt in $src"; fi
  printf '%s\n' "$changed"
}

# "table expected actual" per manifest entry, counted in database $2 ("null": no table).
restored_counts() {
  psql -X -q -A -t -v ON_ERROR_STOP=1 -F ' ' -d "$2" -v manifest="$(cat "$1")" <<'SQL'
SELECT r.key,
       coalesce(r.value, 'null'),
       CASE WHEN to_regclass(quote_ident(r.key)) IS NULL THEN 'null'
            ELSE (xpath('/row/c/text()', query_to_xml(
                   format('SELECT count(*) AS c FROM %I', r.key), false, true, '')))[1]::text
       END
FROM json_each_text((:'manifest')::json -> 'row_counts') AS r;
SQL
}

compare_counts() {
  local manifest="$1" db="$2" rows table expected actual n=0
  rows="$(restored_counts "$manifest" "$db")"
  while read -r table expected actual; do
    if [[ -z "$table" ]]; then continue; fi
    n=$((n + 1))
    if [[ "$expected" != "$actual" ]]; then
      mismatch "$table: manifest $expected, restored $actual"
    fi
  done <<<"$rows"
  if ((n == 0)); then mismatch "the manifest lists no row counts"; fi
  log "row counts: $n tables compared"
}

sha_of_object() {
  mcq cat "restoredst/$1" | sha256sum | cut -d' ' -f1
}

# The newest file of the first bucket mirror that has one: "bucket<TAB>key", or nothing.
pick_object() {
  local bucket key
  for bucket in "${RECORDINGS_BUCKET:-recordings}" "${MEDIA_BUCKET:-site-media}"; do
    if [[ ! -d "$BACKUP_ROOT/minio/$bucket" ]]; then continue; fi
    key="$(find "$BACKUP_ROOT/minio/$bucket" -type f -printf '%T@ %P\n' | sort -nr \
      | sed -n '1s/^[^ ]* //p')"
    if [[ -n "$key" ]]; then
      printf '%s\t%s\n' "$bucket" "$key"
      return 0
    fi
  done
}

check_media() {
  local picked bucket key sha_mirror sha_restored sha_original
  picked="$(pick_object)"
  mc_setup
  if [[ -z "$picked" ]]; then
    for bucket in "${RECORDINGS_BUCKET:-recordings}" "${MEDIA_BUCKET:-site-media}"; do
      if [[ -n "$(mcq ls --recursive "restoredst/$bucket" 2>/dev/null | sed -n 1p)" ]]; then
        mismatch "the mirror of $bucket is empty but the bucket has objects"
      fi
    done
    log "WARNING: both buckets are empty; no object to check"
    return 0
  fi
  bucket="${picked%%$'\t'*}"
  key="${picked#*$'\t'}"
  sha_mirror="$(sha256sum <"$BACKUP_ROOT/minio/$bucket/$key" | cut -d' ' -f1)"
  restore_media "$bucket" "$SCRATCH_BUCKET" "$key" 0
  sha_restored="$(sha_of_object "$SCRATCH_BUCKET/$key")"
  if mcq stat "restoredst/$bucket/$key" >/dev/null 2>&1; then
    sha_original="$(sha_of_object "$bucket/$key")"
  else
    log "note: $bucket/$key is no longer in MinIO (the mirror keeps deleted objects)"
    sha_original="$sha_mirror"
  fi
  if [[ "$sha_restored" != "$sha_mirror" || "$sha_restored" != "$sha_original" ]]; then
    mismatch "$bucket/$key: the restored object's sha256 differs from the original"
  else
    log "media: $bucket/$key restored into $SCRATCH_BUCKET, sha256 matches the original"
  fi
}

drop_scratch() {
  if [[ -n "${pg_ready:-}" ]]; then drop_scratch_db; fi
  if [[ -n "${mc_dir:-}" ]]; then drop_scratch_bucket; fi
}

cleanup_check() {
  set +e
  if ((cleaned == 0)); then drop_scratch; fi
  if [[ -n "${check_tmp:-}" ]]; then rm -rf -- "$check_tmp"; fi
  cleanup_restore
}

check_main() {
  local self_test=0 skip_backup=0 dump_arg="" dump manifest changed=""
  while (($#)); do
    case "$1" in
      --self-test) self_test=1 && shift ;;
      --skip-backup) skip_backup=1 && shift ;;
      --dump)
        if (($# < 2)) || [[ -z "$2" ]]; then refuse "--dump needs a value"; fi
        dump_arg="$2" && shift 2 ;;
      -h | --help) sed -n '5,18p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' && exit 0 ;;
      *) refuse "unknown argument $1 (the check only ever restores into $SCRATCH_DB)" ;;
    esac
  done
  if ((skip_backup)) && [[ -n "$dump_arg" ]]; then refuse "--skip-backup or --dump, not both"; fi

  umask 077
  cleaned=0
  trap cleanup_check EXIT
  check_pid="$BASHPID"
  trap '[[ "$BASHPID" != "$check_pid" ]] || log "FAILED (line $LINENO)" >&2' ERR
  set -o errtrace
  take_restore_lock
  check_tmp="$(mktemp -d)"

  if [[ -z "$dump_arg" && "$skip_backup" == 0 ]]; then
    log "step 1: backup.sh once"
    bash "$check_here/backup.sh" once || fail "the backup did not complete"
  fi
  dump="$(resolve_dump "${dump_arg:-latest}")"
  manifest="${dump%.dump}.json"
  if [[ ! -f "$manifest" ]]; then fail "no manifest next to $(basename "$dump")"; fi
  log "checking $(basename "$dump")"

  changed="$(manifest_copy "$manifest" "$check_tmp/manifest.json" "$self_test")"
  if ((self_test)); then
    log "self-test: the manifest count of $changed is raised by one; the check must fail"
  fi

  restore_database "$dump" "$SCRATCH_DB" 0
  compare_counts "$check_tmp/manifest.json" "$SCRATCH_DB"
  check_media

  drop_scratch
  cleaned=1
  if db_exists "$SCRATCH_DB"; then fail "the scratch database $SCRATCH_DB is still there"; fi
  if bucket_exists "$SCRATCH_BUCKET"; then fail "the scratch bucket $SCRATCH_BUCKET is still there"; fi

  if ((self_test)); then
    if ((mismatches == 0)); then
      log "SELF-TEST FAILED: the corrupted count of $changed was not caught" >&2
      exit 3
    fi
    log "RESTORE FAILED: $mismatches mismatch(es) (self-test: the corrupted count was caught)" >&2
    exit 1
  fi
  if ((mismatches > 0)); then
    log "RESTORE FAILED: $mismatches mismatch(es)" >&2
    exit 1
  fi
  log "RESTORE OK ($(basename "$dump"))"
  echo "RESTORE OK"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  check_main "$@"
fi
