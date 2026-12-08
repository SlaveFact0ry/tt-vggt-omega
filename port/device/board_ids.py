"""Read the host name and the board / ASIC ids from ``tt-smi -s`` into a value list OUTSIDE the repository.

Start it ONLY as the watchdog's program (board lock, ``tt-smi -s`` pre-check, own session); run any other way
it refuses before running ``tt-smi``:

    port/device/board_run.sh ids_<YYYYmmdd_HHMMSS> 120 --logs <DIR> --owner <NAME> -- port/device/board_ids.py

Added 2026-12-08 (user instruction: re-read the id values from ``tt-smi -s``, keep them outside the
repository; the pre-commit hook reads that list and blocks board / ASIC ids).  Standard library only.

Guard: ``golden_driver.check_guarded`` (imported, unchanged: BOARD_LOCK_PID = our parent, the lock
``port/BOARD.lock`` held by it, no STALLED / ORPHANED mark), and a refusal when the watchdog's test-only
overrides ``BOARD_LOCK_FILE`` / ``BOARD_TT_SMI`` are set (as ``golden_driver`` refuses to open the device;
``board_run.sh`` refuses every other override unless these two are set).  The host tests call ``main()`` with
a fake lock and a fake ``tt-smi`` (keyword arguments, no command-line option or environment variable).

Run: ``timeout 60 ~/.tenstorrent-venv/bin/tt-smi -s`` (the binary of ``board_run.sh``'s ``REAL_TT_SMI``) with
stdout and stderr in a private temporary directory under ``${TMPDIR:-/tmp}`` (refused when that is inside a
work tree of this repository) as its working directory; the directory is removed in a ``finally``.  Every value
of the eight keys of ``redact_ttsmi.KEYS`` at any depth of the JSON (a string as written, stripped; an integer
in decimal; null, booleans and other types are not values) is collected, duplicates once.  Values that give no
search term (``redact_paths.searchable_terms``, the rule the check uses: every term shorter than 6 characters
or all zeros) are a failure: such a list would check no board id.

Stop signals (SIGINT, SIGTERM, SIGHUP; added after the review of 2026-12-08): handlers only note the signal; the
program stops at the next step boundary, removes the temporary directory and exits 128 + the signal number
without writing the list.  If ``tt-smi`` runs at that moment: ``timeout`` runs it in a process group of its own,
which the watchdog's group signals do not reach, so SIGTERM is sent to ``timeout``, which passes it on to tt-smi
and that group; then this program waits until ``timeout`` has ended, however long, and never sends SIGKILL
(``port/CONTEX.md`` section 10).  A tt-smi that does not end keeps this program alive, so ``board_run.sh`` marks
the lock STALLED and keeps it.  The same applies to the backstop timeout (60 + 30 s).

Value list: ``$TT_VGGT_OMEGA_BOARD_IDS`` if set, else ``${XDG_CONFIG_HOME:-~/.config}/tt-vggt-omega/
board_ids.json`` (``redact_paths.board_ids_path``); refused when the resolved path is inside any work tree of
this repository (``git worktree list``) or its directory exists with group / other permissions or another
owner.  A missing directory is created with mode 700; the file is written with mode 600 through a temporary
file in the same directory, read back with ``redact_paths.load_board_ids`` and moved into place with
``os.replace`` (a symbolic link to the list: its target is replaced): on any failure the previous list is left
as it was and no temporary file is left; on success the previous list is replaced, not merged.  JSON:
``{"schema": "board-ids/1", "read_at": "<UTC>", "values": {<key>: [<value>, ...] for all eight keys}}``.

Output: a value is NEVER printed (stdout ends up in a run log that may be committed).  stdout: the list's path
(home directory as ``~``) and, per key, the number of values and their lengths.  Error messages name a key
at most.  Exit codes: 0 written; 2 refused (not under the watchdog, test overrides, a path inside the
repository, bad directory, usage); 1 ``tt-smi -s`` failed or timed out, its output is not JSON, no board or ASIC
id value or no search term found, or the list could not be written; 128 + n stopped by signal n.
"""
import argparse
import datetime
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True          # the sibling imports below must not leave __pycache__ in the repository
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import golden_driver as gd  # noqa: E402  (check_guarded, unchanged; stdlib-only at import)
import redact_paths as rp  # noqa: E402  (the list's place, schema and reader; display() for messages)

R = gd.R
TT_SMI = os.path.join(os.path.expanduser("~"), ".tenstorrent-venv", "bin", "tt-smi")     # = board_run.sh REAL_TT_SMI
TT_SMI_TIMEOUT_S = 60
TEST_OVERRIDES = ("BOARD_LOCK_FILE", "BOARD_TT_SMI")          # as golden_driver.REFUSED_ENV
ID_KEYS = rp.ID_KEYS
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
POLL_S = 0.2
_stops = []                                                   # stop signals received during main()


