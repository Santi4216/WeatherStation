/*
 * =====================================================================
 * WEATHER STATION - ESP32 FIRMWARE
 * Universidad Militar Nueva Granada - course "Sensors and Laboratory"
 * =====================================================================
 *
 * Team:
 * - Karol Daniela Mosquera
 * - David Santiago García Suárez
 * - Santiago Rubiano Garzón
 *
 * Description:
 * Reads four sensors and publishes the readings over WiFi as JSON
 * (HTTP GET /data), plus a small HTML status page (GET /).
 *
 *   1. Light intensity   (analog sensor)            GPIO 35
 *   2. Temperature       (Pt100, voltage reading)   GPIO 33
 *   3. Wind speed        (anemometer, analog mV)    GPIO 34
 *   4. Altitude          (BMP280 barometer, I2C)    SDA 21 / SCL 22
 *
 * A reading that cannot be obtained is published as null, never as 0.
 *
 * Pt100 calibration (two points): 18 C -> 0.34 V, 20 C -> 0.39 V
 * Linear equation: T(C) = 40 * V + 4.4  (validated only between 18 and 20 C)
 *
 * Setup: copy secrets.example.h to secrets.h and set your WiFi credentials.
 * =====================================================================
 */

// ==================== LIBRARIES ====================
#include <WiFi.h>
#include <WebServer.h>
#include <Wire.h>
#include <SPI.h>
#include <Adafruit_BMP280.h>   // Barometer

#include "secrets.h"           // WIFI_SSID and WIFI_PASSWORD (not committed)

// ==================== WIFI ====================
// Station mode: the ESP32 joins your WiFi network.
const char* ssid = WIFI_SSID;
const char* password = WIFI_PASSWORD;

WebServer server(80);
unsigned long lastWifiReconnectAttempt = 0;
const unsigned long WIFI_RECONNECT_INTERVAL = 10000;  // ms

// ==================== GPIO PINS ====================
#define PIN_LIGHT 35          // Analog light sensor
#define PIN_ANEMOMETER 34     // Anemometer (analog input, millivolts)
#define PIN_PT100 33          // Pt100 temperature sensor (analog voltage)

// I2C for the BMP280 barometer
#define I2C_SDA 21
#define I2C_SCL 22

// ==================== SENSOR OBJECTS ====================
Adafruit_BMP280 bmp;

// Pt100 calibration from analog voltage (two points):
//   18 C -> 0.34 V, 20 C -> 0.39 V
//   slope  m = (20 - 18) / (0.39 - 0.34) = 40 C/V
//   offset b = 18 - 40 * 0.34 = 4.4 C
#define PT100_SLOPE 40.0      // C per volt
#define PT100_OFFSET 4.4      // C

// ==================== KALMAN FILTER FOR THE PT100 ====================
// One-dimensional Kalman filter tuned for heavy smoothing of the temperature.
float kalman_x = 20.0;        // Estimated temperature (initial guess)
float kalman_P = 1.0;         // Estimate uncertainty
float kalman_Q = 0.0005;      // Process noise (very low: maximum smoothing)
float kalman_R = 3.0;         // Measurement noise (high: ignores sensor noise)

/**
 * One-dimensional Kalman filter step.
 * @param measurement: raw temperature measurement
 * @return: filtered temperature
 */
float kalmanFilter(float measurement) {
  // Prediction
  float x_pred = kalman_x;
  float P_pred = kalman_P + kalman_Q;

  // Update
  float K = P_pred / (P_pred + kalman_R);  // Kalman gain
  kalman_x = x_pred + K * (measurement - x_pred);
  kalman_P = (1 - K) * P_pred;

  return kalman_x;
}

// ==================== GLOBAL STATE ====================
// Latest readings. NAN means "no valid reading".
float lightIntensity = 0.0;   // % (0-100)
float temperature = 0.0;      // C
float windSpeed = 0.0;        // km/h
float altitude = NAN;         // m

