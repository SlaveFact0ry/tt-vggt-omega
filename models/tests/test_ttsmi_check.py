"""Host tests of ``port/device/ttsmi_check.py`` (the fail-closed ``tt-smi -s`` snapshot check of
``port/device/board_run.sh``).  No device, no tt-smi: every snapshot here is built by hand.

The good snapshot follows the layout of the installed tt_smi 5.3.1 (read from its source, not from a
run): ``TTSMILog`` = ``{time, host_info, host_sw_vers, device_info: [TTSMIDeviceLog]}`` with
``TTSMIDeviceLog`` = ``{smbus_telem, board_info, telemetry, firmwares, limits}`` (``tt_smi/log.py``);
``board_info`` keys = ``constants.DEV_INFO_LIST``, ``dram_status`` the bool of
``get_dram_training_status()`` (``backend.py``), telemetry keys = ``constants.TELEM_LIST``, firmware keys
= ``constants.FW_LIST_SNAPSHOT``, printed with ``json.dumps(..., indent=4)`` (``get_clean_json_string``).
Values are invented but typed as tt_smi formats them.

Each fail-closed branch of the design (section 3 step 2) has a case: rc != 0 (incl. the 124 timeout),
empty stdout, non-JSON, the single non-JSON-prefix fallback (accepted) and its failing variant, top level
not an object, missing / non-list device key, 0 or 2 devices, board type missing / not p150, DRAM status
false / missing / not a recognised value, unreadable files, bad arguments.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CHECKER = os.path.join(_R, "port", "device", "ttsmi_check.py")


def _load():
    spec = importlib.util.spec_from_file_location("ttsmi_check_under_test", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tc = _load()

GOOD = {
    "time": "2026-12-06T20:30:00.123456",
    "host_info": {"OS": "Linux", "Distro": "Ubuntu 24.04.3 LTS", "Kernel": "6.8.0-149-generic",
                  "Hostname": "host", "Platform": "x86_64", "Python": "3.12.3", "Memory": "62.71 GB",
                  "Driver": "TT-KMD 2.9.0"},
    "host_sw_vers": {"tt_smi": "5.3.1", "pyluwen": "0.7.11", "tt_umd": "0.2.0"},
    "device_info": [{
        "smbus_telem": {"BOARD_ID": "0x100004011234567", "DDR_STATUS": "0x55555555", "AICLK": "0x546",
                        "ASIC_TEMPERATURE": "0x2d4c00", "TDP": "0x12c0028", "VCORE": "0x320"},
        "board_info": {"bus_id": "0000:08:00.0", "board_type": "p150a", "board_id": "100004011234567",
                       "coords": "N/A", "dram_status": True, "dram_speed": "16G", "pcie_speed": 5,
                       "pcie_width": "16"},
        "telemetry": {"voltage": "0.80", "current": " 30.0", "aiclk": "1350", "power": " 40.0",
                      "asic_temperature": "45.3", "fan_speed": "1800", "heartbeat": "12345"},
        "firmwares": {"fw_bundle_version": "19.11.0.0", "tt_flash_version": "3.4.5", "cm_fw": "0.20.0.0",
                      "cm_fw_date": "2025-11-01", "eth_fw": "1.7.0", "dm_bl_fw": "N/A", "dm_app_fw": "0.17.0.0",
                      "gddr_fw": "N/A"},
        "limits": {"vdd_min": "0.70", "vdd_max": "0.90", "tdp_limit": "300", "tdc_limit": "350",
                   "asic_fmax": "1350", "therm_trip_l1_limit": "105", "thm_limit": "90", "bus_peak_limit": None},
    }],
}


def good_text(d=None) -> str:
    return json.dumps(GOOD if d is None else d, indent=4) + "\n"


def mutated(fn) -> str:
    d = copy.deepcopy(GOOD)
    fn(d)
    return good_text(d)


def run_cli(tmp_path, out_text, err_text="", rc="0", key=None, extra_args=None):
    out = tmp_path / "snap.json"
    err = tmp_path / "snap.err"
    out.write_text(out_text)
    err.write_text(err_text)
    env = {k: v for k, v in os.environ.items() if k != "BOARD_TTSMI_DEVICE_KEY"}
    if key is not None:
        env["BOARD_TTSMI_DEVICE_KEY"] = key
    args = [str(out), str(err), str(rc)] if extra_args is None else extra_args
    p = subprocess.run([sys.executable, "-I", CHECKER, *args], capture_output=True, text=True, env=env, timeout=60)
    return p.returncode, p.stdout


# ---------------------------------------------------------------------------- accepted

def test_good_snapshot_passes_with_summary(tmp_path):
    rc, out = run_cli(tmp_path, good_text(), err_text="")
    assert rc == 0, out
    last = out.strip().splitlines()[-1]
    for part in ("tt-smi -s ok:", "board_type=p150a", "bus_id=0000:08:00.0", "dram_status=True",
                 "asic_temperature=45.3", "aiclk=1350", "power= 40.0", "cm_fw=0.20.0.0",
                 "top_level_keys=['device_info', 'host_info', 'host_sw_vers', 'time']", "stdout_pure_json=true"):
        assert part in last, (part, last)
    assert len(out.strip().splitlines()) == 1


@pytest.mark.parametrize("value", [True, "True", "true"])
def test_dram_status_forms_accepted(value):
    ok, lines = tc.check(mutated(lambda d: d["device_info"][0]["board_info"].__setitem__("dram_status", value)), "", "0")
    assert ok, lines


@pytest.mark.parametrize("board", ["p150a", "P150A", "p150b", "p150c", "p150"])
def test_p150_board_types_accepted(board):
    ok, lines = tc.check(mutated(lambda d: d["device_info"][0]["board_info"].__setitem__("board_type", board)), "", "0")
    assert ok, lines


def test_non_json_prefix_fallback_accepted_and_reported(tmp_path):
    text = "2026-12-06 20:30:00.000 | warning | UMD | something noisy\nsecond noise line\n" + good_text()
    rc, out = run_cli(tmp_path, text, err_text="some stderr")
    assert rc == 0, out
    assert "2 non-JSON line(s) before the JSON" in out
    assert "  | second noise line" in out
    assert "stdout_pure_json=false" in out.strip().splitlines()[-1]
    assert "stderr_chars=11" in out


def test_custom_device_key(tmp_path):
    d = copy.deepcopy(GOOD)
    d["devices"] = d.pop("device_info")
    rc, out = run_cli(tmp_path, good_text(d), key="devices")
    assert rc == 0, out
    rc, out = run_cli(tmp_path, good_text(d))          # default key: fails closed
    assert rc == 1 and "no 'device_info' key" in out


# ---------------------------------------------------------------------------- refused (fail closed)

def _assert_refused(rc, out, reason, out_text=None):
    assert rc == 1, out
    assert out.startswith("tt-smi -s check FAILED: "), out
    assert reason in out.splitlines()[0], (reason, out.splitlines()[0])
    assert "----- stdout (" in out and "----- stderr (" in out
    assert "not opening the board" in out
    if out_text:
        assert out_text[:200] in out      # what was received is printed


@pytest.mark.parametrize("rc,reason", [("1", "tt-smi -s rc=1"), ("124", "rc=124 (timed out)"), ("2", "rc=2")])
def test_nonzero_rc_refused(tmp_path, rc, reason):
    r, out = run_cli(tmp_path, good_text(), err_text="Error in detecting devices!", rc=rc)
    _assert_refused(r, out, reason)
    assert "Error in detecting devices!" in out


def test_empty_stdout_refused(tmp_path):
    r, out = run_cli(tmp_path, "  \n")
    _assert_refused(r, out, "printed nothing on stdout")


def test_not_json_refused(tmp_path):
    text = "No Tenstorrent devices detected! Please check your hardware and try again. Exiting...\n"
    r, out = run_cli(tmp_path, text)
    _assert_refused(r, out, "stdout is not JSON", text)


def test_prefix_then_broken_json_refused(tmp_path):
    text = "noise\n" + good_text()[:-20]
    r, out = run_cli(tmp_path, text)
    _assert_refused(r, out, "does not parse either")


def test_trailing_garbage_refused(tmp_path):
    r, out = run_cli(tmp_path, good_text() + "trailing noise\n")
    _assert_refused(r, out, "stdout is not JSON")


def test_top_level_not_object_refused(tmp_path):
    r, out = run_cli(tmp_path, json.dumps([GOOD]))
    _assert_refused(r, out, "top level is list")
    assert "top-level type: list" in out


def test_missing_device_key_refused_prints_keys(tmp_path):
    r, out = run_cli(tmp_path, mutated(lambda d: d.pop("device_info")))
    _assert_refused(r, out, "no 'device_info' key")
    assert "top-level keys: ['host_info', 'host_sw_vers', 'time']" in out


def test_device_key_not_list_refused(tmp_path):
    r, out = run_cli(tmp_path, mutated(lambda d: d.__setitem__("device_info", d["device_info"][0])))
    _assert_refused(r, out, "'device_info' is dict, not a list")


@pytest.mark.parametrize("n", [0, 2])
def test_device_count_not_one_refused(tmp_path, n):
    r, out = run_cli(tmp_path, mutated(lambda d: d.__setitem__("device_info", d["device_info"] * n)))
    _assert_refused(r, out, f"lists {n} device(s)")


def test_board_info_missing_refused(tmp_path):
    r, out = run_cli(tmp_path, mutated(lambda d: d["device_info"][0].pop("board_info")))
    _assert_refused(r, out, "board_info is missing")


@pytest.mark.parametrize("board", [None, "n150", "p100a", "N/A", 150])
def test_board_type_not_p150_refused(tmp_path, board):
    def f(d):
        if board is None:
            d["device_info"][0]["board_info"].pop("board_type")
        else:
            d["device_info"][0]["board_info"]["board_type"] = board
    r, out = run_cli(tmp_path, mutated(f))
    _assert_refused(r, out, "board_type is")


@pytest.mark.parametrize("value", [False, "False", "false", 1, "1", None, "N/A", "<missing>"])
def test_dram_status_not_trained_refused(tmp_path, value):
    def f(d):
        if value == "<missing>":
            d["device_info"][0]["board_info"].pop("dram_status")
        else:
            d["device_info"][0]["board_info"]["dram_status"] = value
    r, out = run_cli(tmp_path, mutated(f))
    _assert_refused(r, out, "dram_status is")


def test_bad_rc_argument_refused(tmp_path):
    r, out = run_cli(tmp_path, good_text(), rc="x")
    _assert_refused(r, out, "rc argument 'x' is not an integer")


def test_missing_file_refused(tmp_path):
    r, out = run_cli(tmp_path, good_text(), extra_args=[str(tmp_path / "nope.json"), str(tmp_path / "nope.err"), "0"])
    _assert_refused(r, out, "cannot read")


def test_wrong_argument_count_refused(tmp_path):
    r, out = run_cli(tmp_path, good_text(), extra_args=["only-one"])
    _assert_refused(r, out, "usage: ttsmi_check.py")


def test_long_output_is_truncated_in_report(tmp_path):
    text = "x" * 10000
    r, out = run_cli(tmp_path, text, err_text="e" * 5000)
    _assert_refused(r, out, "stdout is not JSON")
    assert "x" * 4000 in out and "x" * 4001 not in out
    assert "e" * 2000 in out and "e" * 2001 not in out
