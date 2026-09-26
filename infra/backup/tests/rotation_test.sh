#!/usr/bin/env bash
# Rotation test for backup.sh (B3-1). Plain bash, no database and no MinIO: it builds
# directories of fake dumps (one per night at 02:30 Asia/Tashkent, plus a few manual
# runs) and checks exactly which ones rotate_dumps keeps.
#
#   docker compose -f infra/docker-compose.yml run --rm --entrypoint bash backup /opt/backup/tests/rotation_test.sh
#
# Prints ROTATION OK and exits 0 when every case passes.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../backup.sh
source "$here/../backup.sh"

export BACKUP_TZ=Asia/Tashkent
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
failures=0

# UTC file stamp of a local Tashkent time, e.g. "2026-09-25 02:30" -> 20260924T213000Z
stamp() {
  TZ=UTC date -d "TZ=\"Asia/Tashkent\" $1" +%Y%m%dT%H%M%SZ
}

# Local day $1 minus $2 days, as YYYY-MM-DD.
day_minus() {
  date -d "$1 -$2 days" +%F
}

# One nightly dump + manifest for each of the $2 local days ending on $1.
make_series() {
  local dir="$1" last_day="$2" days="$3" i ts
  mkdir -p "$dir"
  for ((i = 0; i < days; i++)); do
    ts="$(stamp "$(day_minus "$last_day" "$i") 02:30")"
    : >"$dir/$ts.dump"
    printf '{}\n' >"$dir/$ts.json"
  done
}

add_dump() {
  local dir="$1" ts
  ts="$(stamp "$2")"
  : >"$dir/$ts.dump"
  printf '{}\n' >"$dir/$ts.json"
}

# Sorted stamps of the dumps left in a directory.
remaining() {
  find "$1" -maxdepth 1 -type f -name '*.dump' -printf '%f\n' | sed 's/\.dump$//' | sort
}

# The expected stamps: nightly dumps of the given local days, sorted.
expect_nightly() {
  local d
  for d in "$@"; do stamp "$d 02:30"; done
}

check() {
  local name="$1" dir="$2" expected="$3" actual
  actual="$(remaining "$dir")"
  if [[ "$actual" != "$expected" ]]; then
    echo "FAIL $name: kept dumps differ"
    diff <(printf '%s\n' "$expected") <(printf '%s\n' "$actual") || true
    failures=$((failures + 1))
    return 0
  fi
  local ts
  for ts in $actual; do
    if [[ ! -f "$dir/$ts.json" ]]; then
      echo "FAIL $name: manifest of a kept dump $ts was removed"
      failures=$((failures + 1))
    fi
  done
  if [[ "$(find "$dir" -maxdepth 1 -name '*.json' | wc -l)" -ne "$(printf '%s\n' "$actual" | wc -l)" ]]; then
    echo "FAIL $name: a manifest of a removed dump was left behind"
    failures=$((failures + 1))
  fi
  echo "ok   $name ($(printf '%s\n' "$actual" | wc -l) dumps kept)"
}

# Every case runs as of 2026-09-26 unless it says otherwise, so the real date never matters.
export BACKUP_TODAY=2026-09-26

# The 14 local days 2026-09-12 .. 2026-09-25 (the daily window of every case below).
daily_days=()
for ((i = 13; i >= 0; i--)); do daily_days+=("$(day_minus 2026-09-25 "$i")"); done

# ---- 1. The plan's case: 40 nights, defaults 14 daily + 8 weekly -----------------
# ISO weeks older than the daily window: their Sunday dumps (09-06, 08-30, 08-23)
# are kept; the week of 09-07..09-13 already has its Sunday inside the daily window.
# Two manual runs: 09-25 10:00 is the newest of its day and replaces that night's
# dump; 09-01 12:00 is neither daily nor the newest of its week, so it goes.
# The Sunday 02:30 Tashkent dump is named after Saturday 21:30 UTC: the weekday is
# taken in Tashkent time, not from the UTC name.
dir="$work/case1"
make_series "$dir" 2026-09-25 40
add_dump "$dir" "2026-09-25 10:00"
add_dump "$dir" "2026-09-01 12:00"
printf 'owner note\n' >"$dir/README.txt"
BACKUP_KEEP_DAILY=14 BACKUP_KEEP_WEEKLY=8 rotate_dumps "$dir" >/dev/null
expected="$(
  {
    expect_nightly 2026-08-23 2026-08-30 2026-09-06 "${daily_days[@]:0:13}"
    stamp "2026-09-25 10:00"
  } | sort
)"
check "40 nights: 14 daily + 3 weekly Sundays" "$dir" "$expected"
if [[ ! -f "$dir/README.txt" ]]; then
  echo "FAIL rotation removed a file that is not a dump"
  failures=$((failures + 1))
