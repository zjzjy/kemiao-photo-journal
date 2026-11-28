#include "selftest.h"
#include <Arduino.h>
#include "journal.h"

static int s_pass = 0;
static int s_fail = 0;

#define CHECK(cond, msg) do { \
  if (cond) { s_pass++; } else { s_fail++; Serial.printf("FAIL [%s] line %d\n", msg, __LINE__); } \
} while (0)

int selftest_run() {
  s_pass = 0;
  s_fail = 0;

  { // 1. 首日打卡
    JournalState s{};
    StampResult r = journal::stamp(s, 20261128, true);
    CHECK(r.event == JournalEvent::CheckedIn, "first checkin event");
    CHECK(s.streak == 1 && s.best == 1 && s.todayCount == 1 && s.total == 1, "first counts");
    CHECK(s.weekBits == 0x01, "first weekBits");
    CHECK(s.lastStampDate == 20261128, "first lastStampDate");
  }
  { // 2. 同日再盖不重复打卡
    JournalState s{};
    journal::stamp(s, 20261128, true);
    StampResult r = journal::stamp(s, 20261128, true);
    CHECK(r.event == JournalEvent::Counted, "same day event");
    CHECK(s.todayCount == 2 && s.total == 2 && s.streak == 1, "same day counts");
    CHECK(s.weekBits == 0x01, "same day weekBits");
  }
  { // 3. 连续 +1
    JournalState s{};
    journal::stamp(s, 20261128, true);
    StampResult r = journal::stamp(s, 20261129, true);
    CHECK(r.event == JournalEvent::CheckedIn, "next day checkin");
    CHECK(s.streak == 2 && s.best == 2 && s.todayCount == 1, "next day counts");
    CHECK(s.weekBits == 0x03, "next day weekBits");
  }
  { // 4. 断 2 天后重计
    JournalState s{};
    journal::stamp(s, 20261128, true);
    journal::stamp(s, 20261129, true);
    journal::stamp(s, 20261202, true); // gap=3
    CHECK(s.streak == 1, "gap3 streak reset");
    CHECK(s.weekBits == 0x19, "gap3 weekBits");
  }
  { // 5. 断 8 天清零
    JournalState s{};
    journal::stamp(s, 20261101, true);
    journal::stamp(s, 20261109, true); // gap=8
    CHECK(s.streak == 1, "gap8 streak reset");
    CHECK(s.weekBits == 0x01, "gap8 weekBits");
  }
  { // 6. 撤销同日
    JournalState s{};
    journal::stamp(s, 20261128, true);
    journal::stamp(s, 20261128, true);
    CHECK(journal::undo(s, 20261128, true), "undo1 ok");
    CHECK(s.total == 1 && s.todayCount == 1, "undo1 counts");
    CHECK(journal::undo(s, 20261128, true), "undo2 ok");
    CHECK(s.total == 0 && s.todayCount == 0, "undo2 counts");
    CHECK(!journal::undo(s, 20261128, true), "undo floor");
    CHECK(s.streak == 1 && s.weekBits == 0x01 && s.lastStampDate == 20261128, "undo keeps checkin");
  }
  { // 7. 非同日不可撤销
    JournalState s{};
    journal::stamp(s, 20261128, true);
    CHECK(!journal::undo(s, 20261129, true), "undo wrong day");
    CHECK(s.total == 1 && s.todayCount == 1, "undo wrong day counts");
  }
  { // 8. 日期未知降级
    JournalState s{};
    StampResult r = journal::stamp(s, 0, false);
    CHECK(r.event == JournalEvent::CountedNoDate, "unknown event");
    CHECK(s.total == 1 && s.todayCount == 0 && s.lastStampDate == 0, "unknown counts");
    CHECK(journal::shownToday(s, 0, false) == -1, "unknown today ?");
    CHECK(!journal::undo(s, 0, false), "unknown undo disabled");
  }
  { // 9. 从未校时后注入日期
    JournalState s{};
    journal::stamp(s, 0, false);
    StampResult r = journal::stamp(s, 20261128, true);
    CHECK(r.event == JournalEvent::CheckedIn, "recover checkin");
    CHECK(s.streak == 1 && s.todayCount == 1, "recover counts");
  }
  { // 10. 断签显示
    JournalState s{};
    journal::stamp(s, 20261128, true);
    s.streak = 5;
    CHECK(journal::shownStreak(s, 20261130, true) == 0, "stale streak shows 0");
    CHECK(journal::shownStreak(s, 20261129, true) == 5, "alive streak shows 5");
    CHECK(journal::shownToday(s, 20261129, true) == 0, "today derives 0");
    CHECK(journal::shownToday(s, 20261128, true) == 1, "today derives count");
  }
  { // 11. 档位
    CHECK(journal::tierOf(0) == 0 && journal::tierOf(9) == 0, "tier 0");
    CHECK(journal::tierOf(10) == 1 && journal::tierOf(50) == 2, "tier 1-2");
    CHECK(journal::tierOf(200) == 3 && journal::tierOf(1000) == 5, "tier 3-5");
    CHECK(journal::nextTier(9) == 10 && journal::nextTier(1000) == 0, "nextTier");
  }
  { // 12. 解锁只庆祝一次
    JournalState s{};
    for (int i = 0; i < 9; i++) journal::stamp(s, 20261128, true);
    StampResult r = journal::stamp(s, 20261128, true);
    CHECK(r.unlockedLvl == 1, "unlock at 10");
    CHECK(s.celebratedLvl == 1, "celebrated set");
    StampResult r2 = journal::stamp(s, 20261128, true);
    CHECK(r2.unlockedLvl == 0, "no repeat unlock");
  }
  { // 13. 7 点点阵
    JournalState s{};
    s.lastStampDate = 20261128;
    s.weekBits = 0x05; // 28 与 26 打卡
    CHECK(journal::weekDots(s, 20261130, true) == 0b010100, "weekDots gap2");
    CHECK(journal::weekDots(s, 20261130, false) == 0, "weekDots unknown");
  }
  { // 14. 跨月/跨年日期差
    CHECK(journal::dayGap(20260228, 20260301) == 1, "gap feb-mar");
    CHECK(journal::dayGap(20261231, 20270101) == 1, "gap year");
    CHECK(journal::dayGap(20261128, 20261128) == 0, "gap same");
  }
  { // 15. 时钟回拨只计数
    JournalState s{};
    journal::stamp(s, 20261128, true);
    StampResult r = journal::stamp(s, 20261120, true);
    CHECK(r.event == JournalEvent::Counted, "backward event");
    CHECK(s.total == 2 && s.todayCount == 1 && s.lastStampDate == 20261128, "backward no date change");
  }

  Serial.printf("SELFTEST pass=%d fail=%d\n", s_pass, s_fail);
  return s_fail;
}