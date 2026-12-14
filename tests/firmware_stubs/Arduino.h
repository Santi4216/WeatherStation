// Minimal Arduino/ESP32 core stub used to compile the firmware on a PC (tests only).
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <map>

// Arduino-ESP32 exposes the C math functions globally.
using std::isnan;
using std::isinf;

#define INPUT 0x01
#define HEX 16
#define DEC 10
#define ADC_11db 3
#define constrain(amt, low, high) ((amt) < (low) ? (low) : ((amt) > (high) ? (high) : (amt)))

// ---- controllable fake hardware state (set by the test harness) ----
extern unsigned long g_millis;
extern int g_adc[64];

inline unsigned long millis() { return g_millis; }
inline void delay(unsigned long) {}
inline void delayMicroseconds(unsigned int) {}
inline void pinMode(int, int) {}
inline int analogRead(int pin) { return g_adc[pin]; }
inline void analogSetAttenuation(int) {}

class String {
 public:
  std::string s;
  String() {}
  String(const char* c) : s(c) {}
  String(const std::string& c) : s(c) {}
  String(int v) : s(std::to_string(v)) {}
  String(unsigned long v) : s(std::to_string(v)) {}
  String(float v, int decimals = 2) {
    char buf[64];
    std::snprintf(buf, sizeof buf, "%.*f", decimals, (double)v);
    s = buf;
  }
  String& operator+=(const String& o) { s += o.s; return *this; }
  String& operator+=(const char* o) { s += o; return *this; }
  const char* c_str() const { return s.c_str(); }
};
inline String operator+(const String& a, const String& b) { return String(a.s + b.s); }
inline String operator+(const String& a, const char* b) { return String(a.s + b); }
inline String operator+(const char* a, const String& b) { return String(std::string(a) + b.s); }

class IPAddress {
 public:
  String toString() const { return String("192.168.1.50"); }
};

class SerialStub {
 public:
  std::string log;
  void begin(long) {}
  void print(const char* v) { log += v; }
  void print(const String& v) { log += v.s; }
  void print(const IPAddress& v) { log += v.toString().s; }
  void print(int v, int = DEC) { log += std::to_string(v); }
  void print(unsigned long v, int = DEC) { log += std::to_string(v); }
  void print(float v, int d = 2) { log += String(v, d).s; }
  void println() { log += "\n"; }
  void println(const char* v) { print(v); log += "\n"; }
  void println(const String& v) { print(v); log += "\n"; }
  void println(const IPAddress& v) { print(v); log += "\n"; }
  void println(int v, int b = DEC) { print(v, b); log += "\n"; }
  void println(unsigned long v, int b = DEC) { print(v, b); log += "\n"; }
  void println(float v, int d = 2) { print(v, d); log += "\n"; }
};
extern SerialStub Serial;
