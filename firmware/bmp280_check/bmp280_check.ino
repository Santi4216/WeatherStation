/*
 * BMP280 check and sea-level pressure helper.
 *
 * Reads the barometer and, from the KNOWN altitude of the place where the
 * sensor is, computes the sea-level reference pressure to use as
 * SEA_LEVEL_PRESSURE_HPA in firmware/esp32_weather_station.
 *
 * Note: the altitude printed here is computed from that same reference, so it
 * always matches KNOWN_ALTITUDE_M. It does not validate the sensor by itself.
 * Compare the local pressure with a trusted weather source to verify it.
 */
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BMP280.h>

Adafruit_BMP280 bmp;

// Altitude of the place where the sensor is being calibrated (m above sea level)
#define KNOWN_ALTITUDE_M 2558.0

void setup() {
  Serial.begin(115200);
  Serial.println(F("=== BMP280 check ==="));

  if (!bmp.begin(0x76)) {  // use 0x77 if the sensor is not detected
    Serial.println(F("Error: BMP280 not found. Check the wiring."));
    while (1);
  }

  bmp.setSampling(
    Adafruit_BMP280::MODE_NORMAL,
    Adafruit_BMP280::SAMPLING_X2,
    Adafruit_BMP280::SAMPLING_X16,
    Adafruit_BMP280::FILTER_X16,
    Adafruit_BMP280::STANDBY_MS_500);
}

void loop() {
  float temperature = bmp.readTemperature();
  float pressure = bmp.readPressure() / 100.0F;  // hPa

  // Sea-level pressure that is consistent with the known altitude
  float seaLevelPressure = bmp.seaLevelForAltitude(KNOWN_ALTITUDE_M, pressure);

  Serial.println(F("----------------------------------"));
  Serial.print("Temperature: ");
  Serial.print(temperature);
  Serial.println(" C");

  Serial.print("Local pressure: ");
  Serial.print(pressure);
  Serial.println(" hPa");

  Serial.print("Sea-level pressure for the known altitude: ");
  Serial.print(seaLevelPressure);
  Serial.println(" hPa  <- use as SEA_LEVEL_PRESSURE_HPA");

  delay(2000);
}
