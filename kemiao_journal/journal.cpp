#include "journal.h"
#include "config.h"

namespace {
int32_t daysFromCivil(int y, unsigned m, unsigned d) {
  y -= m <= 2;
  const int32_t era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = (unsigned)(y - era * 400);
  const unsigned doy = (153u * (m + (m > 2 ? -3 : 9)) + 2u) / 5u + d - 1u;
  const unsigned doe = yoe * 365u + yoe / 4u - yoe / 100u + doy;
  return era * 146097 + (int32_t)doe - 719468;
}
bool splitDate(uint32_t v, int& y, unsigned& m, unsigned& d) {
  y = (int)(v / 10000);
  m = (v / 100) % 100;
  d = v % 100;
  return y >= 2000 && y <= 2099 && m >= 1 && m <= 12 && d >= 1 && d <= 31;
}
}  // namespace

int32_t journal::dayGap(uint32_t fromDate, uint32_t toDate) {
  if (fromDate == 0 || toDate == 0) return 0;
  int y1; unsigned m1, d1; int y2; unsigned m2, d2;
  if (!splitDate(fromDate, y1, m1, d1) || !splitDate(toDate, y2, m2, d2)) return 0;
  return daysFromCivil(y2, m2, d2) - daysFromCivil(y1, m1, d1);
}

uint8_t journal::tierOf(uint32_t total) {
  uint8_t lvl = 0;
  for (uint8_t i = 0; i < KM_TIER_COUNT; i++) {
    if (total >= KM_TIERS[i]) lvl = i + 1;
  }
  return lvl;
}

uint32_t journal::nextTier(uint32_t total) {
  for (uint8_t i = 0; i < KM_TIER_COUNT; i++) {
    if (total < KM_TIERS[i]) return KM_TIERS[i];
  }
  return 0;
}

StampResult journal::stamp(JournalState& s, uint32_t today, bool dateKnown) {
  StampResult r{JournalEvent::Counted, 0};
  s.total++;
  if (dateKnown) {
    if (s.lastStampDate == 0) {
      s.lastStampDate = today;
      s.todayCount = 1;
      s.streak = 1;
      if (s.streak > s.best) s.best = s.streak;
      s.weekBits = 1;
      r.event = JournalEvent::CheckedIn;
    } else {
      int32_t gap = dayGap(s.lastStampDate, today);
      if (gap == 0) {
        s.todayCount++;
      } else if (gap < 0) {
        // 时钟回拨：只计数
      } else {
        s.streak = (gap == 1) ? (uint16_t)(s.streak + 1) : (uint16_t)1;
        if (s.streak > s.best) s.best = s.streak;
        if (gap > 7) {
          s.weekBits = 1;
        } else {
          s.weekBits = (uint8_t)(((s.weekBits << gap) | 1) & 0x7F);
        }
        s.lastStampDate = today;
        s.todayCount = 1;
        r.event = JournalEvent::CheckedIn;
      }
    }
  } else {
    r.event = JournalEvent::CountedNoDate;
  }
  uint8_t lvl = tierOf(s.total);
  if (lvl > s.celebratedLvl) {
    s.celebratedLvl = lvl;
    r.unlockedLvl = lvl;
  }
  return r;
}

bool journal::undo(JournalState& s, uint32_t today, bool dateKnown) {
  if (!dateKnown) return false;
  if (s.lastStampDate != today || s.todayCount == 0) return false;
  s.todayCount--;
  s.total--;
  return true;
}

int16_t journal::shownToday(const JournalState& s, uint32_t today, bool dateKnown) {
  if (!dateKnown) return -1;
  return (s.lastStampDate == today) ? (int16_t)s.todayCount : 0;
}

uint16_t journal::shownStreak(const JournalState& s, uint32_t today, bool dateKnown) {
  if (s.lastStampDate == 0) return 0;
  if (!dateKnown) return s.streak;
  int32_t gap = dayGap(s.lastStampDate, today);
  if (gap > 1) return 0;
  return s.streak;
}

uint16_t journal::weekDots(const JournalState& s, uint32_t today, bool dateKnown) {
  if (!dateKnown || s.lastStampDate == 0) return 0;
  int32_t gap = dayGap(s.lastStampDate, today);
  if (gap < 0) return 0;
  uint16_t out = 0;
  for (int i = 0; i <= 6; i++) {
    int32_t bit = (int32_t)i - gap;
    if (bit >= 0 && bit <= 6 && ((s.weekBits >> bit) & 1)) out |= (uint16_t)(1u << i);
  }
  return out;
}