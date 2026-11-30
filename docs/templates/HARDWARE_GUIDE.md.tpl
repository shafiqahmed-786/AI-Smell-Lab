# Hardware guide - BME688 + ESP32

> **Status: nothing here has been run on physical hardware.** The firmware was not compiled; the parser and recorder were tested against a simulated device and fake serial ports only. The official Bosch BME688 documentation and the BSEC2/BME68x libraries could not be consulted (no network in the authoring sandbox) - see *Open items*.

## What a BME688 provides
Temperature, humidity, pressure and a metal-oxide gas **resistance** measured while a heater plate is held at a chosen temperature. One heater sweep over {200, 250, 300, 350} °C gives **four time-multiplexed readings from one sensing element** - they are correlated views, **not eight independent sensor channels**. The 8-channel simulator and real recordings therefore use different representations and are never mixed.

## Wiring (ESP32 DevKit, I²C)
| BME688 | ESP32 |
|---|---|
| VIN/VCC | 3V3 |
| GND | GND |
| SDA | GPIO21 |
| SCL | GPIO22 |
Address 0x76 or 0x77 (the sketch tries both). Check your breakout's voltage/pull-up documentation.

## Firmware v2 (`hardware/bme688_esp32/firmware_v2/firmware_v2.ino`)
Arduino IDE / PlatformIO with `Adafruit BME680 Library` (+ `Adafruit Unified Sensor`). Output at 115200 baud:
```
META,fw=2.0.0;device=ESP32+BME688;heater_ms=150;profile=200/250/300/350;lib=Adafruit_BME680
D2,<seq>,<t_ms>,<temp_C>,<hum_%>,<press_hPa>,<g200>,<g250>,<g300>,<g350>,<status_hex>*<CRC8>
```
`status` bit *i* = heater step *i* failed (gas = -1). CRC8: polynomial 0x07, init 0, over the text before `*`. The v1 firmware/adapter remain in `legacy/`.

## Acquisition tool
```bash
pip install pyserial
python -m smell_lab.cli ports
python -m smell_lab.cli record --port COM5 --sample-id coffee_a01 --label Coffee --cycles 120 --notes "30 min warm-up, clean-air baseline first"
python -m smell_lab.cli record --simulate --sample-id demo --label Test      # dry run: never counts as real data
python -m smell_lab.cli hardware-status --recordings recordings
```
Each session writes `<session>_<sample>.csv` (host UTC timestamp, device ms, sequence, temperature, humidity, pressure, 4 gas resistances, `valid`, `issues`) and `.meta.json` (sample id, label, heater profile, firmware, device, baseline if recorded, counters for rows / invalid / garbled / timeouts / disconnects / sequence gaps). Missing readings and invalid lines are counted, never silently dropped; a disconnect triggers up to 3 reconnects; repeated timeouts stop the session cleanly with the partial CSV preserved.

## Modes
1. **Simulation** - the default; `smell_lab.enose`.
2. **Hardware acquisition** - `record` above.
3. **Real-sensor training** - `readiness.real_classification_enabled` must pass: ≥3 classes with ≥60 valid cycles in ≥3 independent sessions each, recordings on ≥2 distinct days, ≥90% valid rows, **and** a session-held-out evaluation file. Until then the Hardware Lab shows classification as DISABLED. Simulated-device sessions never count.

## Validation checklist (when hardware is available)
- [ ] Firmware compiles; `ERR`-free start-up; `META` line seen.
- [ ] Sensor warm-up/burn-in per Bosch guidance before recording (value not verified here).
- [ ] 20+ minutes of clean-air baseline; record drift of each heater step; store baseline in session metadata.
- [ ] Unplug/replug USB mid-session: recorder reconnects; sequence gaps counted.
- [ ] Inject a bad line (bump a character): garbled counter increments.
- [ ] Repeat each class in ≥3 separate sessions on ≥2 days; randomise sample order; include clean-air blanks between samples.
- [ ] Log room temperature/humidity; test humidity sensitivity explicitly.
- [ ] Hold out whole **sessions** (not rows) for evaluation; report per-class recall and confusion matrix with intervals.
- [ ] Measure unknown/novel odors to evaluate abstention for real.
- [ ] Only then write the session-held-out evaluation file and re-run `hardware-status`.

## Open items (not done in this build)
- Read the official BME688 datasheet and Bosch BSEC2 / BME68x heater-profile documentation; compare the Adafruit-library timing with Bosch's recommended parallel/sequential modes and confirm the 150 ms / 200-350 °C profile is appropriate.
- Confirm plausible gas-resistance bounds used by the validator (`GAS_RANGE_OHM`) against the datasheet.
- Compile and flash the sketch; verify CRC agreement between firmware and `protocol.crc8` on real lines.
