#include "store.h"
#include <Preferences.h>
#include "config.h"

namespace {
Preferences s_prefs;
constexpr const char* NS = "kemiao";

bool validDate(uint32_t d) {
  return d == 0 || (d >= 20000101 && d <= 20991231);
}

bool validState(const JournalState& s) {
  if (!validDate(s.lastStampDate)) return false;
  if (s.todayCount > 2000) return false;
  if (s.streak > 4000 || s.best > 4000) return false;
  if (s.best < s.streak) return false;
  if (s.total < s.todayCount) return false;
  if (s.celebratedLvl > KM_TIER_COUNT) return false;
  return true;
}
}  // namespace

void store::load(JournalState& s) {
  s_prefs.begin(NS, false);
  s.lastStampDate = s_prefs.getUInt("lastStampDate", 0);
  s.todayCount = s_prefs.getUShort("todayCount", 0);
  s.total = s_prefs.getUInt("total", 0);
  s.streak = s_prefs.getUShort("streak", 0);
  s.best = s_prefs.getUShort("best", 0);
  s.weekBits = s_prefs.getUChar("weekBits", 0);
  s.celebratedLvl = s_prefs.getUChar("celebratedLvl", 0);
  if (!validState(s)) {
    s = JournalState{};
    s_prefs.clear();
  }
}

void store::save(const JournalState& s) {
  s_prefs.putUInt("lastStampDate", s.lastStampDate);
  s_prefs.putUShort("todayCount", s.todayCount);
  s_prefs.putUInt("total", s.total);
  s_prefs.putUShort("streak", s.streak);
  s_prefs.putUShort("best", s.best);
  s_prefs.putUChar("weekBits", s.weekBits);
  s_prefs.putUChar("celebratedLvl", s.celebratedLvl);
}

void store::clear() {
  s_prefs.begin(NS, false);
  s_prefs.clear();
}

void store::saveSyncEpoch(uint32_t epoch) {
  s_prefs.begin(NS, false);
  s_prefs.putUInt("lastSyncEpoch", epoch);
}

uint32_t store::loadSyncEpoch() {
  s_prefs.begin(NS, false);
  return s_prefs.getUInt("lastSyncEpoch", 0);
}