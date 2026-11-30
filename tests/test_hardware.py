import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest

from smell_lab.hardware import readiness
from smell_lab.hardware.protocol import crc8, make_v2_line, parse_line
from smell_lab.hardware.recorder import (HardwareUnavailable, SerialSource, SessionMeta, SimulatedDevice,
                                         SourceDisconnected, record_session)

GOOD_V1 = "12345,24.50,45.20,1008.10,40000.0,32000.0,25000.0,20000.0"
GOOD_V2 = make_v2_line(7, 35000, 24.5, 45.0, 1008.0, [40000, 32000, 25000, 20000])


def test_parse_valid_v1_and_v2_lines():
    p1, p2 = parse_line(GOOD_V1), parse_line(GOOD_V2)
    assert p1.kind == p2.kind == "reading" and p1.reading.valid and p2.reading.valid
    assert p2.reading.seq == 7 and p2.reading.gas_ohm[300] == 25000.0
    assert len(p2.reading.log10_gas()) == 4


def test_v2_checksum_detects_corruption():
    bad = GOOD_V2[:15] + "9" + GOOD_V2[16:]
    assert parse_line(bad).kind == "invalid" and "checksum" in parse_line(bad).reason
    assert crc8(b"123456789") == 0xF4          # standard CRC-8 (poly 0x07) check value


@pytest.mark.parametrize("line", ["", "garbage", "1,2,3", "a,b,c,d,e,f,g,h", "D2,1,2,3", GOOD_V2.split("*")[0]])
def test_malformed_lines_are_classified_not_crashed(line):
    assert parse_line(line).kind == "invalid"


def test_error_sentinel_is_invalid_not_log10_of_one():
    # v1 firmware wrote -1 on a failed gas measurement; the v1 adapter turned it into log10(1)=0 silently.
    p = parse_line("1,24.5,45.0,1008.0,-1,32000,25000,20000")
    assert p.kind == "reading" and not p.reading.valid
    assert any("gas_200c" in i for i in p.reading.issues)
    with pytest.raises(ValueError):
        p.reading.log10_gas()


def test_out_of_range_environment_is_flagged():
    r = parse_line("1,200.0,45.0,1008.0,40000,32000,25000,20000").reading
    assert not r.valid and any("temperature" in i for i in r.issues)
    r = parse_line("1,24.0,145.0,1008.0,40000,32000,25000,20000").reading
    assert not r.valid and any("humidity" in i for i in r.issues)


def test_firmware_meta_header_and_error_lines():
    assert parse_line("META,fw=2.0;device=ESP32").meta == {"fw": "2.0", "device": "ESP32"}
    assert parse_line("ERR,BME680 not found").kind == "firmware_error"
    assert parse_line("timestamp_ms,temperature_c").kind == "header"


def test_status_bit_marks_heater_step_failed():
    line = make_v2_line(1, 0, 24.0, 40.0, 1000.0, [40000, 32000, 25000, 20000], status=0b100)
    r = parse_line(line).reading
    assert not r.valid and any("300C" in i for i in r.issues)


def test_recording_clean_session_writes_csv_and_sidecar(tmp_path):
    meta = SessionMeta(sample_id="coffee_01", label="Coffee", mode="simulated_device")
    s = record_session(SimulatedDevice(10, seed=1), meta, tmp_path, 10)
    assert s["complete"] and s["counters"]["rows"] == 10 and s["counters"]["valid_rows"] == 10
    rows = list(csv.DictReader(open(s["csv"])))
    assert len(rows) == 10 and rows[0]["label"] == "Coffee" and rows[0]["host_utc"].endswith("+00:00")
    assert json.loads(Path(s["csv"]).with_suffix(".meta.json").read_text())["device"] == "SIMULATED"


def test_recording_counts_faults_and_never_hides_them(tmp_path):
    dev = SimulatedDevice(40, seed=2, corrupt_every=7, fail_gas_every=11)
    s = record_session(dev, SessionMeta("x", "Mint", mode="simulated_device"), tmp_path, 40)
    c = s["counters"]
    assert c["garbled_lines"] >= 4 and c["invalid_rows"] >= 3
    assert c["rows"] == c["valid_rows"] + c["invalid_rows"]
    assert c["seq_gaps"] >= c["garbled_lines"] - 1          # corrupted lines leave sequence gaps