// Timing
unsigned long lastReading = 0;
const unsigned long READ_INTERVAL = 100;  // 100 ms = 10 Hz

// Anemometer calibration table (mV -> km/h), measured on the sensor.
const int WIND_TABLE_SIZE = 21;
const float WIND_TABLE_MV[] = {10, 71, 132, 196, 260, 308.5, 357, 384.5, 412, 464, 516, 563, 610, 669, 728, 789, 850, 918, 986, 1019, 1052};
const float WIND_TABLE_KMH[] = {0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100};

// BMP280 barometer
#define BMP280_I2C_ADDRESS 0x76  // Use 0x77 if the sensor is not found
const float SEA_LEVEL_PRESSURE_HPA = 1007.2;  // Adjust to the local weather (see firmware/bmp280_check)
bool bmpInitialized = false;

// ==================== CONVERSION FUNCTIONS ====================

/**
 * Converts the anemometer voltage (mV) to wind speed (km/h) by linear
 * interpolation of the calibration table. Saturates at the table limits.
 */
float millivoltsToKmh(float millivolts) {
  if (millivolts <= WIND_TABLE_MV[0]) {
    return WIND_TABLE_KMH[0];
  }
  if (millivolts >= WIND_TABLE_MV[WIND_TABLE_SIZE - 1]) {
    return WIND_TABLE_KMH[WIND_TABLE_SIZE - 1];
  }

  for (int i = 0; i < WIND_TABLE_SIZE - 1; i++) {
    if (millivolts >= WIND_TABLE_MV[i] && millivolts <= WIND_TABLE_MV[i + 1]) {
      float mv1 = WIND_TABLE_MV[i];
      float mv2 = WIND_TABLE_MV[i + 1];
      float kmh1 = WIND_TABLE_KMH[i];
      float kmh2 = WIND_TABLE_KMH[i + 1];

      // y = y1 + (x - x1) * (y2 - y1) / (x2 - x1)
      return kmh1 + (millivolts - mv1) * (kmh2 - kmh1) / (mv2 - mv1);
    }
  }

  return WIND_TABLE_KMH[0];
}

// ==================== SENSOR READING FUNCTIONS ====================

/** Reads the light intensity. Range: 0-100 %. */
float readLightIntensity() {
  int adcValue = analogRead(PIN_LIGHT);
  return (adcValue / 4095.0) * 100.0;   // ADC 0-4095 -> 0-100 %
}

/**
 * Reads the temperature from the Pt100 analog voltage and applies the Kalman
 * filter. The result is limited to 10-50 C.
 */
float readTemperature() {
  int adcValue = analogRead(PIN_PT100);       // 12-bit ADC (0-4095)
  float voltage = (adcValue / 4095.0) * 3.3;  // 0-3.3 V

  float rawTemperature = PT100_SLOPE * voltage + PT100_OFFSET;
  float filtered = kalmanFilter(rawTemperature);

  return constrain(filtered, 10.0, 50.0);
}

/**
 * Reads the wind speed from the anemometer voltage, averaging 5 ADC samples
 * to reduce noise, and converts it with the calibration table.
 */
float readWindSpeed() {
  const int NUM_SAMPLES = 5;
  long adcSum = 0;

  for (int i = 0; i < NUM_SAMPLES; i++) {
    adcSum += analogRead(PIN_ANEMOMETER);
    delayMicroseconds(100);  // Short pause between samples
  }

  float adcAverage = adcSum / (float)NUM_SAMPLES;
  float millivolts = (adcAverage / 4095.0) * 3300.0;   // 3.3 V, 12 bits

  return millivoltsToKmh(millivolts);
}

/**
 * Reads the altitude from the BMP280 using the sea-level reference pressure.
 * Returns NAN when the sensor is not available or the reading is invalid, so
 * a failure is never reported as a real altitude. Limited to 0-3000 m.
 */
float readAltitude() {
  if (!bmpInitialized) {
    return NAN;
  }

  float value = bmp.readAltitude(SEA_LEVEL_PRESSURE_HPA);
  if (isnan(value)) {
    return NAN;
  }
  return constrain(value, 0.0, 3000.0);
}

