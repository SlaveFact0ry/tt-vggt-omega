#!/usr/bin/env bash
# Stage-1 (P-1) device runner: board lock + `tt-smi -s` pre-check + watchdog around harness.py.
#
#   port/stage1/run_stage1.sh <name> <limit_s> [--wait MINUTES] -- <harness.py args>
#
# Safety rules (port/CONTEX.md §10).  This script deliberately does NOT reuse
# probe/device/run_watch.sh: that one force-kills the process group and resets the board
# automatically on a stall, which §10 forbids.  Here:
#   - port/BOARD.lock present -> print it, exit 75 (or poll every 30 s for up to --wait minutes);
#   - `tt-smi -s` snapshot (timeout 60) must succeed and list a device, else "board anomaly", exit 2;
#   - the harness runs in its own session; on <limit_s>: gdb stacks, SIGINT, 60 s, SIGTERM, 60 s;
#     still alive -> STALLED mark appended to the lock (lock kept), exit 124.  Never SIGKILL,
#     never a board reset; a reset (tt-smi -r 0) is for the user to decide;
#   - harness rc != 0 -> reported, exit rc (no smoke test, no reset).
# Logs: port/stage1/logs/<name>.log, <name>_ttsmi.json, <name>_gdb_<ts>.txt, events.log.
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
R=$(cd "$HERE/../.." && pwd)
LOCK="$R/port/BOARD.lock"
LOGS="$HERE/logs"
TT_SMI="$HOME/.tenstorrent-venv/bin/tt-smi"
TTSMI_DEVICE_KEY=${STAGE1_TTSMI_DEVICE_KEY:-device_info}   # unverified in P-0: check against a real snapshot

usage() {
    echo "usage: $0 <name> <limit_s> [--wait MINUTES] -- <harness.py args>" >&2
    exit 64
}

