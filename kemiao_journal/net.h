#pragma once
#include <cstdint>

namespace net {
  struct StampInfo {
    uint32_t total;
    int16_t today;
    uint16_t streak;
    uint8_t event;
    uint8_t unlock;
    bool milestone;
  };

  struct HttpState {
    uint32_t total;
    int16_t today;
    uint16_t streak;
    bool known;
  };

  typedef bool (*StampFn)(StampInfo& out);
  typedef HttpState (*StateFn)();

  void begin(StampFn stampFn, StateFn stateFn);
  bool configured();
  bool wants();
  bool active();
  void wake();
  void off();
  bool ensureConnected(uint32_t timeoutMs);
  void update();
  bool consumeActivity();
  const char* ip();
  void debugPrint();
  void scanPrint();
}