def test_missing_readings_timeout_stops_cleanly(tmp_path):
    class Silent(SimulatedDevice):
        def readline(self):
            return None
    s = record_session(Silent(5), SessionMeta("s", "Lemon", mode="simulated_device"), tmp_path, 5, max_consecutive_timeouts=3)
    assert not s["complete"] and s["counters"]["timeouts"] == 3 and s["counters"]["rows"] == 0


def test_disconnect_is_recovered_by_reconnecting(tmp_path):
    dev = SimulatedDevice(20, seed=3, disconnect_at=5)
    s = record_session(dev, SessionMeta("d", "Banana", mode="simulated_device"), tmp_path, 15, sleep=lambda _: None)
    assert s["counters"]["disconnects"] == 1 and s["counters"]["rows"] == 15 and s["complete"]


def test_repeated_disconnects_give_up(tmp_path):
    class Flaky(SimulatedDevice):
        def readline(self):
            raise SourceDisconnected("gone")
    s = record_session(Flaky(5), SessionMeta("f", "Mint", mode="simulated_device"), tmp_path, 5, max_reconnects=2, sleep=lambda _: None)
    assert not s["complete"] and s["counters"]["disconnects"] == 3


def test_serial_source_without_pyserial_or_device_raises_hardware_unavailable():
    with pytest.raises(HardwareUnavailable):
        SerialSource("/dev/ttyNOPE", serial_factory=lambda *a, **k: (_ for _ in ()).throw(OSError("no such device"))).open()
    try:
        import serial  # noqa: F401
    except ImportError:
        with pytest.raises(HardwareUnavailable, match="pyserial"):
            SerialSource("COM9").open()


def test_serial_source_with_fake_port_reads_and_decodes():
    class FakePort:
        def __init__(self, *a, **k): self.lines = [GOOD_V2.encode() + b"\n", b""]
        def readline(self): return self.lines.pop(0)
        def close(self): pass
    src = SerialSource("FAKE", serial_factory=FakePort)
    src.open()
    assert parse_line(src.readline()).kind == "reading" and src.readline() is None


def test_real_classification_is_blocked_without_hardware_recordings(tmp_path):
    ok, reasons = readiness.real_classification_enabled(tmp_path)
    assert not ok and any("no hardware recordings" in r for r in reasons)


def test_simulated_device_sessions_never_count_as_real_data(tmp_path):
    for i, lab in enumerate(["A", "B", "C"] * 3):
        record_session(SimulatedDevice(80, seed=i), SessionMeta(f"s{i}", lab, mode="simulated_device"), tmp_path, 80)
    rep = readiness.dataset_report(tmp_path)
    assert rep["hardware_rows"] == 0 and rep["simulated_device_sessions_ignored"] == 9 and not rep["ready_for_training"]


def test_readiness_gate_needs_dataset_and_session_held_out_evaluation(tmp_path):
    # Build a *test fixture* that satisfies the thresholds by labelling fake sessions as hardware.
    for i in range(9):
        lab = ["A", "B", "C"][i % 3]
        meta = SessionMeta(f"s{i}", lab, mode="hardware")
        s = record_session(SimulatedDevice(70, seed=i), meta, tmp_path, 70)
        p = Path(s["csv"]).with_suffix(".meta.json")
        m = json.loads(p.read_text())
        m["started_utc"] = f"2026-01-0{1 + i % 2}T00:00:00+00:00"
        p.write_text(json.dumps(m))
    rep = readiness.dataset_report(tmp_path)
    assert rep["ready_for_training"], rep["blocking_reasons"]
    ok, reasons = readiness.real_classification_enabled(tmp_path, None)
    assert not ok and any("held-out" in r for r in reasons)
    ev = tmp_path / "eval.json"
    ev.write_text("{}")
    assert readiness.real_classification_enabled(tmp_path, ev)[0]
