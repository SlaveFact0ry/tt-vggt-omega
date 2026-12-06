"""Fail-closed check of one ``tt-smi -s`` snapshot before a device session (P-2/P-3 design section 3 step 2).

    python3 port/device/ttsmi_check.py <stdout_file> <stderr_file> <tt-smi rc>

Called by ``port/device/board_run.sh`` with the system ``python3`` before the tt-metal environment
is sourced: standard library only, nothing imported from this repository.

Layout read from the installed tt_smi 5.3.1 source (not from a run): ``tt-smi -s`` prints the
``TTSMILog`` JSON ``{time, host_info, host_sw_vers, device_info: [{smbus_telem, board_info,
telemetry, firmwares, limits}]}`` (``tt_smi/log.py``; plain ``print`` when stdout is not a TTY,
``tt_smi/tt_smi.py``, ``backend.py`` ``print_logs_to_stdout``).  ``board_info`` is assigned as a
plain dict after the model is built, so ``dram_status`` (``get_dram_training_status()``, a bool)
is expected as JSON ``true``; the string forms ``"True"`` / ``"true"`` are accepted as well.

Exit 0 (ready to open the board) only if ALL of:
  - rc == 0 (124 = the 60 s timeout of board_run.sh) and stdout is not empty;
  - stdout is JSON.  One fallback: non-JSON lines followed by a line starting with ``{`` whose
    remainder parses -> accepted, the leading lines are printed, ``stdout_pure_json=false``;
  - the top level is an object holding the device key (``BOARD_TTSMI_DEVICE_KEY``, default
    ``device_info``) whose value is a list of exactly one device (one p150a expected);
  - ``device_info[0].board_info.board_type`` contains ``p150`` (case-insensitive);
  - ``device_info[0].board_info.dram_status`` is ``true`` / ``"True"`` / ``"true"``.
On success one summary line (the last line printed): board type, bus id, DRAM status, ASIC
temperature, AICLK, power, CM firmware, top-level keys, ``stdout_pure_json`` (recorded, not judged).
Any other outcome, including an unknown layout, an unreadable file or bad arguments, prints the
reason and what was received (first 4000 chars of stdout, first 2000 of stderr, the top-level
keys) and exits 1.
"""
import json
import os
import sys

DEFAULT_KEY = "device_info"
STDOUT_SHOW = 4000
STDERR_SHOW = 2000