// ==================== WEB SERVER ====================

/** Formats a float as a JSON number, or "null" when it is not a valid number. */
String jsonNumber(float value, int decimals) {
  if (isnan(value) || isinf(value)) {
    return "null";
  }
  return String(value, decimals);
}

/**
 * GET /data - sensor readings as JSON, for example:
 * {"light":50.5,"temperature":25.2,"wind_speed":3.1,"altitude":2558.0,"uptime_ms":123456}
 * A reading that is not available is sent as null.
 */
void handleGetData() {
  String json = "{";
  json += "\"light\":" + jsonNumber(lightIntensity, 1) + ",";
  json += "\"temperature\":" + jsonNumber(temperature, 1) + ",";
  json += "\"wind_speed\":" + jsonNumber(windSpeed, 1) + ",";
  json += "\"altitude\":" + jsonNumber(altitude, 1) + ",";
  json += "\"uptime_ms\":" + String(millis());
  json += "}";

  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200, "application/json", json);
}

/** GET / - human-readable status page. */
void handleRoot() {
  String altitudeText = isnan(altitude) ? String("no data") : String(altitude, 0);

  String html = "<html><head><meta charset='UTF-8'>";
  html += "<title>UMNG Weather Station</title>";
  html += "<style>body{font-family:Arial;margin:40px;background:#0A0E1A;color:#F1F5F9;}";
  html += "h1{color:#06B6D4;}table{border-collapse:collapse;width:100%;margin-top:20px;}";
  html += "td,th{border:1px solid #30363D;padding:12px;text-align:left;}";
  html += "th{background:#0D1117;}</style></head><body>";
  html += "<h1>UMNG Weather Station</h1>";
  html += "<h3>Live data</h3>";
  html += "<table>";
  html += "<tr><th>Sensor</th><th>Value</th><th>Unit</th></tr>";
  html += "<tr><td>Light intensity</td><td>" + String(lightIntensity, 1) + "</td><td>%</td></tr>";
  html += "<tr><td>Temperature</td><td>" + String(temperature, 1) + "</td><td>&deg;C</td></tr>";
  html += "<tr><td>Wind speed</td><td>" + String(windSpeed, 1) + "</td><td>km/h</td></tr>";
  html += "<tr><td>Altitude</td><td>" + altitudeText + "</td><td>m</td></tr>";
  html += "</table>";
  html += "<p style='margin-top:30px;color:#94A3B8;'>API endpoint: <code>http://" + WiFi.localIP().toString() + "/data</code></p>";
  html += "<script>setTimeout(()=>location.reload(),2000);</script>";
  html += "</body></html>";

  server.send(200, "text/html", html);
}

/** Unknown routes. */
void handleNotFound() {
  server.send(404, "text/plain", "404: Not found");
}

