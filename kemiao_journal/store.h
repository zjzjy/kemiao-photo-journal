#pragma once
#include <cstdint>
#include "journal.h"

namespace store {
  void load(JournalState& s);
  void save(const JournalState& s);
  void clear();
  void saveSyncEpoch(uint32_t epoch);
  uint32_t loadSyncEpoch();
}