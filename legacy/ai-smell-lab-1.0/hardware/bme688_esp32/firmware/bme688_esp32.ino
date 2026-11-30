/* AI Smell Lab — BME688 + ESP32 firmware (optional hardware extension).
 * Library: Bosch BME68x-Sensor-API via the Arduino "BME68x Sensor library"
 * (by Bosch Sensortec) OR Adafruit_BME680. The BME68x library supports
 * heater profiles via bme.setHeaterProf() / forced-mode measurements at
 * custom heater temperatures; the Adafruit_BME680 library exposes a single
 * heater temperature/duration (setGasHeater) per measurement, so multiple
 * setpoints are obtained by sequential measurements, not simultaneous ones.
 * VERIFY against the installed library version before flashing: if your
 * library version lacks setHeaterProf, use the sequential setGasHeater
 * approach below (implemented here) and document the version used.
 * Heater setpoints 200/250/300/350 C are used ONLY as sequential heater
 * settings; they are NOT eight independent gas sensors.
 * Wiring (I2C): VCC->3V3, GND->GND, SDA->GPIO21, SCL->GPIO22 (ESP32 default).
 * Serial: 115200 baud, one CSV line per cycle, see example_output.csv.
 */
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME680.h>

#define SEALEVELPRESSURE_HPA (1013.25)
Adafruit_BME680 bme;
const int HEATER_TEMPS_C[4] = {200, 250, 300, 350};

void setup() {
  Serial.begin(115200);
  while (!Serial) delay(10);
  if (!bme.begin(0x77)) { Serial.println("ERR,BME680 not found, check wiring/address 0x76/0x77"); while (1) delay(1000); }
  bme.setTemperatureOversampling(BME680_OS_8X);
  bme.setHumidityOversampling(BME680_OS_2X);
  bme.setPressureOversampling(BME680_OS_4X);
  bme.setIIRFilterSize(BME680_FILTER_SIZE_3);
  Serial.println("timestamp_ms,temperature_c,humidity_pct,pressure_hpa,gas_200c_ohm,gas_250c_ohm,gas_300c_ohm,gas_350c_ohm");
}

void loop() {
  unsigned long t0 = millis();
  float gas[4];
  for (int i = 0; i < 4; i++) {
    bme.setGasHeater(HEATER_TEMPS_C[i], 150);  // temp C, duration ms
    if (!bme.performReading()) { gas[i] = -1; continue; }
    gas[i] = bme.gas_resistance;
    delay(50);
  }
  // Final reading for T/RH/P (same conditions as last heater step; record honestly)
  bme.performReading();
  Serial.print(t0); Serial.print(",");
  Serial.print(bme.temperature, 2); Serial.print(",");
  Serial.print(bme.humidity, 2); Serial.print(",");
  Serial.print(bme.pressure / 100.0, 2);
  for (int i = 0; i < 4; i++) { Serial.print(","); Serial.print(gas[i], 1); }
  Serial.println();
  delay(5000);
}
