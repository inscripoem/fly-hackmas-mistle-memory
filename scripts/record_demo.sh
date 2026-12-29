#!/usr/bin/env bash
# One live take. Use record_demo.py separately for offline edits.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root/.."
mode=${1:-}
if [[ "$mode" != --capture && "$mode" != --resume-wake ]]; then
  echo "Usage: $0 --capture|--resume-wake /absolute/path/to/take /absolute/path/to/state-backup.json" >&2
  exit 2
fi
take=${2:?Missing take directory}
backup=${3:?Missing clean state backup}
[[ "$take" = /* && "$backup" = /* && -s "$backup" ]]
if [[ ${4:-} != in-devshell ]]; then
  exec nix develop -c bash "$root/scripts/record_demo.sh" "$@" in-devshell
fi
if [[ "$mode" == --capture ]]; then
  mkdir -p "$take"
  [[ -z $(ls -A "$take") ]] || { echo "Use an empty take directory" >&2; exit 1; }
else
  [[ -s "$take/entries.json" && -s "$take/main.webm" && ! -e "$take/restored.json" ]] ||
    { echo "Need an interrupted take before state restoration" >&2; exit 1; }
  cmp "$backup" "$take/prepared.json"
fi
jq -e '
  (if type == "array" then {records: .} else . end) |
  (.records | length == 5 and all(.[]; .person != "Nina" and .person != "Leo")) and
  ((.reroutes // []) | length == 0) and
  ((.superseded // []) | all(.[]; . != "demo-nina-old" and . != "demo-leo-old"))
' "$backup" >/dev/null || { echo "Expected the five-record pre-demo backup" >&2; exit 1; }
node -p "require.resolve('playwright')"
[[ -x "$CHROME_PATH" ]]
if ss -ltH 'sport = :18080' | grep -q .; then
  echo "Port 18080 is in use" >&2
  exit 1
fi

sprite=hackmas-agent
remote=/home/sprite/mistle-memory/state.json
restore() {
  local check="$take/$1.json"
  fly sprites file push -s "$sprite" "$backup" "$remote" &&
    fly sprites exec -s "$sprite" -- sudo chown sprite:sprite "$remote" &&
    fly sprites file pull -s "$sprite" "$remote" "$check" &&
    cmp "$backup" "$check" &&
    [[ $(fly sprites exec -s "$sprite" -- stat -c "%U:%G" "$remote") == sprite:sprite ]] &&
    echo "Verified clean state on $sprite"
}
cleanup() {
  local rc=$?
  trap - EXIT INT TERM
  if ! restore restored; then
    echo 'Restore failed, retrying' >&2
    restore restored || { echo 'Check remote state immediately' >&2; rc=1; }
  fi
  kill "$proxy" 2>/dev/null || :
  wait "$proxy" 2>/dev/null || :
  exit "$rc"
}

timeout 900 fly sprites proxy -s "$sprite" 18080:8080 > "$take/proxy.log" 2>&1 &
proxy=$!
trap 'exit 130' INT TERM
trap cleanup EXIT
if [[ "$mode" == --capture ]]; then
  restore prepared
fi
node "$root/scripts/record_demo.cjs" "$take" "$mode"
