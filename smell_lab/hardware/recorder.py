"""Labelled recording sessions: acquisition loop, CSV + metadata sidecar, fault accounting.

Works with any line source: a real serial port (``SerialSource``, requires pyserial) or the
``SimulatedDevice`` used for tests / dry runs.  Recorded data is NEVER mixed with the
8-channel simulator: a BME688 heater sweep is a different (4-step, time-multiplexed)
measurement, stored under its own schema.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

import numpy as np

from smell_lab.hardware.protocol import HEATER_PROFILES_C, make_v2_line, parse_line

log = logging.getLogger(__name__)
CSV_COLUMNS = (["session_id", "sample_id", "label", "cycle", "host_utc", "device_ms", "seq", "temperature_c",
                "humidity_pct", "pressure_hpa"] + [f"gas_{t}c_ohm" for t in HEATER_PROFILES_C] + ["valid", "issues"])


class HardwareUnavailable(RuntimeError):
    """No device / pyserial missing: callers must fall back to simulation mode."""


class SourceDisconnected(RuntimeError):
    pass


class LineSource(Protocol):
    def open(self) -> None: ...
    def readline(self) -> str | None: ...        # None => timeout
    def close(self) -> None: ...


@dataclass
class SessionMeta:
    sample_id: str
    label: str
    heater_profile_c: tuple[int, ...] = HEATER_PROFILES_C
    heater_duration_ms: int = 150
    firmware: str = "unknown"
    device: str = "unknown"
    baseline_gas_ohm: dict[str, float] | None = None   # clean-air reference, if recorded
    notes: str = ""
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    started_utc: str = ""
    finished_utc: str = ""
    mode: str = "hardware"                              # "hardware" | "simulated_device"
    counters: dict[str, int] = field(default_factory=dict)


class SerialSource:
    """pyserial wrapper with injectable factory (so reconnect logic is testable without hardware)."""

    def __init__(self, port: str, baud: int = 115200, timeout_s: float = 3.0, serial_factory: Callable | None = None):
        self.port, self.baud, self.timeout_s, self._factory, self._ser = port, baud, timeout_s, serial_factory, None

    def open(self) -> None:
        if self._factory is None:
            try:
                import serial
            except ImportError as e:
                raise HardwareUnavailable("pyserial not installed (pip install pyserial)") from e
            self._factory = serial.Serial
        try:
            self._ser = self._factory(self.port, self.baud, timeout=self.timeout_s)
        except Exception as e:  # serial.SerialException subclasses OSError
            raise HardwareUnavailable(f"cannot open {self.port}: {e}") from e

    def readline(self) -> str | None:
        if self._ser is None:
            raise HardwareUnavailable("serial source is not open")
        try:
            raw = self._ser.readline()
        except Exception as e:
            raise SourceDisconnected(str(e)) from e
        return raw.decode("utf-8", errors="replace") if raw else None

    def close(self) -> None:
        try:
            if self._ser:
                self._ser.close()
        finally:
            self._ser = None


class SimulatedDevice:
    """Deterministic fake firmware (v2 protocol) with optional fault injection, for tests/dry runs.

    The values are synthetic placeholders - they are not data from any real sensor.
    """

    def __init__(self, n_cycles: int, seed: int = 0, corrupt_every: int = 0, fail_gas_every: int = 0,
                 drop_every: int = 0, disconnect_at: int | None = None):
        self.n, self.rng = n_cycles, np.random.default_rng(seed)
        self.corrupt_every, self.fail_gas_every, self.drop_every, self.disconnect_at = corrupt_every, fail_gas_every, drop_every, disconnect_at
        self._i, self._queue, self._disconnected = 0, ["META,fw=sim-1.0;device=SIMULATED;heater_ms=150"], False

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass

    def readline(self) -> str | None:
        if self._queue:
            return self._queue.pop(0)
        if self._i >= self.n:
            return None
        i, self._i = self._i, self._i + 1
        if self.disconnect_at is not None and i == self.disconnect_at and not self._disconnected:
            self._disconnected = True
            raise SourceDisconnected("simulated cable pull")
        if self.drop_every and i and i % self.drop_every == 0:
            return None                                    # missing reading (timeout)
        gas = list(10 ** self.rng.normal([4.6, 4.5, 4.4, 4.3], 0.03))
        status = 0
        if self.fail_gas_every and i and i % self.fail_gas_every == 0:
            gas[1], status = -1.0, 0b10
        line = make_v2_line(i, i * 5000, 24.5 + self.rng.normal(0, .1), 45 + self.rng.normal(0, .5), 1008 + self.rng.normal(0, .2), gas, status)
        if self.corrupt_every and i and i % self.corrupt_every == 0:
            line = line[:20] + "#" + line[21:]            # flip a byte -> checksum mismatch
        return line


def record_session(source: LineSource, meta: SessionMeta, out_dir: Path, n_cycles: int, max_reconnects: int = 3,
                   max_consecutive_timeouts: int = 5, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Record up to ``n_cycles`` readings; returns the session summary (also written as .meta.json)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"{meta.session_id}_{meta.sample_id}.csv"
    meta.started_utc = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    c = dict.fromkeys(["rows", "valid_rows", "invalid_rows", "garbled_lines", "timeouts", "disconnects", "seq_gaps", "firmware_errors"], 0)
    last_seq, cycle, timeouts, reconnects = None, 0, 0, 0
    source.open()
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        while cycle < n_cycles:
            try:
                line = source.readline()
            except SourceDisconnected as e:
                c["disconnects"] += 1
                log.warning("device disconnected: %s", e)
                if reconnects >= max_reconnects:
                    log.error("giving up after %d reconnects", reconnects)
                    break
                reconnects += 1
                sleep(min(2.0 * reconnects, 10.0))
                try:
                    source.close()
                    source.open()
                except HardwareUnavailable as e2:
                    log.error("reconnect failed: %s", e2)
                continue
            if line is None:
                c["timeouts"] += 1
                timeouts += 1
                if timeouts >= max_consecutive_timeouts:
                    log.error("no data for %d consecutive reads; stopping", timeouts)
                    break
                continue
            timeouts = 0
            p = parse_line(line)
            if p.kind == "meta":
                if p.meta is None:
                    raise ValueError("metadata parse result is missing metadata")
                meta.firmware = p.meta.get("fw", meta.firmware)
                meta.device = p.meta.get("device", meta.device)
                if "heater_ms" in p.meta:
                    meta.heater_duration_ms = int(p.meta["heater_ms"])
                continue
            if p.kind == "firmware_error":
                c["firmware_errors"] += 1
                log.error("firmware error: %s", p.reason)
                continue
            if p.kind == "header":
                continue
            if p.kind == "invalid":
                c["garbled_lines"] += 1
                log.warning("dropped garbled line (%s)", p.reason)
                continue
            r = p.reading
            if r is None:
                raise ValueError(f"{p.kind} parse result is missing a reading")
            if r.seq is not None and last_seq is not None and r.seq > last_seq + 1:
                c["seq_gaps"] += r.seq - last_seq - 1
            last_seq = r.seq if r.seq is not None else last_seq
            c["rows"] += 1
            c["valid_rows" if r.valid else "invalid_rows"] += 1
            w.writerow([meta.session_id, meta.sample_id, meta.label, cycle,
                        dt.datetime.now(dt.UTC).isoformat(timespec="milliseconds"), r.device_ms, r.seq,
                        r.temperature_c, r.humidity_pct, r.pressure_hpa, *[r.gas_ohm[t] for t in HEATER_PROFILES_C],
                        int(r.valid), "; ".join(r.issues)])
            f.flush()
            cycle += 1
    source.close()
    meta.finished_utc = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    meta.counters = c
    summary = {"csv": str(csv_path), **asdict(meta), "requested_cycles": n_cycles, "complete": cycle >= n_cycles}
    (out_dir / f"{meta.session_id}_{meta.sample_id}.meta.json").write_text(json.dumps(summary, indent=2))
    return summary
