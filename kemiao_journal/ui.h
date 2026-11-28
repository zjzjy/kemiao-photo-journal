#pragma once
#include <cstdint>
#include "journal.h"

enum class KmPage : uint8_t { Home, Stats };
enum class KmAnim : uint8_t { None, Stamp, Undo, UndoFail, Checkin, Unlock, Wash, Grumpy, WakeDay, LowBatt, Milestone };

struct UiInput {
  JournalState js;
  uint32_t today;
  bool dateKnown;
  bool realTime;
  int hour;
  int minute;
  bool night;
  int batteryPct;
  bool netOn;
  const char* netIp;
};

namespace ui {
  void begin();
  void setInput(const UiInput& in);
  void setPage(KmPage p);
  KmPage page();
  void play(KmAnim a, uint8_t lvl = 0);
  bool animating();
  void markDirty();
  void setPaused(bool paused);
  void update();
  uint32_t fps();
}