def _read(path):
    """(text, error) -- never raises."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(), None
    except Exception as e:  # noqa: BLE001 -- every failure is reported, never raised
        return "", "{}: {}".format(type(e).__name__, e)


def failure_lines(reason, out_text, err_text, obj=None):
    """The refusal report: reason, top-level keys (if parsed) and what was received."""
    lines = ["tt-smi -s check FAILED: " + reason]
    if isinstance(obj, dict):
        lines.append("top-level keys: {}".format(sorted(obj)))
    elif obj is not None:
        lines.append("top-level type: {}".format(type(obj).__name__))
    lines.append("----- stdout ({} chars, first {}):".format(len(out_text), STDOUT_SHOW))
    lines.append(out_text[:STDOUT_SHOW])
    lines.append("----- stderr ({} chars, first {}):".format(len(err_text), STDERR_SHOW))
    lines.append(err_text[:STDERR_SHOW])
    lines.append("----- not opening the board (board anomaly or unknown snapshot layout)")
    return lines


def _parse(text):
    """(obj, pure_json, leading_lines, error)."""
    try:
        return json.loads(text), True, [], None
    except ValueError as e:
        first_error = "stdout is not JSON: {}".format(e)
    lines = text.splitlines(True)
    start = next((i for i, line in enumerate(lines) if line.startswith("{")), None)
    if start is None or start == 0:
        return None, False, [], first_error
    try:
        return json.loads("".join(lines[start:])), False, lines[:start], None
    except ValueError as e:
        return None, False, lines[:start], (
            "{}; the part from the first line starting with '{{' does not parse either: {}".format(first_error, e))


def _dram_ok(value):
    # `1 in (True, ...)` is True in Python: compare the bool by identity, the strings by value
    return value is True or (isinstance(value, str) and value in ("True", "true"))


def _get(d, *path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return "?"
        d = d[k]
    return d


def check(out_text, err_text, rc_text, key=DEFAULT_KEY):
    """Return (ok, lines to print).  Pure function (the tests call it directly as well)."""
    try:
        rc = int(str(rc_text).strip())
    except ValueError:
        return False, failure_lines("rc argument {!r} is not an integer".format(rc_text), out_text, err_text)
    if rc != 0:
        return False, failure_lines("tt-smi -s rc={}{}".format(rc, " (timed out)" if rc == 124 else ""),
                                    out_text, err_text)
    if not out_text.strip():
        return False, failure_lines("tt-smi -s printed nothing on stdout", out_text, err_text)
    obj, pure, leading, err = _parse(out_text)
    if err is not None:
        return False, failure_lines(err, out_text, err_text)

    def fail(reason):
        return False, failure_lines(reason, out_text, err_text, obj)

    if not isinstance(obj, dict):
        return fail("top level is {}, not an object".format(type(obj).__name__))
    if key not in obj:
        return fail("no '{}' key at the top level (change BOARD_TTSMI_DEVICE_KEY only after reading a real "
                    "snapshot)".format(key))
    devs = obj[key]
    if not isinstance(devs, list):
        return fail("'{}' is {}, not a list".format(key, type(devs).__name__))
    if len(devs) != 1:
        return fail("'{}' lists {} device(s); exactly one p150a is expected".format(key, len(devs)))
    dev = devs[0]
    if not isinstance(dev, dict) or not isinstance(dev.get("board_info"), dict):
        return fail("{}[0].board_info is missing or not an object".format(key))
    bi = dev["board_info"]
    board_type = bi.get("board_type")
    if not isinstance(board_type, str) or "p150" not in board_type.lower():
        return fail("{}[0].board_info.board_type is {!r}, expected a p150 board".format(key, board_type))
    if "dram_status" not in bi or not _dram_ok(bi["dram_status"]):
        return fail("{}[0].board_info.dram_status is {!r}, expected true (DRAM trained)".format(
            key, bi.get("dram_status", "<missing>")))
    lines = []
    if not pure:
        lines.append("tt-smi -s: {} non-JSON line(s) before the JSON (accepted, stdout_pure_json=false):".format(
            len(leading)))
        lines.extend("  | " + line.rstrip("\n") for line in leading)
    lines.append(
        "tt-smi -s ok: board_type={} bus_id={} dram_status={!r} asic_temperature={} aiclk={} power={} cm_fw={} "
        "top_level_keys={} stdout_pure_json={} stderr_chars={}".format(
            board_type, bi.get("bus_id", "?"), bi["dram_status"], _get(dev, "telemetry", "asic_temperature"),
            _get(dev, "telemetry", "aiclk"), _get(dev, "telemetry", "power"), _get(dev, "firmwares", "cm_fw"),
            sorted(obj), "true" if pure else "false", len(err_text)))
    return True, lines


def main(argv):
    if len(argv) != 4:
        print("\n".join(failure_lines(
            "usage: ttsmi_check.py <stdout_file> <stderr_file> <tt-smi rc> (got {} argument(s))".format(len(argv) - 1),
            "", "")))
        return 1
    out_text, out_err = _read(argv[1])
    err_text, err_err = _read(argv[2])
    for path, problem in ((argv[1], out_err), (argv[2], err_err)):
        if problem is not None:
            print("\n".join(failure_lines("cannot read {}: {}".format(path, problem), out_text, err_text)))
            return 1
    ok, lines = check(out_text, err_text, argv[3], os.environ.get("BOARD_TTSMI_DEVICE_KEY") or DEFAULT_KEY)
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
