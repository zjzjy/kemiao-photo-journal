#pragma once
#include <cstdint>

namespace hist {
  void begin();
  void record(uint32_t date);
  void unrecord(uint32_t date);
  // out[0] = today, out[1] = yesterday, ...
  void lastNDays(uint32_t today, uint16_t* out, uint8_t n);
}