// ==================== SETUP ====================
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\n\n=============================================");
  Serial.println("  WEATHER STATION - ESP32");
  Serial.println("  Universidad Militar Nueva Granada");
  Serial.println("=============================================\n");

  // Input pins
  pinMode(PIN_LIGHT, INPUT);
  pinMode(PIN_ANEMOMETER, INPUT);
  pinMode(PIN_PT100, INPUT);
  Serial.println("GPIO pins configured");

  // Full-range ADC (0-3.3 V)
  analogSetAttenuation(ADC_11db);

  // I2C
  Wire.begin(I2C_SDA, I2C_SCL);
  Serial.println("I2C initialized");

  // Pt100 (direct voltage reading)
  Serial.println("Pt100 configured (analog reading)");
  Serial.println("   Calibration: 18 C -> 0.34 V, 20 C -> 0.39 V");
  Serial.println("   Equation: T = 40*V + 4.4");

  // BMP280: try the configured address first, then the alternative one
  Serial.println("Initializing BMP280...");
  if (bmp.begin(BMP280_I2C_ADDRESS)) {
    bmpInitialized = true;
    Serial.print("   BMP280 found at 0x");
    Serial.println(BMP280_I2C_ADDRESS, HEX);
  } else {
    uint8_t alternativeAddress = (BMP280_I2C_ADDRESS == 0x76) ? 0x77 : 0x76;
    if (bmp.begin(alternativeAddress)) {
      bmpInitialized = true;
      Serial.print("   BMP280 found at 0x");
      Serial.println(alternativeAddress, HEX);
    } else {
      bmpInitialized = false;
      Serial.println("   BMP280 not found at 0x76 or 0x77: altitude will be reported as null");
    }
  }

  if (bmpInitialized) {
    bmp.setSampling(
      Adafruit_BMP280::MODE_NORMAL,     // Normal mode
      Adafruit_BMP280::SAMPLING_X2,     // Temperature oversampling
      Adafruit_BMP280::SAMPLING_X16,    // Pressure oversampling
      Adafruit_BMP280::FILTER_X16,      // IIR filter
      Adafruit_BMP280::STANDBY_MS_500   // Standby time
    );
    Serial.print("   Sea-level reference pressure: ");
    Serial.print(SEA_LEVEL_PRESSURE_HPA, 1);
    Serial.println(" hPa");
  }

  // WiFi in station (client) mode
  Serial.println("\nConfiguring WiFi...");
  WiFi.mode(WIFI_STA);
  WiFi.persistent(false);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid, password);

  Serial.print("Connecting to WiFi");
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi connected");
    Serial.print("   SSID: ");
    Serial.println(ssid);
    Serial.print("   IP: ");
    Serial.println(WiFi.localIP());
    Serial.println("   Port: 80");
  } else {
    Serial.println("\nERROR: could not connect to WiFi. Check the SSID and password in secrets.h.");
    Serial.println("The device keeps retrying in the background.");
  }

  // Web server routes
  server.on("/", handleRoot);
  server.on("/data", handleGetData);
  server.onNotFound(handleNotFound);
  server.begin();
  Serial.println("HTTP server started\n");

  Serial.println("=============================================");
  Serial.println("System ready. Open in a browser:");
  Serial.print("  http://");
  Serial.println(WiFi.localIP());
  Serial.println("=============================================\n");
}

/** Retries the WiFi connection every WIFI_RECONNECT_INTERVAL ms while disconnected (non-blocking). */
void handleWifiReconnection() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  unsigned long now = millis();
  if (now - lastWifiReconnectAttempt < WIFI_RECONNECT_INTERVAL) {
    return;
  }

  lastWifiReconnectAttempt = now;
  Serial.println("WiFi disconnected, trying to reconnect...");
  WiFi.disconnect(false);
  WiFi.begin(ssid, password);
}

// ==================== MAIN LOOP ====================
void loop() {
  handleWifiReconnection();

  // Serve HTTP requests
  server.handleClient();

  // Read the sensors every READ_INTERVAL ms (100 ms = 10 Hz)
  unsigned long now = millis();
  if (now - lastReading >= READ_INTERVAL) {
    lastReading = now;

    lightIntensity = readLightIntensity();
    temperature = readTemperature();
    windSpeed = readWindSpeed();
    altitude = readAltitude();

    // Print a summary every second (every 10 readings)
    static int counter = 0;
    counter++;
    if (counter >= 10) {
      counter = 0;
      Serial.println("--- Readings ---");
      Serial.print("Light: ");
      Serial.print(lightIntensity, 1);
      Serial.println(" %");

      Serial.print("Temperature: ");
      Serial.print(temperature, 1);
      Serial.println(" C");

      Serial.print("Wind: ");
      Serial.print(windSpeed, 1);
      Serial.println(" km/h");

      Serial.print("Altitude: ");
      if (isnan(altitude)) {
        Serial.println("no data");
      } else {
        Serial.print(altitude, 0);
        Serial.println(" m");
      }
      Serial.println();
    }
  }
}
