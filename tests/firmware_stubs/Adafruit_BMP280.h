#pragma once
#include "Arduino.h"

extern bool g_bmp_present;
extern bool g_bmp_alt_present;   // present only at the alternative address
extern float g_bmp_altitude;

class Adafruit_BMP280 {
 public:
  enum sensor_mode { MODE_NORMAL };
  enum sensor_sampling { SAMPLING_X2, SAMPLING_X16 };
  enum sensor_filter { FILTER_X16 };
  enum standby_duration { STANDBY_MS_500 };
  bool begin(uint8_t address) {
    return address == 0x76 ? g_bmp_present : g_bmp_alt_present;
  }
  void setSampling(sensor_mode, sensor_sampling, sensor_sampling, sensor_filter, standby_duration) {}
  float readAltitude(float) { return g_bmp_altitude; }
};
