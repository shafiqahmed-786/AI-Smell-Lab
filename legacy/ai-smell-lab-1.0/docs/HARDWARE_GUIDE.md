# Hardware Guide — Bosch BME688 + ESP32 (optional extension)

The main app works with **no hardware**. This is a documented extension only.

## Parts

- Bosch BME688 breakout (I2C) — note: the firmware sketch in
  `hardware/bme688_esp32/firmware/bme688_esp32.ino` uses the Adafruit_BME680
  library API, which is compatible with BME680/BME688 breakouts for basic
  temperature/humidity/pressure/gas-resistance reads. For the full BME688
  AI features (BSEC2 / gas-index), use Bosch's BME68x-Sensor-API + BSEC2
  library instead and adapt the sketch.
- ESP32 dev board, USB cable, jumper wires.

## Wiring (I2C)

| BME688 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 21 |
| SCL | GPIO 22 |

I2C address is usually 0x77 (or 0x76 if SDO is low) — the sketch tries 0x77
and prints an error if the sensor is not found.

## Firmware

1. Install Arduino IDE + ESP32 board support + `Adafruit_BME680` library.
2. Open `hardware/bme688_esp32/firmware/bme688_esp32.ino`, select the ESP32
   board and port, upload.
3. Open Serial Monitor at 115200 baud. Output is one CSV line per ~5 s cycle:
   `timestamp_ms,temperature_c,humidity_pct,pressure_hpa,gas_200c_ohm,gas_250c_ohm,gas_300c_ohm,gas_350c_ohm`
   (see `example_output.csv`).

## Heater profiles — honest representation

The sketch measures gas resistance sequentially at heater setpoints
200 / 250 / 300 / 350 °C (Adafruit `setGasHeater(temp, duration_ms)` per
measurement). These are **four time/temperature-dependent measurements from
one sensor**, not four (or eight) independent gas sensors. The Bosch BME68x
library alternatively supports heater profiles via `setHeaterProf()` — verify
against your installed library version before relying on either API; the
setpoints are used only if the selected API supports them.

## Python integration

`sensor_hardware.py` provides:
- `parse_serial_line()` — parse/validate one CSV line (returns None if invalid).
- `to_feature_vector()` — log10 gas resistance per heater profile.
- `detect_device()` — reports availability; Real Sensor Mode stays
  **disabled** until a device is detected and its configuration verified.
- `read_example_csv()` — load `example_output.csv` for testing the parser.

## Training a hardware classifier (required before any real claim)

1. Record labelled sniffs for each of the six smells (many repeats, varied
   humidity/temperature, multiple days).
2. Build features from the heater-profile readings (do **not** reuse the
   simulated 8-channel model — it was trained on simulated data).
3. Train/evaluate a classifier on real recordings only, with a held-out day
   as test set, and add an "unknown / uncertain" outcome for unseen smells.

## Troubleshooting

- `BME680 not found` → check wiring, 3V3 (not 5V), and address 0x76 vs 0x77.
- Gas resistance reads -1 → heater step failed; increase heater duration.
- Noisy readings → let the sensor warm up 5–10 min; keep airflow steady.
- Readings drift over days → the BME688 needs baseline/burn-in handling;
  consult the Bosch datasheet and BSEC documentation.
