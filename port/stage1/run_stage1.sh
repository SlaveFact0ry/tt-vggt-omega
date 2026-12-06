#!/usr/bin/env bash
# Stage-1 (P-1) device runner: a thin wrapper that execs the shared watchdog port/device/board_run.sh
# around port/stage1/harness.py.
#
#   port/stage1/run_stage1.sh <name> <limit_s> [--wait MINUTES] -- <harness.py args>
#
# Since 2026-12-06 (user decision 1, port/LOG.md 22:27): the standalone version (own watchdog; in git
# history, commit be3a4e5) could end at the time limit without close_device (SIGINT never reached the
# harness), lost the lock on a hang-up and could signal the wrong process group.  This file has no
# watchdog logic of its own: board lock, `tt-smi -s` check, redacted snapshot, separate session, limit
# and stop sequence, STALLED / ORPHANED marks and exit codes are those of board_run.sh (see its header).
# What the wrapper sets for stage 1:
#   - logs in port/stage1/logs (board_run.sh --logs);
#   - lock owner ${STAGE1_OWNER:-user} (board_run.sh --owner: letters, digits, _ . - only);
#   - STAGE1_TTSMI_DEVICE_KEY, when set, is passed on as BOARD_TTSMI_DEVICE_KEY (ttsmi_check.py);
#   - the program port/stage1/harness.py, which refuses to open the device unless port/BOARD.lock
#     is held by its STAGE1_LOCK_PID (board_run.sh exports it; exec keeps this script's pid).
# Only `--wait MINUTES` is accepted before `--` (anything else: usage, exit 64), as before.
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
R=$(cd "$HERE/../.." && pwd)

usage() {
    echo "usage: $0 <name> <limit_s> [--wait MINUTES] -- <harness.py args>" >&2
    exit 64
}

[ $# -ge 3 ] || usage
name=$1
limit=$2
shift 2
wait_opt=()
while [ $# -gt 0 ] && [ "$1" != "--" ]; do
    case $1 in
        --wait) [ $# -ge 2 ] || usage; wait_opt=(--wait "$2"); shift 2 ;;
        *) usage ;;
    esac
done
[ "${1:-}" = "--" ] || usage
shift

if [ -n "${STAGE1_TTSMI_DEVICE_KEY:-}" ]; then
    export BOARD_TTSMI_DEVICE_KEY="$STAGE1_TTSMI_DEVICE_KEY"
fi
# relative paths resolve against the repo root R (board_run.sh); the lock line reads cmd=port/stage1/harness.py ...
exec "$R/port/device/board_run.sh" "$name" "$limit" "${wait_opt[@]}" --logs port/stage1/logs \
    --owner "${STAGE1_OWNER:-user}" -- port/stage1/harness.py "$@"
