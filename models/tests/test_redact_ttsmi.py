"""Host tests of ``port/device/redact_ttsmi.py`` (identifier redaction of ``tt-smi -s`` snapshot text).
No device, no tt-smi: the snapshots are built by hand in the layout of ``test_ttsmi_check.GOOD`` (tt_smi
5.3.1) plus the Blackhole ``smbus_telem`` id fields seen in the committed snapshots, with fake values.

Covered: all eight fields at their places (the seven of the committed snapshots plus tt_smi's
optional ``BOARD_ID``) (and at any depth), every other byte unchanged (formatting
preserved, also compact JSON), idempotence, non-string values, non-JSON and non-UTF-8 input untouched
without a crash, the checker's refusal text (``ttsmi_check.failure_lines``) with the snapshot cut in the
middle of a value at its 4000-character limit, the fail-closed self-check (a value of an unexpected form,
a key written with a JSON escape) leaving the file as it was, the CLI (in place, exit codes, messages
without values), and the committed snapshots (already redacted: a no-op on copies).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REDACTOR = os.path.join(_R, "port", "device", "redact_ttsmi.py")
CHECKER = os.path.join(_R, "port", "device", "ttsmi_check.py")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rd = _load(REDACTOR, "redact_ttsmi_under_test")
tc = _load(CHECKER, "ttsmi_check_for_redaction_test")

FAKE = {"Hostname": "fakehost-q7zx3", "board_id": "fa4e0b0a4d1d7", "BOARD_ID": "0xfa4e0b0a4d1d8",
        "BOARD_ID_HIGH": "0xfa4e0001",
        "BOARD_ID_LOW": "0xfa4e0002", "ASIC_ID": "0xfa4e0003", "ASIC_ID_HIGH": "0xfa4e0004",
        "ASIC_ID_LOW": "0xfa4e0005"}


def _snapshot(ids=FAKE):
    return {
        "time": "2026-12-06T20:30:00.123456",
        "host_info": {"OS": "Linux", "Distro": "Ubuntu 22.04.5 LTS", "Hostname": ids["Hostname"],
                      "Platform": "x86_64"},
        "host_sw_vers": {"tt_smi": "5.3.1"},
        "device_info": [{
            "smbus_telem": {"BOARD_ID": ids["BOARD_ID"], "BOARD_ID_HIGH": ids["BOARD_ID_HIGH"],
                            "BOARD_ID_LOW": ids["BOARD_ID_LOW"],
                            "ASIC_ID": ids["ASIC_ID"], "DDR_STATUS": "0x55555555", "TT_FLASH_VERSION": None,
                            "ASIC_ID_HIGH": ids["ASIC_ID_HIGH"], "ASIC_ID_LOW": ids["ASIC_ID_LOW"],
                            "AICLK_LIMIT_MAX": "0x546"},
            "board_info": {"bus_id": "0000:08:00.0", "board_type": "p150a", "board_id": ids["board_id"],
                           "coords": "N/A", "dram_status": True},
            "telemetry": {"aiclk": "1350", "asic_temperature": "45.3"},
            "firmwares": {"cm_fw": "0.33.0.0"},
        }],
    }


REDACTED_IDS = {k: "REDACTED" for k in FAKE}


def _no_fake(data):
    if isinstance(data, str):
        data = data.encode()
    return [k for k, v in FAKE.items() if v.encode() in data]


@pytest.mark.parametrize("indent", [4, None], ids=["indent4", "compact"])
def test_all_eight_fields_redacted_formatting_kept(indent):
    raw = json.dumps(_snapshot(), indent=indent).encode()
    new, n = rd.redact(raw)
    assert n == 8 and not _no_fake(new)
    assert new == json.dumps(_snapshot(REDACTED_IDS), indent=indent).encode()   # every other byte unchanged
    assert rd.self_check(raw, new) is None


def test_idempotent():
    once, n1 = rd.redact(json.dumps(_snapshot(), indent=4).encode())
    twice, n2 = rd.redact(once)
    assert twice == once and n1 == 8 and n2 == 0


def test_any_depth_and_non_string_values():
    text = ('{"a": {"b": [{"Hostname": null}, {"board_id": 12345, "x": 1}]}, "ASIC_ID" :"q",'
            '"ASIC_ID_LOWER": "kept", "my_board_id": "kept", "BOARD_IDX": "kept", "BOARD_ID": 7}').encode()
    new, n = rd.redact(text)
    assert n == 4
    obj = json.loads(new)
    assert obj["a"]["b"] == [{"Hostname": "REDACTED"}, {"board_id": "REDACTED", "x": 1}]
    assert obj["ASIC_ID"] == "REDACTED" and obj["ASIC_ID_LOWER"] == "kept" and obj["my_board_id"] == "kept"
    assert obj["BOARD_ID"] == "REDACTED" and obj["BOARD_IDX"] == "kept"
    assert rd.self_check(text, new) is None


@pytest.mark.parametrize("data", [b"", b"no devices found\n", b"\xff\xfe\x00 not utf-8 \x80\n",
                                  b"Traceback (most recent call last):\n  ValueError: x\n", b"{not json"],
                         ids=["empty", "text", "binary", "traceback", "broken-json"])
def test_non_json_input_untouched(tmp_path, data):
    new, n = rd.redact(data)
    assert new == data and n == 0 and rd.self_check(data, new) is None
    p = tmp_path / "f"
    p.write_bytes(data)
    assert rd.redact_file(str(p)) == (0, None) and p.read_bytes() == data


def test_checker_refusal_text_cut_inside_a_value():
    """ttsmi_check prints the first 4000 characters of what it received: cut the snapshot in the middle of
    the Hostname value; the partial value is redacted too."""
    snap = _snapshot()
    head = json.dumps(snap, indent=4)
    pad = 4000 - head.index(FAKE["Hostname"]) - 5              # the cut falls 5 characters into the value
    snap["time"] = "x" * (len(snap["time"]) + pad)
    out_text = json.dumps(snap, indent=4)
    cut = out_text[:4000]
    assert cut.endswith(FAKE["Hostname"][:5]), cut[-40:]
    snap["device_info"][0]["board_info"]["dram_status"] = False
    ok, lines = tc.check(json.dumps(snap, indent=4), '{"ASIC_ID": "%s"}\n' % FAKE["ASIC_ID"], "0")
    assert not ok
    text = "\n".join(lines).encode()
    assert FAKE["Hostname"][:5].encode() in text and FAKE["ASIC_ID"].encode() in text
    new, n = rd.redact(text)
    assert n == 2 and FAKE["Hostname"][:5].encode() not in new and not _no_fake(new), new[-600:]
    assert b'"Hostname": "REDACTED"' in new and b"----- not opening the board" in new
    assert rd.self_check(text, new) is None


@pytest.mark.parametrize("raw", [
    '{\n    "board_id": {\n        "hi": "fa4e0b0a4d1d7"\n    }\n}\n',           # object value: half-redacted JSON
    '{"board_id": ["fa4e0b0a4d1d7", "x"]}',                                     # list value
    '{"Hostn\\u0061me": "fakehost-q7zx3"}',                                     # key with a JSON escape
], ids=["object", "list", "escaped-key"])
def test_self_check_fails_closed_and_file_untouched(tmp_path, raw):
    p = tmp_path / "snap.json"
    p.write_text(raw)
    n, why = rd.redact_file(str(p))
    assert n is None and why, why
    assert p.read_text() == raw, "a failed self-check must leave the file as it was"
    assert not _no_fake(why)
    r = subprocess.run([sys.executable, REDACTOR, str(p)], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    assert r.returncode == 1 and "redaction FAILED" in r.stderr and r.stdout == ""
    assert not _no_fake(r.stderr + r.stdout) and p.read_text() == raw


def test_cli_in_place(tmp_path):
    a, b, c = tmp_path / "a.json", tmp_path / "b.err", tmp_path / "c.txt"
    a.write_text(json.dumps(_snapshot(), indent=4) + "\n")
    b.write_text('stub warning {"board_id": "%s"}\n' % FAKE["board_id"])
    c.write_text("tt-smi -s ok: board_type=p150a bus_id=0000:08:00.0\n")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, REDACTOR, str(a), str(b), str(c)], capture_output=True, text=True,
                       timeout=60, env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == [f"{a}: 8 field(s) redacted", f"{b}: 1 field(s) redacted",
                                     f"{c}: 0 field(s) redacted"]
    assert a.read_text() == json.dumps(_snapshot(REDACTED_IDS), indent=4) + "\n"
    assert b.read_text() == 'stub warning {"board_id": "REDACTED"}\n'
    assert c.read_text() == "tt-smi -s ok: board_type=p150a bus_id=0000:08:00.0\n"
    r = subprocess.run([sys.executable, REDACTOR, str(a), str(tmp_path / "missing")], capture_output=True,
                       text=True, timeout=60, env=env)
    assert r.returncode == 1 and "missing: redaction FAILED: cannot read" in r.stderr
    assert f"{a}: 0 field(s) redacted" in r.stdout                   # the readable file is still processed
    r = subprocess.run([sys.executable, REDACTOR], capture_output=True, text=True, timeout=60, env=env)
    assert r.returncode == 1 and "usage:" in r.stderr


def test_committed_snapshots_are_already_redacted(tmp_path):
    """Copies of the committed port/results/*/*_ttsmi.json: the redaction is a no-op (0 fields, same bytes)."""
    paths = sorted(glob.glob(os.path.join(_R, "port", "results", "*", "*_ttsmi.json")))
    if not paths:
        pytest.skip("no committed snapshots")
    for i, src in enumerate(paths):
        dst = tmp_path / f"{i}.json"
        shutil.copyfile(src, dst)
        before = dst.read_bytes()
        assert rd.redact_file(str(dst)) == (0, None), src
        assert dst.read_bytes() == before
        obj = json.loads(before)
        assert obj["host_info"]["Hostname"] == "REDACTED" and rd._leftover_keys(obj, set()) == set(), src
