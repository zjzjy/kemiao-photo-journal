#include "history.h"
#include <Arduino.h>
#include <Preferences.h>
#include "config.h"

namespace {
Preferences s_prefs;
constexpr const char* NS = "kemiao";
constexpr const char* KEY = "hist";

struct Slot {
  uint32_t date;
  uint16_t count;
  uint16_t pad;
};
Slot s_slots[KM_HIST_DAYS];
bool s_loaded = false;

int32_t daysFromCivil(int y, unsigned m, unsigned d) {
  y -= m <= 2;
  const int32_t era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = (unsigned)(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + (int32_t)doe;
}

int32_t dateToDays(uint32_t date) {
  return daysFromCivil((int)(date / 10000), (date / 100) % 100, date % 100);
}

bool validDate(uint32_t d) {
  return d >= 20000101 && d <= 20991231;
}

void save() {
  s_prefs.putBytes(KEY, s_slots, sizeof(s_slots));
}
}  // namespace

void hist::begin() {
  memset(s_slots, 0, sizeof(s_slots));
  s_prefs.begin(NS, false);
  size_t len = s_prefs.getBytesLength(KEY);
  if (len == sizeof(s_slots)) {
    s_prefs.getBytes(KEY, s_slots, sizeof(s_slots));
    for (auto& s : s_slots) {
      if (s.date != 0 && !validDate(s.date)) s.date = 0;
      if (s.date == 0) s.count = 0;
      if (s.count > 2000) s.count = 2000;
    }
  }
  s_loaded = true;
}

void hist::record(uint32_t date) {
  if (!s_loaded || !validDate(date)) return;
  int32_t key = dateToDays(date);
  int empty = -1, oldest = 0;
  int32_t oldestDays = INT32_MAX;
  for (int i = 0; i < KM_HIST_DAYS; i++) {
    if (s_slots[i].date == date) {
      if (s_slots[i].count < 2000) s_slots[i].count++;
      save();
      return;
    }
    if (s_slots[i].date == 0) {
      if (empty < 0) empty = i;
    } else {
      int32_t dd = dateToDays(s_slots[i].date);
      if (dd < oldestDays) {
        oldestDays = dd;
        oldest = i;
      }
    }
  }
  int idx = (empty >= 0) ? empty : oldest;
  s_slots[idx].date = date;
  s_slots[idx].count = 1;
  for (auto& s : s_slots) {
    if (s.date != 0 && key - dateToDays(s.date) >= KM_HIST_DAYS) {
      s.date = 0;
      s.count = 0;
    }
  }
  save();
}

void hist::unrecord(uint32_t date) {
  if (!s_loaded) return;
  for (auto& s : s_slots) {
    if (s.date == date) {
      if (s.count > 0) s.count--;
      save();
      return;
    }
  }
}

void hist::lastNDays(uint32_t today, uint16_t* out, uint8_t n) {
  for (uint8_t k = 0; k < n; k++) out[k] = 0;
  if (!validDate(today)) return;
  int32_t key = dateToDays(today);
  for (int i = 0; i < KM_HIST_DAYS; i++) {
    if (s_slots[i].date == 0) continue;
    int32_t diff = key - dateToDays(s_slots[i].date);
    if (diff >= 0 && diff < n) out[diff] = s_slots[i].count;
  }
}