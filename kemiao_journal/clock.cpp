#include "clock.h"
#include <Arduino.h>
#include <time.h>
#include "config.h"
#include "net.h"

namespace {
bool s_synced = false;
uint32_t s_simDate = 0;
int s_simHour = -1;
uint32_t s_lastSync = 0;

constexpr time_t KM_VALID_TIME = 1700000000; // 2023-11-15
}  // namespace

void kclock::begin() {}

bool kclock::sync(uint32_t timeoutMs) {
  if (!net::ensureConnected(timeoutMs)) return false;
  configTzTime(KM_TZ, KM_NTP1, KM_NTP2);
  time_t now = 0;
  uint32_t start = millis();
  while (millis() - start < timeoutMs) {
    now = time(nullptr);
    if (now > KM_VALID_TIME) break;
    delay(100);
  }
  if (now > KM_VALID_TIME) {
    s_synced = true;
    s_lastSync = (uint32_t)now;
    return true;
  }
  return false;
}

bool kclock::timeKnown() { return s_synced || s_simDate != 0; }
bool kclock::hasRealTime() { return s_synced; }

uint32_t kclock::date() {
  if (s_simDate != 0) return s_simDate;
  if (!s_synced) return 0;
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  return (uint32_t)(t.tm_year + 1900) * 10000u + (uint32_t)(t.tm_mon + 1) * 100u + (uint32_t)t.tm_mday;
}

int kclock::hour() {
  if (s_simHour >= 0) return s_simHour;
  if (!s_synced) return -1;
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  return t.tm_hour;
}

int kclock::minute() {
  if (s_simHour >= 0) return 0;
  if (!s_synced) return -1;
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  return t.tm_min;
}

bool kclock::isNight() {
  int h = hour();
  if (h < 0) return false;
  return h >= KM_NIGHT_START || h < KM_NIGHT_END;
}

void kclock::setSimDate(uint32_t d) { s_simDate = d; }
uint32_t kclock::simDate() { return s_simDate; }
void kclock::setSimHour(int h) { s_simHour = (h >= 0 && h <= 23) ? h : -1; }
void kclock::setLastSyncEpoch(uint32_t e) { s_lastSync = e; }
uint32_t kclock::lastSyncEpoch() { return s_lastSync; }