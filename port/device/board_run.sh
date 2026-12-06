#!/usr/bin/env bash
# Generic device-run watchdog: board lock + `tt-smi -s` pre-check + watchdog around one Python program.
#
#   port/device/board_run.sh <name> <limit_s> [--wait MINUTES] --logs DIR [--owner NAME] -- <script.py> [args...]
#
# Derived from the standalone port/stage1/run_stage1.sh at commit 50f10d4.  Since 2026-12-06 (user
# decision 1, port/LOG.md 22:27) run_stage1.sh is a thin wrapper that execs this script for P-1; the
# standalone version stays in git history (be3a4e5).  Same safety rules (port/CONTEX.md section 10),
# same lock-line format, same stop sequence, same exit codes.  Behavioural differences from the
# standalone run_stage1.sh @50f10d4:
#   1. Generic program: runs `python <script.py> [args...]` (any script; path relative to the
#      repo root or absolute) instead of the fixed port/stage1/harness.py.
#   2. New options: --logs DIR (required; relative to the repo root; exit 64 if it cannot be created)
#      instead of the fixed port/stage1/logs; --owner NAME (default `user`; letters, digits, _ . -
#      only, so the lock line stays one parsable line) instead of the STAGE1_OWNER variable.  The
#      lock line's cmd= now starts with the program path (run_stage1.sh: the harness arguments only).
#   3. All relative paths resolve against the repo root R (computed from this script's location)
#      and the program runs with `cd $R`.
#   4. Stricter pre-check: the snapshot is judged by port/device/ttsmi_check.py (exactly one device,
#      p150 board type, DRAM trained, one non-JSON-prefix fallback, prints what it received when it
#      refuses) instead of the inline heredoc (any non-empty device list).  The checker output is
#      kept in <name>_ttsmi_check.txt and its summary line goes to events.log.  Device key:
#      BOARD_TTSMI_DEVICE_KEY (was STAGE1_TTSMI_DEVICE_KEY).
#   5. Stop-time compile evidence BEFORE the gdb stacks: `ps -o pid,ppid,stat,etimes,times,comm -g
#      <pgid>` (numeric list = session id) and the number of tt-metal kernel-cache files written in
#      the last 2 min -> <name>_stop_<ts>.txt; a one-line summary plus the last 5 log lines go to
#      events.log.
#   6. Exported to the program: BOARD_LOCK_PID (= $$ = pid= in the lock line), STAGE1_LOCK_PID (same
#      value, harmless here), BOARD_RUN_NAME, BOARD_LOGS (absolute), besides PYTHONDONTWRITEBYTECODE=1
#      and CUDA_VISIBLE_DEVICES= as before.
#   7. A stop request (SIGINT/SIGTERM/SIGHUP to this runner) that arrives before the program starts
#      ends the run with exit 124 without starting the program (run_stage1.sh would start it, then stop it).
#   8. Refuses (exit 64) an existing <logs>/<name>.log, so a rerun never overwrites earlier evidence.
#   9. After a stop, the program's own exit code is recorded in events.log (the runner still exits 124).
#  10. Test-only overrides (host tests; never set them for a board run):
#        BOARD_LOCK_FILE         lock path instead of port/BOARD.lock
#        BOARD_TT_SMI            snapshot command instead of ~/.tenstorrent-venv/bin/tt-smi
#        BOARD_TEST_STOP_WAIT_S  wait after SIGINT and after SIGTERM (default 60)
#        BOARD_TEST_LOCK_POLL_S  --wait polling interval (default 30)
#        BOARD_TEST_NO_SETSID=1  start the program WITHOUT setsid (it shares the runner's group and
#                                session), to exercise the pid-only fallback of 13
#      BOARD_LOCK_FILE and BOARD_TT_SMI must be set together, and every override is refused (exit 64)
#      unless BOARD_LOCK_FILE resolves to a path other than port/BOARD.lock; then the real lock is not
#      taken and the real tt-smi is not run.  port/device/golden_driver.py refuses to open the
#      device when BOARD_LOCK_FILE or BOARD_TT_SMI is set; harness.py refuses because the real lock
#      is not held by its STAGE1_LOCK_PID.
#  11. SIGHUP (e.g. the terminal or ssh session went away) is a stop request like SIGINT/SIGTERM: it
#      runs the normal stop sequence, so the lock is released only once the program is gone and is
#      kept with a STALLED mark otherwise.  The standalone run_stage1.sh did not trap HUP: there bash ran
#      the EXIT trap and removed the lock while the program (own session) kept running (P-2 tools review).
#  12. The EXIT trap (every exit, including a death by an untrapped signal such as SIGUSR1 or SIGPIPE)
#      removes the lock only if nothing of the program is left: the program pid and, when it has its
#      own session, every process of its group.  Otherwise it appends `ORPHANED <ts> pid=<program>
#      runner=<pid> ...` and keeps the lock (any lock with a mark keeps every runner out: exit 75).
#  13. Process-group safety: group signals, `ps -g`, `pgrep -s` and gdb use the program's group only if
#      the program is its own group and session leader (pgid == sid == program pid, polled for up to
#      2 s after the start) and that group/session differs from the runner's own; otherwise
#      everything goes to the program pid only (leftover children of the program are then not
#      tracked) and events.log says so (a WARNING; only a plain note when the program had already exited
#      before its session could be read).  Group 0, group 1 and pid 1 are never signalled.  Job control
#      (set -m, bash -i) is refused at start (exit 64): only with it is an asynchronous command a group
#      leader, so that setsid(1) forks and $! is not the program at all.
#  14. events.log is written before stdout, and the stdout copy is written from a subshell: a closed
#      stdout (hang-up) cannot kill the runner or lose an events.log line.
#  15. The program starts with the default SIGINT disposition (`setsid env --default-signal=INT python
#      ...`; exit 64 at start if env(1) lacks the option).  bash gives an asynchronous command of a
#      non-interactive shell SIGINT = SIG_IGN and Python keeps an inherited SIG_IGN, so under the
#      standalone run_stage1.sh's `setsid python ... &` the stop sequence's SIGINT was ignored by the
#      program (measured: signal.getsignal(SIGINT) == 1) and only the SIGTERM, without clean-up, ended it.
#  16. The snapshot is never stored raw (user decision 4, 2026-12-06, port/LOG.md 22:27): `tt-smi -s`
#      writes into a private temp dir outside the repo (mktemp -d under ${TMPDIR:-/tmp}; refused when
#      that is inside the repo), ttsmi_check.py judges the RAW snapshot there, port/device/redact_ttsmi.py
#      replaces the host name and the board/ASIC ids in the snapshot, its stderr and the checker output,
#      and only these redacted files are copied to the logs; stdout and events.log are fed from the
#      copies.  The temp dir is removed right after (and by the EXIT trap).  If the temp dir, the
#      redaction (its own self-check included) or the copy fails, nothing of the snapshot is kept and
#      the run ends with exit 2 before the program starts.
#  17. The home directory is replaced by ~ in this run's files (user instruction 2026-12-06: hide the host
#      name, which equals the account name in /home/<account>/...): once the program is gone and the lock
#      has been released on the normal path -- never on a STALLED or ORPHANED exit, never before the lock is
#      released -- port/device/redact_paths.py rewrites <name>*, events.log and any other file of the logs
#      dir modified during the run, best-effort: a failure is noted in events.log and on stdout and does not
#      change the exit code.  The note it writes names no path.  stdout lines printed before this step
#      still show the home directory.
#
# Unchanged: port/BOARD.lock present -> print it, exit 75 (or poll for up to --wait minutes; never
# removed when it is not ours); the lock is taken atomically (noclobber) BEFORE the snapshot; snapshot
# `timeout 60 tt-smi -s` failing the check -> "board anomaly", exit 2, the board is not opened; the
# program runs in its own session (setsid); on <limit_s> or a stop request: evidence, gdb stacks,
# SIGINT to the process group, 60 s, SIGTERM, 60 s; still alive -> STALLED mark appended to the lock
# (lock kept), exit 124.  Never SIGKILL, never a board reset; a reset (tt-smi -r 0) is for the user to
# decide.  The lock is removed on exit only if it is still ours and carries no STALLED (or ORPHANED) mark.
# Exit codes: program rc passed through; 2 board not opened (board anomaly, or the snapshot could not
# be stored redacted, 16); 64 usage; 75 lock busy; 124 stopped; 128+n when the runner itself dies by an
# untrapped signal n (lock then kept with ORPHANED if needed).
# Logs (in --logs DIR): <name>.log, <name>_ttsmi.json, <name>_ttsmi.err, <name>_ttsmi_check.txt (these
# three redacted, 16), <name>_stop_<ts>.txt, <name>_gdb_<ts>.txt, events.log (home directory -> ~, 17).
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
R=$(cd "$HERE/../.." && pwd)
REAL_LOCK="$R/port/BOARD.lock"
REAL_TT_SMI="$HOME/.tenstorrent-venv/bin/tt-smi"
CHECKER="$HERE/ttsmi_check.py"
REDACTOR="$HERE/redact_ttsmi.py"
REDACT_PATHS="$HERE/redact_paths.py"
KERNEL_CACHE="$HOME/.cache/tt-metal-cache"

