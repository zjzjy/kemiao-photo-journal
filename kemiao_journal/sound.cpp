#include "sound.h"
#include <Arduino.h>
#include <M5Unified.h>

namespace {
struct KmNote { uint16_t hz; uint16_t ms; uint16_t gapMs; };

const KmNote SEQ_STAMP[]   = {{180, 50, 0}, {120, 40, 0}};
const KmNote SEQ_STAMP10[] = {{180, 50, 20}, {120, 40, 10}, {2093, 70, 0}};
const KmNote SEQ_MILESTONE[] = {{1047, 80, 25}, {1319, 80, 25}, {1568, 80, 25}, {2093, 140, 0}};
const KmNote SEQ_CHECKIN[] = {{2093, 70, 40}, {2637, 100, 0}};
const KmNote SEQ_TEAR[]    = {{1200, 30, 10}, {900, 30, 10}, {600, 40, 0}};
const KmNote SEQ_UNLOCK[]  = {{523, 90, 40}, {659, 90, 40}, {784, 90, 40}, {1047, 180, 0}};
const KmNote SEQ_WASH[]    = {{3000, 90, 50}, {2500, 90, 50}, {2100, 90, 50}, {1700, 90, 60}, {1300, 120, 40}, {1000, 160, 0}};
const KmNote SEQ_GRUMPY[]  = {{150, 120, 0}};
const KmNote SEQ_WAKE[]    = {{1319, 60, 30}, {1760, 80, 0}};
const KmNote SEQ_LOWBATT[] = {{880, 80, 60}, {880, 80, 0}};

const KmNote* s_seq = nullptr;
uint8_t s_len = 0;
uint8_t s_idx = 0;
uint32_t s_nextAt = 0;

void start(const KmNote* seq, uint8_t len) {
  s_seq = seq;
  s_len = len;
  s_idx = 0;
  s_nextAt = millis();
}
}  // namespace

void sound::stamp() { start(SEQ_STAMP, 2); }
void sound::stamp10() { start(SEQ_STAMP10, 3); }
void sound::milestone() { start(SEQ_MILESTONE, 4); }
void sound::checkin() { start(SEQ_CHECKIN, 2); }
void sound::tear() { start(SEQ_TEAR, 3); }
void sound::unlock() { start(SEQ_UNLOCK, 4); }
void sound::wash() { start(SEQ_WASH, 6); }
void sound::grumpy() { start(SEQ_GRUMPY, 1); }
void sound::wakeDay() { start(SEQ_WAKE, 2); }
void sound::lowBattery() { start(SEQ_LOWBATT, 2); }

void sound::update() {
  if (!s_seq || s_idx >= s_len) return;
  uint32_t now = millis();
  if ((int32_t)(now - s_nextAt) < 0) return;
  const KmNote& n = s_seq[s_idx];
  if (n.hz) M5.Speaker.tone(n.hz, n.ms);
  s_nextAt = now + n.ms + n.gapMs;
  s_idx++;
}