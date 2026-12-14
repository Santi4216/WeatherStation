// Test harness: compiles the real firmware sketch against the stubs and runs it.
// Usage: harness <scenario>   (scenario settings are read from environment variables)
#include "Arduino.h"
#include "WiFi.h"
#include "WebServer.h"
#include "Wire.h"
#include "SPI.h"
#include "Adafruit_BMP280.h"
#include <cstdlib>
#include <iostream>

unsigned long g_millis = 0;
int g_adc[64] = {0};
SerialStub Serial;
WiFiStub WiFi;
WireStub Wire;
int g_wifi_status = WL_CONNECTED;
int g_wifi_begin_calls = 0;
bool g_bmp_present = true;
bool g_bmp_alt_present = false;
float g_bmp_altitude = 2558.0f;

#include FIRMWARE_INO   // the sketch under test, included as a translation unit

static double env(const char* name, double fallback) {
  const char* v = std::getenv(name);
  return v ? std::atof(v) : fallback;
}

int main() {
  g_adc[35] = (int)env("ADC_LIGHT", 2048);
  g_adc[33] = (int)env("ADC_PT100", 1000);
  g_adc[34] = (int)env("ADC_WIND", 0);
  g_bmp_present = env("BMP_PRESENT", 1) != 0;
  g_bmp_alt_present = env("BMP_ALT_PRESENT", 0) != 0;
  g_bmp_altitude = (float)env("BMP_ALTITUDE", 2558.0);
  g_wifi_status = env("WIFI_OK", 1) != 0 ? WL_CONNECTED : WL_DISCONNECTED;
  int loops = (int)env("LOOPS", 5);

  setup();
  for (int i = 0; i < loops; i++) {
    g_millis += 100;
    loop();
  }

  server.routes["/data"]();
  std::string data = server.lastBody;
  int dataCode = server.lastCode;
  std::string dataType = server.lastType;
  std::string cors = server.lastHeaders["Access-Control-Allow-Origin"];
  server.routes["/"]();
  std::string root = server.lastBody;
  server.notFound();
  int notFoundCode = server.lastCode;

  std::cout << "DATA_CODE=" << dataCode << "\n";
  std::cout << "DATA_TYPE=" << dataType << "\n";
  std::cout << "CORS=" << cors << "\n";
  std::cout << "NOTFOUND_CODE=" << notFoundCode << "\n";
  std::cout << "WIFI_BEGIN_CALLS=" << g_wifi_begin_calls << "\n";
  std::cout << "DATA=" << data << "\n";
  std::cout << "ROOT_HAS_NO_DATA=" << (root.find("no data") != std::string::npos ? 1 : 0) << "\n";
  std::cout << "ROOT_HAS_SPANISH=" << (root.find("Estaci") != std::string::npos ? 1 : 0) << "\n";
  std::cout << "SERIAL_BEGIN_OK=" << (Serial.log.find("System ready") != std::string::npos ? 1 : 0) << "\n";
  std::cout << "SERIAL_HAS_NODATA=" << (Serial.log.find("Altitude: no data") != std::string::npos ? 1 : 0) << "\n";
  return 0;
}
