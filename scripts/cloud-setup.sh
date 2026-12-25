#!/usr/bin/env bash
# Installs test dependencies when a Claude Code cloud session starts. Does nothing on a local computer.
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
VENV="$HOME/.smallapps-venv"
LOG="$(mktemp -d)"

setup_python() {
  if [ ! -x "$VENV/bin/python" ]; then
    if command -v uv >/dev/null; then uv venv --seed --python 3.12 "$VENV"; else python3 -m venv "$VENV"; fi || return 1
  fi
  "$VENV/bin/python" -m pip install -q --timeout 30 --retries 5 -r windows/requirements-dev.txt
}
setup_web() { (cd web && npm ci --no-audit --no-fund); }

setup_python >"$LOG/python.log" 2>&1 & py=$!
setup_web >"$LOG/web.log" 2>&1 & web=$!
# A failure is reported to Claude but does not block the session.
wait $py && echo "Python dependencies ready" || { echo "Python setup FAILED:"; tail -15 "$LOG/python.log"; }
wait $web && echo "Web dependencies ready" || { echo "Web setup FAILED:"; tail -15 "$LOG/web.log"; }
echo "Run tests with: bash scripts/check.sh [catalog] [web] [windows] [android]"
exit 0