usage() {
    echo "usage: $0 <name> <limit_s> [--wait MINUTES] --logs DIR [--owner NAME] -- <script.py> [args...]" >&2
    exit 64
}

# ---- test-only overrides: refused unless the lock points away from port/BOARD.lock
LOCK=${BOARD_LOCK_FILE:-$REAL_LOCK}
TT_SMI=${BOARD_TT_SMI:-$REAL_TT_SMI}
STOP_WAIT=${BOARD_TEST_STOP_WAIT_S:-60}
LOCK_POLL=${BOARD_TEST_LOCK_POLL_S:-30}
NO_SETSID=${BOARD_TEST_NO_SETSID:-}
test_mode=0
if [ -n "${BOARD_LOCK_FILE:-}" ] || [ -n "${BOARD_TT_SMI:-}" ] || [ -n "${BOARD_TEST_STOP_WAIT_S:-}" ] \
        || [ -n "${BOARD_TEST_LOCK_POLL_S:-}" ] || [ -n "$NO_SETSID" ]; then
    if [ -z "${BOARD_LOCK_FILE:-}" ] || [ -z "${BOARD_TT_SMI:-}" ] \
            || [ "$(realpath -m -- "$LOCK")" = "$(realpath -m -- "$REAL_LOCK")" ]; then
        echo "refusing: the test-only overrides need BOARD_LOCK_FILE (a path other than $REAL_LOCK) and" \
             "BOARD_TT_SMI set together" >&2
        exit 64
    fi
    test_mode=1
