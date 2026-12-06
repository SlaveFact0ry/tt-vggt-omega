"""Redact the host and board identifiers in ``tt-smi -s`` snapshot text, in place.

    python3 port/device/redact_ttsmi.py FILE [FILE ...]

Added 2026-12-06 (user decision 4, ``port/LOG.md`` 22:27): ``tt-smi -s`` snapshots carry the host name
and the board / ASIC ids, and these must not reach a file under the repository again.
``port/device/board_run.sh`` judges the RAW snapshot with ``ttsmi_check.py`` in a temporary directory
outside the repository, runs this on the snapshot, its stderr and the checker output there, and copies
only the redacted files into the logs directory.  Standard library only (system ``python3``).

Fields: the seven used to redact the committed ``port/results/*/*_ttsmi.json`` (``host_info.Hostname``,
``board_info.board_id``, ``smbus_telem.BOARD_ID_HIGH``, ``BOARD_ID_LOW``, ``ASIC_ID``, ``ASIC_ID_HIGH``,
``ASIC_ID_LOW``) and ``smbus_telem.BOARD_ID`` (an optional field of tt_smi 5.3.1's ``SmbusTelem`` model,
absent from this board's snapshots; added 2026-12-06).  Every occurrence of ``"<key>": <value>`` (JSON
key form, any nesting, also inside the checker's copy of the text it received) gets the value
``"REDACTED"``.  Only these fields are touched here: the same string elsewhere (the host name equals the
account name on this machine and appears in absolute paths) is ``redact_paths.py``'s job.

Text-level replacement on the raw bytes (the approach and key list of the one-off script that redacted
the committed snapshots), so the rest of the file keeps its exact formatting, and non-UTF-8 or non-JSON
input is processed without decoding (unchanged when it holds no such key).  Idempotent.  Two changes to
that script's pattern, both for the checker's refusal text, which shows only the first 4000 characters
of the snapshot: a JSON string value must close on its line (else a value cut off at the 4000-character
limit would swallow text up to the next quote, the next key's opening quote included, and leave that
key's value in clear), and a string cut off by the end of the line is replaced up to that end.
Fail-closed self-check per file before anything is written: redacting the result again changes nothing;
no key name followed by a colon (quoted, single-quoted or bare) is followed by anything but
``"REDACTED"`` or the end of the line; and when the input parses as JSON the result parses as JSON too,
with every one of the keys, at any depth, holding ``"REDACTED"`` (a value of an unexpected form, e.g. an
object, fails here instead of being half-redacted).

Exit 0 when every file was redacted and passed the self-check (stdout: one line per file, its path and
the number of fields redacted); 1 otherwise (usage, unreadable or unwritable file, failed self-check).
Messages name the file, the reason and at most a key, never a value.
"""
import json
import re
import sys

KEYS = ("Hostname", "board_id", "BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW", "ASIC_ID", "ASIC_ID_HIGH", "ASIC_ID_LOW")
REDACTED = "REDACTED"
_VALUE = b'"' + REDACTED.encode() + b'"'
_KEYS_RE = b"|".join(k.encode() for k in KEYS)
# "<key>" : <value>, value = a JSON string closed on the same line | a string cut off by the end of the line
# (the checker shows only the first 4000 characters of what it received) | anything up to , newline } ]
PAT = re.compile(rb'("(?:' + _KEYS_RE + rb')"[ \t]*:[ \t]*)("(?:[^"\\\n]|\\[^\n])*"|"[^\n]*|[^,\n}\]]+)')
# self-check: any key name followed by a colon (quoted or not) must be followed by "REDACTED" or the end of
# the line; this catches forms PAT does not redact, e.g. a key whose quote was cut off or 'Hostname': ...
_LOOSE = re.compile(rb'(?<![A-Za-z0-9_])(?:' + _KEYS_RE + rb')["\']?[ \t]*:(?![ \t]*(?:"REDACTED"|[\r\n]|\Z))')


def redact(data):
    """(redacted bytes, number of fields whose value was replaced)."""
    n = 0

    def sub(m):
        nonlocal n
        if m.group(2) != _VALUE:
            n += 1
        return m.group(1) + _VALUE
    return PAT.sub(sub, data), n


def _parse(data):
    """(True, object) if ``data`` is JSON, else (False, None)."""
    try:
        return True, json.loads(data)
    except (ValueError, RecursionError):        # ValueError includes UnicodeDecodeError
        return False, None


def _leftover_keys(obj, found):
    """Add to ``found`` the keys of KEYS (at any depth) whose value is not exactly "REDACTED"."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in KEYS and v != REDACTED:
                found.add(k)
            _leftover_keys(v, found)
    elif isinstance(obj, list):
        for v in obj:
            _leftover_keys(v, found)
    return found


def self_check(original, redacted):
    """None if ``redacted`` is safe to keep, else the reason (never a value)."""
    if redact(redacted)[0] != redacted:
        return "redacting the result again changes it"
    m = _LOOSE.search(redacted)
    if m is not None:
        return "a key name followed by a value that is not REDACTED is left (at byte {})".format(m.start())
    if _parse(original)[0]:
        ok, obj = _parse(redacted)
        if not ok:
            return "the input is JSON but the redacted text does not parse (a value of an unexpected form?)"
        left = _leftover_keys(obj, set())
        if left:
            return "key(s) without the REDACTED value after redaction: {}".format(sorted(left))
    return None


def redact_file(path):
    """(number of fields redacted, None) or (None, reason).  Writes only after the self-check passed."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        return None, "cannot read ({}: {})".format(type(e).__name__, e.strerror)
    new, n = redact(data)
    why = self_check(data, new)
    if why is not None:
        return None, why
    if new != data:
        try:
            with open(path, "wb") as f:
                f.write(new)
        except OSError as e:
            return None, "cannot write ({}: {})".format(type(e).__name__, e.strerror)
    return n, None


def main(argv):
    if len(argv) < 2:
        print("usage: redact_ttsmi.py FILE [FILE ...]   (redacts in place)", file=sys.stderr)
        return 1
    rc = 0
    for path in argv[1:]:
        n, why = redact_file(path)
        if why is not None:
            print("{}: redaction FAILED: {}".format(path, why), file=sys.stderr)
            rc = 1
        else:
            print("{}: {} field(s) redacted".format(path, n))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
