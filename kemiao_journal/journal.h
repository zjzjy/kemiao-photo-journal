#pragma once
#include <cstdint>

struct JournalState {
  uint32_t lastStampDate;
  uint16_t todayCount;
  uint32_t total;
  uint16_t streak;
  uint16_t best;
  uint8_t weekBits;
  uint8_t celebratedLvl;
};

enum class JournalEvent : uint8_t { Counted, CheckedIn, CountedNoDate };

struct StampResult {
  JournalEvent event;
  uint8_t unlockedLvl;
};

namespace journal {
  int32_t dayGap(uint32_t fromDate, uint32_t toDate);
  StampResult stamp(JournalState& s, uint32_t today, bool dateKnown);
  bool undo(JournalState& s, uint32_t today, bool dateKnown);
  int16_t shownToday(const JournalState& s, uint32_t today, bool dateKnown);
  uint16_t shownStreak(const JournalState& s, uint32_t today, bool dateKnown);
  uint8_t tierOf(uint32_t total);
  uint32_t nextTier(uint32_t total);
  uint16_t weekDots(const JournalState& s, uint32_t today, bool dateKnown);
}