class Refusal(Exception):
    """A reason not to run (exit 2)."""


class Failure(Exception):
    """tt-smi, its output or the write failed (exit 1)."""


class Stop(Exception):
    """A stop signal arrived (exit 128 + its number)."""


def _note_stop(signum, frame):
    _stops.append(signum)


def check_stop():
    if _stops:
        raise Stop(_stops[0])


def tt_smi_command(tt_smi):
    """The only command this program runs on the board: ``timeout 60 <tt-smi> -s``."""
    return ["timeout", str(TT_SMI_TIMEOUT_S), tt_smi, "-s"]


def _real(path):
    return os.path.realpath(path)


def work_trees(root=R):
    """Real paths of every work tree of the repository at ``root`` (``git worktree list --porcelain``)."""
    try:
        out = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain"], capture_output=True,
                             check=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        raise Refusal("cannot list the work trees of this repository (git worktree list failed)") from None
    trees = {_real(root)}
    for line in out.split(b"\n"):
        if line.startswith(b"worktree "):
            trees.add(_real(os.fsdecode(line[len(b"worktree "):])))
    return sorted(trees)


def inside_work_tree(path, root=R):
    """The work tree of this repository that ``path`` (resolved) lies in, or None."""
    p = _real(path)
    for t in work_trees(root):
        if p == t or p.startswith(t.rstrip(os.sep) + os.sep):
            return t
    return None


def check_list_place(path):
    """Refuse a list path inside the repository or in a directory others can enter or that is not ours."""
    if inside_work_tree(path) is not None:
        raise Refusal("the value list path {} is inside a work tree of this repository".format(rp.display(path)))
    d = os.path.dirname(_real(path))
    if os.path.lexists(d):
        st = os.stat(d)
        if not os.path.isdir(d) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise Refusal("the directory of the value list {} must be a directory of this user with mode 700 "
                          "(it has mode {:o})".format(rp.display(d), st.st_mode & 0o7777))


def raw_dir_parent():
    """${TMPDIR:-/tmp}, resolved; refused inside the repository (as board_run.sh, header item 16)."""
    parent = _real(os.environ.get("TMPDIR") or "/tmp")
    if inside_work_tree(parent) is not None:
        raise Refusal("TMPDIR {} is inside a work tree of this repository (the raw snapshot must stay outside "
                      "it)".format(rp.display(parent)))
    return parent


def parse_snapshot(text):
    """The snapshot object: the whole text as JSON, or (one fallback, as ttsmi_check.py) the part from the first
    line that starts with '{' after non-JSON lines."""
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        pass
    lines = text.splitlines(True)
    start = next((i for i, line in enumerate(lines) if line.startswith("{")), None)
    if start:
        try:
            return json.loads("".join(lines[start:]))
        except (ValueError, RecursionError):
            pass
    raise Failure("the tt-smi -s output is not JSON")


def _as_value(v):
    if isinstance(v, str):
        return v.strip() or None
    if isinstance(v, int) and not isinstance(v, bool):
        return str(v)
    return None


def collect(obj, found=None):
    """{key: [values]} for every key of ID_KEYS at any depth of ``obj``."""
    if found is None:
        found = {k: [] for k in ID_KEYS}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in found:
                s = _as_value(v)
                if s is not None and s not in found[k]:
                    found[k].append(s)
            collect(v, found)
    elif isinstance(obj, list):
        for v in obj:
            collect(v, found)
    return found


def end_child(proc):
    """Stop the running ``timeout ... tt-smi -s`` without SIGKILL: SIGTERM to ``timeout`` (it passes the signal on
    to tt-smi and to the process group it made its own), then wait until it has ended, however long; further stop
    signals are only noted.  While tt-smi runs, this program runs, so the watchdog never takes it for gone."""
    if proc.poll() is None:
        print("board_ids.py: stopping tt-smi -s: SIGTERM to timeout (pid {}), waiting for it to end".format(proc.pid),
              file=sys.stderr, flush=True)
        try:
            proc.send_signal(signal.SIGTERM)
        except OSError:
            pass
    proc.wait()


def run_tt_smi(tt_smi, raw):
    """``timeout 60 <tt_smi> -s`` with stdout / stderr in ``raw``; its exit code.  Stops it on a stop signal or at
    the backstop (60 + 30 s) through end_child."""
    try:
        with open(os.path.join(raw, "ttsmi.json"), "wb") as out, open(os.path.join(raw, "ttsmi.err"), "wb") as err:
            proc = subprocess.Popen(tt_smi_command(tt_smi), stdout=out, stderr=err, stdin=subprocess.DEVNULL, cwd=raw)
    except OSError as e:
        raise Failure("tt-smi -s could not be run ({})".format(type(e).__name__)) from None
    deadline = time.monotonic() + TT_SMI_TIMEOUT_S + 30
    while True:
        try:
            return proc.wait(timeout=POLL_S)
        except subprocess.TimeoutExpired:
            pass
        if _stops:
            end_child(proc)
            check_stop()
        if time.monotonic() > deadline:
            end_child(proc)
            raise Failure("timeout {} tt-smi -s did not end by itself".format(TT_SMI_TIMEOUT_S))