[ $# -ge 3 ] || usage
name=$1
limit=$2
shift 2
case $name in ''|*/*|.*) echo "bad <name> '$name'" >&2; exit 64 ;; esac
case $limit in ''|*[!0-9]*) echo "bad <limit_s> '$limit'" >&2; exit 64 ;; esac
wait_min=0
while [ $# -gt 0 ] && [ "$1" != "--" ]; do
    case $1 in
        --wait) [ $# -ge 2 ] || usage; wait_min=$2; shift 2 ;;
        *) usage ;;
    esac
done
case $wait_min in ''|*[!0-9]*) echo "bad --wait '$wait_min'" >&2; exit 64 ;; esac
[ "${1:-}" = "--" ] || usage
shift

mkdir -p "$LOGS"
ev="$LOGS/events.log"
note() { echo "$(date '+%F %T') [$name] $*" | tee -a "$ev"; }

# ---- 1. board lock: someone else is using the board -> do not open it
if [ -e "$LOCK" ]; then
    echo "port/BOARD.lock exists:"
    cat "$LOCK"
    if [ "$wait_min" -eq 0 ]; then
        exit 75
    fi
    deadline=$(( $(date +%s) + wait_min * 60 ))
    while [ -e "$LOCK" ]; do
        if [ "$(date +%s)" -ge "$deadline" ]; then
            note "lock still present after ${wait_min} min; not starting"
            exit 75
        fi
        sleep 30
    done
fi

# ---- 3 (taken before 2, atomically, so nobody can start between the check and the snapshot)
lockline="owner=${STAGE1_OWNER:-user} pid=$$ start=$(date -Is) cmd=$*"
if ! ( set -o noclobber; printf '%s\n' "$lockline" > "$LOCK" ) 2>/dev/null; then
    echo "port/BOARD.lock appeared meanwhile:"
    cat "$LOCK" 2>/dev/null
    exit 75
fi
cleanup() {
    # remove the lock only if it is still ours and carries no STALLED mark
    if [ -f "$LOCK" ] && grep -q "pid=$$ " "$LOCK" && ! grep -q "STALLED" "$LOCK"; then
        rm -f "$LOCK"
    fi
}
trap cleanup EXIT
stop_requested=0
trap 'stop_requested=1' INT TERM
note "lock taken: $lockline"

# ---- 2. board state snapshot: any anomaly -> do not open the board, report to the user
snap="$LOGS/${name}_ttsmi.json"
timeout 60 "$TT_SMI" -s > "$snap" 2> "$LOGS/${name}_ttsmi.err"
smi_rc=$?
if [ "$smi_rc" -ne 0 ] || [ ! -s "$snap" ] || ! python3 - "$snap" "$TTSMI_DEVICE_KEY" <<'PYEOF'
import json, sys
path, key = sys.argv[1], sys.argv[2]
try:
    with open(path) as f:
        d = json.load(f)
except Exception as e:
    print(f"tt-smi -s output is not JSON: {e}")
    sys.exit(1)
if not isinstance(d, dict) or key not in d:
    print(f"tt-smi -s JSON has no '{key}' (top-level keys: {list(d) if isinstance(d, dict) else type(d)}); "
          "check the layout against a real snapshot, set STAGE1_TTSMI_DEVICE_KEY if it differs")
    sys.exit(1)
devs = d[key]
if not isinstance(devs, list) or len(devs) == 0:
    print(f"tt-smi -s lists no device under '{key}'")
    sys.exit(1)
print(f"tt-smi -s: {len(devs)} device(s) listed")
PYEOF
then
    note "tt-smi -s rc=$smi_rc (124 = timed out); snapshot $snap"
    note "board anomaly — not opening, report to user"
    exit 2
fi
note "tt-smi -s ok -> $snap"

# ---- 4. the harness, in its own session (watchdog below)
# shellcheck disable=SC1091
source "$HOME/tt-vggt/env.sh"
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES= STAGE1_LOCK_PID=$$
log="$LOGS/$name.log"
start=$(date +%s)
setsid python "$HERE/harness.py" "$@" > "$log" 2>&1 &
pid=$!
pgid=$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')
if [ -n "$pgid" ] && [ "$pgid" != "$pid" ]; then
    note "WARNING: harness pid $pid has pgid $pgid (expected its own session); signals go to group $pgid"
fi
pgid=${pgid:-$pid}
note "harness pid $pid (pgid $pgid), limit ${limit}s: $*"

alive() { kill -0 "$pid" 2>/dev/null; }
wait_gone() {   # wait up to $1 seconds for the harness to exit
    local t_end=$(( $(date +%s) + $1 ))
    while alive && [ "$(date +%s)" -lt "$t_end" ]; do sleep 2; done
    ! alive
}

reason=""
while alive; do
    if [ "$stop_requested" -ne 0 ]; then reason="stop requested (SIGINT/SIGTERM to the runner)"; break; fi
    if (( $(date +%s) - start > limit )); then reason="limit ${limit}s reached"; break; fi
    sleep 2
done

if [ -n "$reason" ]; then
    ts=$(date +%H%M%S)
    note "STOP: $reason; last log line: $(tail -n 1 "$log" | cut -c1-200)"
    g="$LOGS/${name}_gdb_${ts}.txt"
    for p in $(pgrep -s "$pgid"); do
        echo "===== pid $p: $(tr '\0' ' ' < /proc/"$p"/cmdline 2>/dev/null | cut -c1-200)" >> "$g"
        timeout 180 gdb -p "$p" -batch -ex "thread apply all bt" >> "$g" 2>&1
    done
    note "gdb stacks -> $g"
    kill -INT -- "-$pgid" 2>/dev/null
    note "SIGINT sent to group $pgid; waiting 60 s"
    if ! wait_gone 60; then
        kill -TERM -- "-$pgid" 2>/dev/null
        note "SIGTERM sent to group $pgid; waiting 60 s"
        wait_gone 60
    fi
    if alive; then
        echo "STALLED $(date -Is) pid=$pid reason=$reason" >> "$LOCK"
        note "process alive; board may be hung; no kill -9; reset (tt-smi -r 0) only with user approval"
        note "lock kept with a STALLED mark: $LOCK"
        exit 124
    fi
    wait "$pid" 2>/dev/null
    note "harness stopped after: $reason (log $log)"
    exit 124
fi

wait "$pid"
rc=$?
note "harness exit rc=$rc after $(( $(date +%s) - start ))s (log $log)"
if [ "$rc" -ne 0 ]; then
    note "harness failed (rc=$rc): see $log; no smoke test, no reset — report to user"
fi
exit "$rc"
