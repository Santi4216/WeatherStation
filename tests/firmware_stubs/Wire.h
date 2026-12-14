#pragma once
#include "Arduino.h"
class WireStub { public: void begin(int, int) {} };
extern WireStub Wire;