fi
case $STOP_WAIT in ''|*[!0-9]*) echo "bad BOARD_TEST_STOP_WAIT_S '$STOP_WAIT'" >&2; exit 64 ;; esac
case $LOCK_POLL in ''|*[!0-9]*|0) echo "bad BOARD_TEST_LOCK_POLL_S '$LOCK_POLL'" >&2; exit 64 ;; esac
case $NO_SETSID in ''|1) ;; *) echo "bad BOARD_TEST_NO_SETSID '$NO_SETSID' (1 or unset)" >&2; exit 64 ;; esac
case $- in
    *m*) echo "refusing: job control is on (set -m / bash -i): setsid would fork and \$! would not be the program (13)" >&2
         exit 64 ;;
esac
if ! env --default-signal=INT true 2>/dev/null; then
    echo "refusing: this env(1) has no --default-signal (coreutils >= 8.31 needed, see 15)" >&2
    exit 64
fi

# ---- arguments
[ $# -ge 3 ] || usage
name=$1
limit=$2
shift 2
case $name in ''|*/*|.*) echo "bad <name> '$name'" >&2; exit 64 ;; esac
case $limit in ''|*[!0-9]*) echo "bad <limit_s> '$limit'" >&2; exit 64 ;; esac
wait_min=0
logs_arg=""
owner=user
while [ $# -gt 0 ] && [ "$1" != "--" ]; do
    case $1 in
        --wait) [ $# -ge 2 ] || usage; wait_min=$2; shift 2 ;;
        --logs) [ $# -ge 2 ] || usage; logs_arg=$2; shift 2 ;;
        --owner) [ $# -ge 2 ] || usage; owner=$2; shift 2 ;;
        *) usage ;;
    esac
done
case $wait_min in ''|*[!0-9]*) echo "bad --wait '$wait_min'" >&2; exit 64 ;; esac
case $owner in ''|*[!A-Za-z0-9_.-]*) echo "bad --owner '$owner' (letters, digits, _ . - only)" >&2; exit 64 ;; esac
[ -n "$logs_arg" ] || { echo "--logs DIR is required" >&2; usage; }
[ "${1:-}" = "--" ] || usage
shift
[ $# -ge 1 ] || usage
prog=$1
shift
case $logs_arg in /*) LOGS=$logs_arg ;; *) LOGS="$R/$logs_arg" ;; esac
case $prog in /*) prog_path=$prog ;; *) prog_path="$R/$prog" ;; esac
[ -f "$prog_path" ] || { echo "program '$prog' not found (looked at $prog_path)" >&2; exit 64; }

mkdir -p "$LOGS" || exit 64
LOGS=$(cd "$LOGS" && pwd)
log="$LOGS/$name.log"
if [ -e "$log" ]; then
    echo "$log exists: choose a new <name> (earlier evidence is never overwritten)" >&2
    exit 64
fi
ev="$LOGS/events.log"
note() {
    local line
    line="$(date '+%F %T') [$name] $*"
    printf '%s\n' "$line" >> "$ev"
    ( printf '%s\n' "$line" ) 2>/dev/null   # a closed stdout (hang-up) kills this subshell, not the runner
}
if [ "$test_mode" -eq 1 ]; then
    note "TEST MODE: lock $LOCK, snapshot command $TT_SMI, stop waits ${STOP_WAIT}s${NO_SETSID:+, program started WITHOUT setsid} -- port/BOARD.lock is NOT taken"
fi

# ---- 1. board lock: someone else is using the board -> do not open it
if [ -e "$LOCK" ]; then
    echo "$LOCK exists:"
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
        sleep "$LOCK_POLL"
    done
fi

# ---- 3 (taken before 2, atomically, so nobody can start between the check and the snapshot)
lockline="owner=$owner pid=$$ start=$(date -Is) cmd=$prog $*"
if ! ( set -o noclobber; printf '%s\n' "$lockline" > "$LOCK" ) 2>/dev/null; then
    echo "$LOCK appeared meanwhile:"
    cat "$LOCK" 2>/dev/null
    exit 75
fi
pid=""          # the program (set once it is started)
pgid=""        # its process group = session, only when group_ok=1 (13)
group_ok=0
raw=""         # temp dir of the raw snapshot outside the repo, while it exists (16)
run_t0=$(( $(date +%s) - 1 ))   # files of the logs dir modified after this belong to this run (17)
proc_alive() {   # pid $1 exists and is not a zombie
    local st
    st=$(ps -o stat= -p "$1" 2>/dev/null) || return 1
    case $st in ''|Z*) return 1 ;; esac
    return 0
}
program_left() {   # the program, or (own session) any process of its group, is still running
    local p
    [ -n "$pid" ] || return 1
    proc_alive "$pid" && return 0
    if [ "$group_ok" -eq 1 ]; then
        for p in $(pgrep -g "$pgid" 2>/dev/null); do
            proc_alive "$p" && return 0
        done
    fi
    return 1
}
cleanup() {
    # runs on EVERY exit of the runner (also a death by an untrapped signal): the raw snapshot goes (16);
    # the lock is removed only if it is still ours, carries no mark, and nothing of the program is left running
    if [ -n "$raw" ] && [ -d "$raw" ]; then rm -rf -- "$raw"; fi
    [ -f "$LOCK" ] && grep -q "pid=$$ " "$LOCK" || return 0
    grep -qE "STALLED|ORPHANED" "$LOCK" && return 0
    if program_left; then
        echo "ORPHANED $(date -Is) pid=$pid runner=$$ the runner exited while the program was still running" >> "$LOCK"
        note "runner exiting while the program (pid $pid) still runs: lock kept with an ORPHANED mark: $LOCK"
        return 0
    fi
    rm -f "$LOCK"
    redact_home_paths   # 17: only here, i.e. after the lock was released on the normal path
}
redact_home_paths() {
    # 17: best-effort; never changes the exit code.  This run's files: <name>*, events.log and any other file
    # of the logs dir modified during the run (e.g. the stage-1 harness's <tag>_<stage>_<impl>.json)
    local f files=() out rc t='~'
    while IFS= read -r -d '' f; do files+=("$f"); done < <(find "$LOGS" -maxdepth 1 -type f \( -name "$name*" \
        -o -name events.log -o -newermt "@$run_t0" \) ! -name '.*' -print0 2>/dev/null)
    [ "${#files[@]}" -gt 0 ] || return 0
    out=$(timeout 120 python3 "$REDACT_PATHS" "${files[@]}" 2>&1)
    rc=$?
    if [ "$rc" -eq 0 ]; then
        note "home directory replaced by ~ in this run's files (port/device/redact_paths.py): $(printf '%s\n' "$out" \
            | grep -c ' replaced$') of ${#files[@]} file(s) rewritten"
    else
        out=$(printf '%s' "$out" | tr '\n' ' ' | cut -c1-300)
        note "WARNING: home-directory redaction of this run's files failed (rc=$rc; exit code unchanged): ${out//"$HOME"/$t}"
    fi
}
trap cleanup EXIT
stop_requested=0
trap 'stop_requested=1' INT TERM HUP
note "lock taken: $lockline"

# ---- 2. board state snapshot, judged RAW by ttsmi_check.py outside the repo; only redacted copies are
# kept (16): any anomaly, or a snapshot that cannot be stored redacted -> do not open the board
snap="$LOGS/${name}_ttsmi.json"
snap_err="$LOGS/${name}_ttsmi.err"
chk="$LOGS/${name}_ttsmi_check.txt"
refuse_snapshot() {   # nothing of the raw snapshot is kept (the EXIT trap removes the temp dir)
    note "snapshot not stored: $*; not opening the board -- report to user"
    exit 2
}
tmp_parent=$(realpath -m -- "${TMPDIR:-/tmp}")
case $tmp_parent/ in
    "$(realpath -m -- "$R")"/*) refuse_snapshot "TMPDIR $tmp_parent is inside the repo (the raw snapshot must stay outside it)" ;;
esac
raw=$(mktemp -d "$tmp_parent/board_run_ttsmi.XXXXXXXX") || { raw=""; refuse_snapshot "mktemp -d in $tmp_parent failed"; }
timeout 60 "$TT_SMI" -s > "$raw/ttsmi.json" 2> "$raw/ttsmi.err"
smi_rc=$?
python3 "$CHECKER" "$raw/ttsmi.json" "$raw/ttsmi.err" "$smi_rc" > "$raw/check.txt" 2>&1
chk_rc=$?
red_out=$(cd "$raw" && python3 "$REDACTOR" ttsmi.json ttsmi.err check.txt 2>&1) \
    || refuse_snapshot "redaction failed (tt-smi -s rc=$smi_rc, check rc=$chk_rc): $(printf '%s' "$red_out" | tr '\n' ' ' | cut -c1-400)"
{ cp -- "$raw/ttsmi.json" "$snap" && cp -- "$raw/ttsmi.err" "$snap_err" && cp -- "$raw/check.txt" "$chk"; } \
    || refuse_snapshot "copying the redacted snapshot files to $LOGS failed"
rm -rf -- "$raw"
raw=""
note "snapshot files stored with the identifier fields redacted ($(printf '%s' "$red_out" | tr '\n' ' ' | cut -c1-200))"
if [ "$chk_rc" -ne 0 ]; then
    cat "$chk"
    note "tt-smi -s rc=$smi_rc (124 = timed out); check refused: $(head -n 1 "$chk" | cut -c1-300)"
    note "board anomaly -- not opening, report to user (snapshot $snap, check $chk)"
    exit 2
fi
note "$(tail -n 1 "$chk" | cut -c1-400)"

if [ "$stop_requested" -ne 0 ]; then
    note "stop requested (SIGINT/SIGTERM/SIGHUP to the runner) before the program started; not starting it"
    exit 124
fi

# ---- 4. the program, in its own session (watchdog below)
cd "$R" || exit 64
# shellcheck disable=SC1091
source "$HOME/tt-vggt/env.sh"
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES= BOARD_LOCK_PID=$$ STAGE1_LOCK_PID=$$ \
    BOARD_RUN_NAME="$name" BOARD_LOGS="$LOGS"
start=$(date +%s)
# 15. `env --default-signal=INT`: bash starts an asynchronous command of a non-interactive shell with
# SIGINT ignored, and Python keeps an inherited SIG_IGN, so without it the stop sequence's SIGINT
# (KeyboardInterrupt -> clean close_device) would never reach the program.
if [ -n "$NO_SETSID" ]; then
    env --default-signal=INT python "$prog_path" "$@" > "$log" 2>&1 &   # test mode only (10): runner's group
else
    setsid env --default-signal=INT python "$prog_path" "$@" > "$log" 2>&1 &
fi
pid=$!

# ---- 13. which group may be signalled: the program's own session, never the runner's (nor 0 / 1)
my_pgid=$(ps -o pgid= -p $$ 2>/dev/null | tr -d ' ')
my_sid=$(ps -o sid= -p $$ 2>/dev/null | tr -d ' ')
cpgid=""
csid=""
for _ in 1 2 3 4 5 6 7 8 9 10; do        # setsid() runs in the child after the fork: poll up to 2 s
    read -r cpgid csid < <(ps -o pgid=,sid= -p "$pid" 2>/dev/null) || { cpgid=""; csid=""; }
    if [ -z "$cpgid" ] || [ "$csid" = "$pid" ] || [ -n "$NO_SETSID" ]; then break; fi
    sleep 0.2
done
if [ -n "$cpgid" ] && [ "$cpgid" = "$pid" ] && [ "$csid" = "$pid" ] && [ "$pid" -gt 1 ] \
        && [ "$cpgid" != "$my_pgid" ] && [ "$csid" != "$my_sid" ]; then
    group_ok=1
    pgid=$pid
    target="group $pgid"
else
    group_ok=0
    pgid=""
    target="pid $pid"
    if ! proc_alive "$pid"; then          # gone (ps finds nothing) or a zombie: nothing to say about its session
        note "program pid $pid already exited before its session could be read"
    else
        note "WARNING: program pid $pid has pgid '${cpgid:-?}' sid '${csid:-?}' (runner pgid '${my_pgid:-?}' sid" \
             "'${my_sid:-?}'): not its own session; signals, ps and gdb go to pid $pid only (children of the" \
             "program are not tracked)"
    fi
fi
note "program pid $pid ($target), limit ${limit}s: $prog $*"

alive() { kill -0 "$pid" 2>/dev/null; }
sig_program() {   # $1 = INT or TERM, to the program's own group (group_ok) or to its pid only
    local dest
    if [ "$group_ok" -eq 1 ] && [ "$pgid" -gt 1 ]; then
        dest="-$pgid"
    elif [ "$pid" -gt 1 ]; then
        dest="$pid"
    else
        return 1
    fi
    case $1 in
        INT) kill -INT -- "$dest" 2>/dev/null ;;
        TERM) kill -TERM -- "$dest" 2>/dev/null ;;
        *) return 1 ;;
    esac
}
wait_gone() {   # wait up to $1 seconds for the program to exit
    local t_end=$(( $(date +%s) + $1 ))
    while alive && [ "$(date +%s)" -lt "$t_end" ]; do sleep 2; done
    ! alive
}

reason=""
while alive; do
    if [ "$stop_requested" -ne 0 ]; then reason="stop requested (SIGINT/SIGTERM/SIGHUP to the runner)"; break; fi
    if (( $(date +%s) - start > limit )); then reason="limit ${limit}s reached"; break; fi
    sleep 2
done

if [ -n "$reason" ]; then
    ts=$(date +%H%M%S)
    note "STOP: $reason; last log line: $(tail -n 1 "$log" | cut -c1-200)"
    # evidence BEFORE gdb: processes of the session (compilers?) and kernel-cache writes in the last 2 min
    stopf="$LOGS/${name}_stop_${ts}.txt"
    n_cache=$(timeout 60 find "$KERNEL_CACHE" -type f -mmin -2 2>/dev/null | wc -l)
    if [ "$group_ok" -eq 1 ]; then
        ps_sel=(-g "$pgid")                # numeric list = session id
        gdb_pids=$(pgrep -s "$pgid")
    else
        ps_sel=(-p "$pid")
        gdb_pids=$pid
    fi
    {
        echo "== $(date -Is) stop: $reason (pid $pid, signals to $target, elapsed $(( $(date +%s) - start ))s)"
        echo "== ps -o pid,ppid,stat,etimes,times,comm ${ps_sel[*]}"
        ps -o pid,ppid,stat,etimes,times,comm "${ps_sel[@]}"
        echo "== files in $KERNEL_CACHE modified in the last 2 min: $n_cache"
        echo "== last 20 log lines of $log"
        tail -n 20 "$log"
    } > "$stopf" 2>&1
    procs=$(ps -o comm= "${ps_sel[@]}" 2>/dev/null | sort | uniq -c | awk '{printf "%s%s:%s", sep, $2, $1; sep=" "}')
    note "stop evidence -> $stopf: kernel-cache files written <2 min: $n_cache; session processes: ${procs:-none}"
    tail -n 5 "$log" | cut -c1-300 | sed 's/^/    | /' >> "$ev"
    g="$LOGS/${name}_gdb_${ts}.txt"
    for p in $gdb_pids; do
        echo "===== pid $p: $(tr '\0' ' ' < /proc/"$p"/cmdline 2>/dev/null | cut -c1-200)" >> "$g"
        timeout 180 gdb -p "$p" -batch -ex "thread apply all bt" >> "$g" 2>&1
    done
    note "gdb stacks -> $g"
    sig_program INT
    note "SIGINT sent to $target; waiting ${STOP_WAIT} s"
    if ! wait_gone "$STOP_WAIT"; then
        sig_program TERM
        note "SIGTERM sent to $target; waiting ${STOP_WAIT} s"
        wait_gone "$STOP_WAIT"
    fi
    if alive; then
        echo "STALLED $(date -Is) pid=$pid reason=$reason" >> "$LOCK"
        note "program alive; board may be hung; no kill -9; reset (tt-smi -r 0) only with user approval"
        note "lock kept with a STALLED mark: $LOCK"
        exit 124
    fi
    wait "$pid" 2>/dev/null
    prc=$?
    note "program stopped after: $reason (program rc=$prc; log $log)"
    exit 124
fi

wait "$pid"
rc=$?
note "program exit rc=$rc after $(( $(date +%s) - start ))s (log $log)"
if [ "$rc" -ne 0 ]; then
    note "program failed (rc=$rc): see $log; no smoke test, no reset -- report to user"
fi
exit "$rc"
