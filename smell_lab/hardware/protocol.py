"""Serial protocol parsing + validation for the BME688/ESP32 acquisition firmware.

Supports the v1 firmware line (8 CSV fields, no integrity check) and the v2 line
``D2,seq,t_ms,temp,hum,press,g200,g250,g300,g350,status*CRC8``.  Nothing here has been
exercised against physical hardware (see docs/HARDWARE_GUIDE.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

HEATER_PROFILES_C = (200, 250, 300, 350)
V1_FIELDS = ["timestamp_ms", "temperature_c", "humidity_pct", "pressure_hpa"] + [f"gas_{t}c_ohm" for t in HEATER_PROFILES_C]
# plausible physical ranges used for validation (datasheet-level sanity bounds, not calibration)
RANGES = {"temperature_c": (-40.0, 85.0), "humidity_pct": (0.0, 100.0), "pressure_hpa": (300.0, 1100.0)}
GAS_RANGE_OHM = (100.0, 5.0e8)


def crc8(data: bytes, poly: int = 0x07, init: int = 0x00) -> int:
    crc = init
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ poly) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def make_v2_line(seq: int, t_ms: int, temp: float, hum: float, press: float, gas: list[float], status: int = 0) -> str:
    body = f"D2,{seq},{t_ms},{temp:.2f},{hum:.2f},{press:.2f}," + ",".join(f"{g:.1f}" for g in gas) + f",{status:x}"
    return f"{body}*{crc8(body.encode()):02X}"


@dataclass
class Reading:
    seq: int | None
    device_ms: float
    temperature_c: float
    humidity_pct: float
    pressure_hpa: float
    gas_ohm: dict[int, float]
    status: int = 0
    valid: bool = True
    issues: list[str] = field(default_factory=list)
    raw: str = ""

    def log10_gas(self) -> list[float]:
        """Per-heater log10 resistance; raises if any step is invalid (no silent log10(1)=0)."""
        if not self.valid:
            raise ValueError(f"reading invalid: {self.issues}")
        return [math.log10(self.gas_ohm[t]) for t in HEATER_PROFILES_C]


@dataclass
class ParsedLine:
    kind: str                       # reading | meta | firmware_error | header | invalid
    reading: Reading | None = None
    meta: dict[str, str] | None = None
    reason: str = ""


def _validate(r: Reading) -> Reading:
    for name, (lo, hi) in RANGES.items():
        v = getattr(r, name)
        if not math.isfinite(v) or not lo <= v <= hi:
            r.issues.append(f"{name} out of range: {v}")
    for i, t in enumerate(HEATER_PROFILES_C):
        g = r.gas_ohm[t]
        if r.status >> i & 1:
            r.issues.append(f"heater step {t}C flagged failed by firmware")
        elif not math.isfinite(g) or g <= 0:
            r.issues.append(f"gas_{t}c invalid ({g}); firmware error sentinel?")
        elif not GAS_RANGE_OHM[0] <= g <= GAS_RANGE_OHM[1]:
            r.issues.append(f"gas_{t}c out of plausible range: {g}")
    r.valid = not r.issues
    return r


def parse_line(line: str) -> ParsedLine:
    s = line.strip()
    if not s:
        return ParsedLine("invalid", reason="empty line")
    if s.startswith("ERR,"):
        return ParsedLine("firmware_error", reason=s[4:])
    if s.startswith("META,"):
        kv = dict(p.split("=", 1) for p in s[5:].split(";") if "=" in p)
        return ParsedLine("meta", meta=kv)
    if s.startswith("timestamp_ms,") or s.startswith("#"):
        return ParsedLine("header")
    if s.startswith("D2,"):
        if "*" not in s:
            return ParsedLine("invalid", reason="v2 line without checksum")
        body, _, cks = s.rpartition("*")
        try:
            ok = crc8(body.encode()) == int(cks, 16)
        except ValueError:
            return ParsedLine("invalid", reason="unparseable checksum")
        if not ok:
            return ParsedLine("invalid", reason="checksum mismatch")
        parts = body.split(",")
        if len(parts) != 11:
            return ParsedLine("invalid", reason=f"expected 11 fields, got {len(parts)}")
        try:
            seq, t_ms = int(parts[1]), float(parts[2])
            temp, hum, press = float(parts[3]), float(parts[4]), float(parts[5])
            gas = dict(zip(HEATER_PROFILES_C, (float(x) for x in parts[6:10])))
            status = int(parts[10], 16)
        except ValueError:
            return ParsedLine("invalid", reason="non-numeric field")
        return ParsedLine("reading", reading=_validate(Reading(seq, t_ms, temp, hum, press, gas, status, raw=s)))
    parts = [p.strip() for p in s.split(",")]
    if len(parts) != len(V1_FIELDS):
        return ParsedLine("invalid", reason=f"expected {len(V1_FIELDS)} v1 fields, got {len(parts)}")
    try:
        v = [float(p) for p in parts]
    except ValueError:
        return ParsedLine("invalid", reason="non-numeric field")
    r = Reading(None, v[0], v[1], v[2], v[3], dict(zip(HEATER_PROFILES_C, v[4:])), 0, raw=s)
    return ParsedLine("reading", reading=_validate(r))