def read_snapshot(tt_smi, parent):
    """Run ``timeout 60 <tt_smi> -s`` in a private temporary directory under ``parent`` and return the values;
    the directory (raw output) is removed in every case, also on a stop signal."""
    try:
        raw = tempfile.mkdtemp(prefix="board_ids.", dir=parent)
    except OSError as e:
        raise Failure("the temporary directory could not be created ({})".format(type(e).__name__)) from None
    try:
        if inside_work_tree(raw) is not None:
            raise Refusal("the temporary directory is inside a work tree of this repository")
        check_stop()
        rc = run_tt_smi(tt_smi, raw)
        check_stop()
        if rc != 0:
            raise Failure("tt-smi -s exited with rc={} (124 = timed out after {} s)".format(rc, TT_SMI_TIMEOUT_S))
        with open(os.path.join(raw, "ttsmi.json"), "rb") as f:
            text = f.read().decode("utf-8", errors="replace")
        values = collect(parse_snapshot(text))
    finally:
        shutil.rmtree(raw, ignore_errors=True)
    if not any(values[k] for k in ID_KEYS if k != "Hostname"):
        raise Failure("no board or ASIC id value in the tt-smi -s output (keys: {})".format(", ".join(ID_KEYS[1:])))
    try:
        rp.searchable_terms(values)                 # the check's own rule: a list it can search with
    except ValueError as e:
        raise Failure("the tt-smi -s output gives {}".format(e)) from None
    return values


def write_list(path, values):
    """Write the list atomically (dir 700, file 600); the previous list stays as it was on any failure or stop
    signal.  A symbolic link to the list: the file it points to is replaced."""
    target = _real(path)
    d = os.path.dirname(target)
    if not os.path.isdir(d):
        os.makedirs(d, mode=0o700)
        os.chmod(d, 0o700)
    doc = {"schema": rp.BOARD_IDS_SCHEMA,
           "read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "values": {k: values[k] for k in ID_KEYS}}
    fd, tmp = tempfile.mkstemp(prefix=".board_ids.", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        rp.load_board_ids(tmp)                      # the check can read it
        check_stop()
        os.replace(tmp, target)
        tmp = None
    finally:
        if tmp is not None and os.path.lexists(tmp):
            os.unlink(tmp)


def main(argv=None, *, tt_smi=None, lock_path=None):
    """``tt_smi`` and ``lock_path``: host tests only (a fake tt-smi and a fake lock).  The stop-signal handlers are
    in place while it runs and the previous ones are put back when it returns."""
    ap = argparse.ArgumentParser(prog="board_ids.py", description=__doc__.split("\n\n")[0])
    ap.parse_args(argv)
    del _stops[:]
    previous = {s: signal.signal(s, _note_stop) for s in STOP_SIGNALS}
    try:
        return _main(tt_smi, lock_path)
    finally:
        for s, handler in previous.items():
            signal.signal(s, signal.SIG_DFL if handler is None else handler)


def _main(tt_smi, lock_path):
    try:
        bad = [k for k in TEST_OVERRIDES if os.environ.get(k)]
        if bad:
            raise Refusal("{} set: never run under board_run.sh's test-only overrides".format(bad))
        why = gd.check_guarded(lock_path)
        if why is not None:
            raise Refusal(why)
        path = rp.board_ids_path()
        check_list_place(path)
        parent = raw_dir_parent()
        check_stop()
        values = read_snapshot(TT_SMI if tt_smi is None else tt_smi, parent)
        try:
            write_list(path, values)
        except (OSError, ValueError) as e:
            raise Failure("the value list could not be written ({}); the previous one, if any, is unchanged"
                          .format(type(e).__name__)) from None
    except Refusal as e:
        print("board_ids.py: refused: {}".format(rp.display(str(e))), file=sys.stderr)
        return 2
    except Failure as e:
        print("board_ids.py: FAILED: {}; nothing written".format(rp.display(str(e))), file=sys.stderr)
        return 1
    except Stop as e:
        signum = e.args[0]
        print("board_ids.py: stopped by {}: the raw tt-smi output, if any, is removed; nothing written"
              .format(signal.Signals(signum).name), file=sys.stderr)
        return 128 + signum
    print("board ids: value list written: {} (values are never printed)".format(rp.display(path)))
    for k in ID_KEYS:
        vs = values[k]
        lengths = ", length(s) " + " ".join(str(len(v)) for v in vs) if vs else ""
        print("  {}: {} value(s){}".format(k, len(vs), lengths))
    return 0


if __name__ == "__main__":
    sys.exit(main())
