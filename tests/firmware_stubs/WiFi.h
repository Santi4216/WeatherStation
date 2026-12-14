#pragma once
#include "Arduino.h"
#define WIFI_STA 1
#define WL_CONNECTED 3
#define WL_DISCONNECTED 6

extern int g_wifi_status;
extern int g_wifi_begin_calls;

class WiFiStub {
 public:
  void mode(int) {}
  void persistent(bool) {}
  void setAutoReconnect(bool) {}
  void begin(const char*, const char*) { g_wifi_begin_calls++; }
  void disconnect(bool) {}
  int status() { return g_wifi_status; }
  IPAddress localIP() { return IPAddress(); }
};
extern WiFiStub WiFi;
