#!/usr/bin/env bash
# Runs the same checks as CI without GitHub Actions, side by side. No arguments = all of them.
# Usage: bash scripts/check.sh [catalog] [web] [windows] [android]
# Not covered: Android lint and APK builds (need the Android SDK) and .exe builds (need Windows).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PY="$HOME/.smallapps-venv/bin/python"
[ -x "$PY" ] || PY="${PYTHON:-python}"
LOG="$(mktemp -d)"

run_catalog() {
  local rc=0
  "$PY" catalog/build_catalog.py --check || rc=1
  "$PY" windows/tools/gen_readme.py --check || rc=1
  "$PY" android/tools/apps.py check || rc=1
  "$PY" quality/score.py --check || rc=1
  return $rc
}
run_web() { (cd web && npm test); }
run_windows() { (cd windows && "$PY" -m pytest); }
run_android() { (cd android && ./gradlew -p jvm-check check --console=plain); }

# Names the failing tests first; the end of a long log often shows only passing ones.
report() {
  grep -nE -A 12 '^not ok|^✖|^FAILED|> .* FAILED$|^e: ' "$1" | head -80
  echo "--- end of log"
  tail -15 "$1"
}

[ $# -gt 0 ] || set -- catalog web windows android
for s in "$@"; do
  case "$s" in catalog|web|windows|android) ;; *) echo "Unknown suite: $s"; exit 2 ;; esac
done
pids=()
for s in "$@"; do "run_$s" >"$LOG/$s.log" 2>&1 & pids+=($!); done
failed=0
i=0
for s in "$@"; do
  if wait "${pids[$i]}"; then echo "PASS $s"; else failed=1; echo "FAIL $s (full log: $LOG/$s.log)"; report "$LOG/$s.log"; fi
  i=$((i + 1))
done
exit $failed
