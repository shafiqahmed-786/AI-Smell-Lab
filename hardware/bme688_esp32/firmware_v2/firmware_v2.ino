// AI Smell Lab - BME688/ESP32 acquisition firmware v2.0.0
// STATUS: written for the v2 serial protocol (see smell_lab/hardware/protocol.py). NOT compiled and NOT run on hardware.
// Uses the Adafruit_BME680 library (BME688 is largely register-compatible for basic forced readings).
// For Bosch's official BSEC2 / BME68x heater-profile tooling see docs/HARDWARE_GUIDE.md ("open items").
//
// Output lines (115200 baud):
//   META,fw=...;device=...;heater_ms=...;profile=...
//   D2,<seq>,<t_ms>,<temp_C>,<hum_%>,<press_hPa>,<g200>,<g250>,<g300>,<g350>,<status_hex>*<CRC8 hex>
//   ERR,<message>
// status bit i set => heater step i failed (gas value is -1). CRC8: poly 0x07, init 0, over the text before '*'.
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME680.h>

static const uint8_t N_STEPS = 4;
static const uint16_t HEATER_TEMPS_C[N_STEPS] = {200, 250, 300, 350};
static const uint16_t HEATER_MS = 150;
static const uint32_t SEMVER_SEQ_START = 0;

Adafruit_BME680 bme(&Wire);
uint32_t seq = SEMVER_SEQ_START;

uint8_t crc8(const char *s) {
  uint8_t crc = 0;
  while (*s) {
    crc ^= (uint8_t)*s++;
    for (uint8_t i = 0; i < 8; i++) crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1);
  }
  return crc;
}

bool beginSensor() {
  if (bme.begin(0x76)) return true;
  if (bme.begin(0x77)) return true;
  return false;
}

void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) { delay(10); }
  Wire.begin();  // ESP32 DevKit default: SDA=GPIO21, SCL=GPIO22
  if (!beginSensor()) {
    Serial.println("ERR,BME68x not found on I2C 0x76/0x77");
    while (true) { delay(2000); Serial.println("ERR,BME68x not found on I2C 0x76/0x77"); }
  }
  bme.setTemperatureOversampling(BME680_OS_8X);
  bme.setHumidityOversampling(BME680_OS_2X);
  bme.setPressureOversampling(BME680_OS_4X);
  bme.setIIRFilterSize(BME680_FILTER_SIZE_3);
  Serial.println("META,fw=2.0.0;device=ESP32+BME688;heater_ms=150;profile=200/250/300/350;lib=Adafruit_BME680");
}

void loop() {
  float temp = NAN, hum = NAN, press = NAN;
  float gas[N_STEPS];
  uint8_t status = 0;
  bool envCaptured = false;
  for (uint8_t i = 0; i < N_STEPS; i++) {
    bme.setGasHeater(HEATER_TEMPS_C[i], HEATER_MS);
    if (!bme.performReading()) {
      status |= (uint8_t)(1u << i);
      gas[i] = -1.0f;
      continue;
    }
    gas[i] = bme.gas_resistance;
    if (!envCaptured) {  // environment from the first successful step of the cycle
      temp = bme.temperature;
      hum = bme.humidity;
      press = bme.pressure / 100.0f;
      envCaptured = true;
    }
  }
  char body[160];
  snprintf(body, sizeof(body), "D2,%lu,%lu,%.2f,%.2f,%.2f,%.1f,%.1f,%.1f,%.1f,%x",
           (unsigned long)seq, (unsigned long)millis(), temp, hum, press, gas[0], gas[1], gas[2], gas[3], status);
  char line[176];
  snprintf(line, sizeof(line), "%s*%02X", body, crc8(body));
  Serial.println(line);
  seq++;
  delay(1000);
}
