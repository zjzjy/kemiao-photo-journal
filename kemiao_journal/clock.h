#pragma once
#include <cstdint>

namespace kclock {
  void begin();
  bool sync(uint32_t timeoutMs);
  bool timeKnown();
  bool hasRealTime();
  uint32_t date();
  int hour();
  int minute();
  bool isNight();
  void setSimDate(uint32_t d);
  uint32_t simDate();
  void setSimHour(int h);
  void setLastSyncEpoch(uint32_t e);
  uint32_t lastSyncEpoch();
}