fi
for ts in $(remaining "$dir"); do
  if [[ "$ts" < "$(stamp "2026-09-12 00:00")" ]] \
    && [[ "$(TZ=Asia/Tashkent date -d "$(ts_to_date "$ts")" +%u)" != 7 ]]; then
    echo "FAIL weekly dump $ts is not a Sunday in Tashkent"
    failures=$((failures + 1))
  fi
done

# ---- 2. 90 nights: at most 8 weeks, counting the weeks inside the daily window ---
dir="$work/case2"
make_series "$dir" 2026-09-25 90
rotate_dumps "$dir" >/dev/null
expected="$(
  expect_nightly 2026-08-09 2026-08-16 2026-08-23 2026-08-30 2026-09-06 "${daily_days[@]}" | sort
)"
check "90 nights: weekly capped at 8 weeks" "$dir" "$expected"

# ---- 3. A missed Sunday: the week keeps its newest dump (Saturday) ---------------
dir="$work/case3"
make_series "$dir" 2026-09-25 40
rm -f "$dir/$(stamp "2026-08-30 02:30").dump" "$dir/$(stamp "2026-08-30 02:30").json"
rotate_dumps "$dir" >/dev/null
expected="$(
  expect_nightly 2026-08-23 2026-08-29 2026-09-06 "${daily_days[@]}" | sort
)"
check "missed Sunday: the week's newest dump stays" "$dir" "$expected"

# ---- 4. Settings from the environment ----------------------------------------------
dir="$work/case4"
make_series "$dir" 2026-09-25 40
BACKUP_KEEP_DAILY=3 BACKUP_KEEP_WEEKLY=0 rotate_dumps "$dir" >/dev/null
expected="$(expect_nightly 2026-09-23 2026-09-24 2026-09-25 | sort)"
check "BACKUP_KEEP_DAILY=3 BACKUP_KEEP_WEEKLY=0" "$dir" "$expected"

# ---- 6. Manual runs on the current day never delete that day's dumps --------------
dir="$work/case6"
make_series "$dir" 2026-09-25 14
add_dump "$dir" "2026-09-25 10:00"
add_dump "$dir" "2026-09-25 11:00"
BACKUP_TODAY=2026-09-25 rotate_dumps "$dir" >/dev/null
expected="$(
  {
    expect_nightly "${daily_days[@]}"
    stamp "2026-09-25 10:00"
    stamp "2026-09-25 11:00"
  } | sort
)"
check "same-day manual runs keep the nightly and each other" "$dir" "$expected"
# the next day's rotation keeps only that day's newest dump, as for any older day
BACKUP_TODAY=2026-09-26 BACKUP_KEEP_DAILY=14 rotate_dumps "$dir" >/dev/null
expected="$(
  {
    expect_nightly "${daily_days[@]:0:13}"
    stamp "2026-09-25 11:00"
  } | sort
)"
check "the next day keeps one dump of the manual-run day" "$dir" "$expected"

# ---- 5. Invalid settings are refused before anything is deleted ------------------
dir="$work/case5"
make_series "$dir" 2026-09-25 20
for bad in "BACKUP_KEEP_DAILY=0" "BACKUP_KEEP_DAILY=x" "BACKUP_KEEP_DAILY=08" "BACKUP_KEEP_WEEKLY=-1"; do
  if (env "$bad" bash -c 'source "$1"; rotate_dumps "$2"' _ "$here/../backup.sh" "$dir" >/dev/null 2>&1); then
    echo "FAIL $bad was accepted"
    failures=$((failures + 1))
  fi
done
if [[ "$(remaining "$dir" | wc -l)" -ne 20 ]]; then
  echo "FAIL an invalid setting deleted dumps"
  failures=$((failures + 1))
else
  echo "ok   invalid settings refused, nothing deleted"
fi

if ((failures > 0)); then
  echo "ROTATION FAILED ($failures)"
  exit 1
fi
echo "ROTATION OK"
