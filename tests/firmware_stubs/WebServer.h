#pragma once
#include "Arduino.h"
#include <map>

typedef void (*THandlerFunction)();

class WebServer {
 public:
  std::map<std::string, THandlerFunction> routes;
  THandlerFunction notFound = nullptr;
  int lastCode = 0;
  std::string lastType, lastBody;
  std::map<std::string, std::string> lastHeaders;
  WebServer(int) {}
  void on(const char* path, THandlerFunction h) { routes[path] = h; }
  void onNotFound(THandlerFunction h) { notFound = h; }
  void begin() {}
  void handleClient() {}
  void sendHeader(const char* k, const char* v) { lastHeaders[k] = v; }
  void send(int code, const char* type, const String& body) {
    lastCode = code; lastType = type; lastBody = body.s;
  }
};
