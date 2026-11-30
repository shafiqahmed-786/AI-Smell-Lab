# BME688 + ESP32 — optional hardware extension

See `../../docs/HARDWARE_GUIDE.md` for the full guide.

- `firmware/bme688_esp32.ino` — ESP32 sketch (Adafruit_BME680 API, sequential
  heater setpoints 200/250/300/350 °C, 115200 baud CSV output).
- `example_output.csv` — three example serial lines for parser testing.
- Python adapter: `../../sensor_hardware.py` (`parse_serial_line`,
  `to_feature_vector`, `detect_device`, `read_example_csv`).

**Status:** documentation + firmware + parser only. No physical sensor was
connected during this build. Real Sensor Mode is disabled until a device is
detected and verified, and a hardware classifier must be trained on real
labelled recordings — the simulated model must not be reused for hardware.
