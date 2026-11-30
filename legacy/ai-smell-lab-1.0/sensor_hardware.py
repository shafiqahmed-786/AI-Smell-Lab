"""Optional hardware adapter: Bosch BME688 + ESP32 over serial.

Real Sensor Mode stays DISABLED until a valid device is detected and its
configuration verified. A BME688 across heater profiles is NOT eight
independent physical gas sensors — its readings are distinct
time/temperature-dependent measurements. See docs/HARDWARE_GUIDE.md.
"""
from __future__ import annotations

import csv
import logging
from typing import Any

logger = logging.getLogger(__name__)
HEATER_PROFILES_C = [200, 250, 300, 350]
EXPECTED_FIELDS = ["timestamp_ms", "temperature_c", "humidity_pct", "pressure_hpa",
                   "gas_200c_ohm", "gas_250c_ohm", "gas_300c_ohm", "gas_350c_ohm"]


def parse_serial_line(line: str) -> dict[str, float] | None:
    """Parse one CSV line from the ESP32 firmware. Returns None if invalid."""
    parts = [p.strip() for p in line.strip().split(",")]
    if len(parts) != len(EXPECTED_FIELDS):
        return None
    try:
        return {k: float(v) for k, v in zip(EXPECTED_FIELDS, parts)}
    except ValueError:
        return None


def to_feature_vector(reading: dict[str, float]) -> list[float]:
    """Convert a BME688 reading to a feature vector (log gas resistance per profile)."""
    import math

    return [math.log10(max(reading[f"gas_{t}c_ohm"], 1.0)) for t in HEATER_PROFILES_C]


def detect_device(port: str | None = None) -> dict[str, Any]:
    """Detect a serial device. Without pyserial / hardware this reports unavailable."""
    try:
        import serial.tools.list_ports  # type: ignore
    except ImportError:
        return {"available": False, "reason": "pyserial not installed (optional dependency)"}
    ports = [p.device for p in serial.tools.list_ports.comports()]
    return {"available": bool(ports), "ports": ports, "requested_port": port,
            "real_sensor_mode_enabled": False,
            "note": "Real Sensor Mode requires a verified BME688+ESP32 and a classifier trained on real labelled recordings."}


def read_example_csv(path: str) -> list[dict[str, float]]:
    rows = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            rows.append({k: float(v) for k, v in row.items()})
    return rows
