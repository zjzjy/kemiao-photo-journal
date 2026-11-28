#include <M5Unified.h>
#include "config.h"
#include "clock.h"
#include "journal.h"
#include "store.h"
#include "ui.h"
#include "sound.h"
#include "motion.h"
#include "selftest.h"
#include "history.h"
#include "net.h"

static JournalState gState{};
static char gLine[64];
static size_t gLineLen = 0;
static int gBatt = 100;
static bool gLowBattDone = false;
static bool gALong = false;
static bool gBLong = false;
static uint32_t gAPress = 0;
static uint32_t gBPress = 0;
static uint32_t gLastInput = 0;
static uint32_t gLastSeenDate = 0;
static bool gSuppressA = false;
static bool gSuppressB = false;
static bool gDimmed = false;
static bool gScreenOff = false;

static void handleLine(char* cmd);
static void pollSerial();
static void wakeWebScreen();

static int batteryPercent() {
  int32_t p = M5.Power.getBatteryLevel();
  if (p >= 0 && p <= 100) gBatt = (int)p;
  return gBatt;
}

static bool validSimDate(uint32_t d) {
  if (d == 0) return true;
  uint32_t y = d / 10000, m = (d / 100) % 100, day = d % 100;
  if (y < 2000 || y > 2099 || m < 1 || m > 12 || day < 1) return false;
  static const uint8_t daysIn[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  uint8_t maxDay = daysIn[m - 1];
  if (m == 2 && ((y % 4 == 0 && y % 100 != 0) || y % 400 == 0)) maxDay = 29;
  return day <= maxDay;
}

static void refreshUi() {
  UiInput in;
  in.js = gState;
  in.today = kclock::date();
  in.dateKnown = kclock::timeKnown();
  int h = kclock::hour();
  in.realTime = (h >= 0);
  in.hour = (h < 0) ? 0 : h;
  in.minute = (h < 0) ? 0 : kclock::minute();
  in.night = kclock::isNight();
  in.batteryPct = batteryPercent();
  in.netOn = net::active();
  in.netIp = net::ip();
  ui::setInput(in);
}

static void checkBattery() {
  int p = batteryPercent();
  if (p < KM_LOW_BATT_PCT && !gLowBattDone) {
    gLowBattDone = true;
    ui::play(KmAnim::LowBatt);
    sound::lowBattery();
  }
}

static StampResult doStamp() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  StampResult r = journal::stamp(gState, today, known);
  store::save(gState);
  if (known) hist::record(today);

  bool milestone = (r.event == JournalEvent::CheckedIn &&
                    (gState.streak == 3 || gState.streak == 7 || gState.streak == 30));

  if (r.unlockedLvl != 0) {
    ui::play(KmAnim::Unlock, r.unlockedLvl);
    sound::unlock();
  } else if (milestone) {
    ui::play(KmAnim::Milestone, (uint8_t)gState.streak);
    sound::milestone();
  } else if (r.event == JournalEvent::CheckedIn) {
    ui::play(KmAnim::Checkin);
    sound::checkin();
  } else if (kclock::isNight()) {
    ui::play(KmAnim::Grumpy);
    sound::grumpy();
  } else {
    ui::play(KmAnim::Stamp);
    if (gState.total > 0 && gState.total % KM_STAMP_CHIRP_EVERY == 0) sound::stamp10();
    else sound::stamp();
  }
  gLastInput = millis();
  refreshUi();
  Serial.printf("STAMP total=%u today=%d streak=%u event=%u unlock=%u\n",
                gState.total, (int)journal::shownToday(gState, today, known),
                (unsigned)journal::shownStreak(gState, today, known),
                (unsigned)r.event, (unsigned)r.unlockedLvl);
  return r;
}

static bool httpStamp(net::StampInfo& o) {
  StampResult r = doStamp();
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  o.total = gState.total;
  o.today = journal::shownToday(gState, today, known);
  o.streak = journal::shownStreak(gState, today, known);
  o.event = (uint8_t)r.event;
  o.unlock = r.unlockedLvl;
  o.milestone = (r.event == JournalEvent::CheckedIn &&
                 (gState.streak == 3 || gState.streak == 7 || gState.streak == 30));
  return true;
}

static net::HttpState httpState() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  net::HttpState s{};
  s.total = gState.total;
  s.today = journal::shownToday(gState, today, known);
  s.streak = journal::shownStreak(gState, today, known);
  s.known = known;
  return s;
}

static void doUndo() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  if (journal::undo(gState, today, known)) {
    store::save(gState);
    if (known) hist::unrecord(today);
    ui::play(KmAnim::Undo);
    sound::tear();
    Serial.printf("UNDO ok total=%u today=%d\n", gState.total,
                  (int)journal::shownToday(gState, today, known));
  } else {
    ui::play(KmAnim::UndoFail);
    sound::grumpy();
    Serial.println("UNDO none");
  }
  gLastInput = millis();
  refreshUi();
}

static void printState() {
  JournalState nvs{};
  store::load(nvs);
  Serial.printf("STATE mem last=%u today=%u total=%u streak=%u best=%u wk=0x%02X lvl=%u\n",
                gState.lastStampDate, gState.todayCount, gState.total,
                gState.streak, gState.best, gState.weekBits, gState.celebratedLvl);
  Serial.printf("STATE nvs last=%u today=%u total=%u streak=%u best=%u wk=0x%02X lvl=%u\n",
                nvs.lastStampDate, nvs.todayCount, nvs.total,
                nvs.streak, nvs.best, nvs.weekBits, nvs.celebratedLvl);
  Serial.printf("CLOCK sim=%u date=%u known=%d real=%d hour=%d night=%d\n",
                kclock::simDate(), kclock::date(), (int)kclock::timeKnown(),
                (int)kclock::hasRealTime(), kclock::hour(), (int)kclock::isNight());
  uint16_t h7[7];
  hist::lastNDays(kclock::date(), h7, 7);
  Serial.printf("HIST d0=%u d1=%u d2=%u d3=%u d4=%u d5=%u d6=%u\n",
                h7[0], h7[1], h7[2], h7[3], h7[4], h7[5], h7[6]);
  Serial.printf("SYS batt=%d chg=%d fps=%u heap=%u idle=%lus\n",
                gBatt, (int)M5.Power.getChargeState(), (unsigned)ui::fps(),
                (unsigned)ESP.getFreeHeap(),
                (unsigned long)((millis() - gLastInput) / 1000));
}

static void pollSerial() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (gLineLen) {
        gLine[gLineLen] = 0;
        handleLine(gLine);
        gLineLen = 0;
      }
    } else if (gLineLen < sizeof(gLine) - 1) {
      gLine[gLineLen++] = c;
    }
  }
}

static void handleLine(char* cmd) {
  gLastInput = millis();
  if (!strcmp(cmd, "stamp")) { doStamp(); return; }
  if (!strcmp(cmd, "undo")) { doUndo(); return; }
  if (!strcmp(cmd, "selftest")) { selftest_run(); return; }
  if (!strcmp(cmd, "state")) { printState(); return; }
  if (!strcmp(cmd, "net")) { net::debugPrint(); return; }
  if (!strcmp(cmd, "scan")) { net::scanPrint(); return; }
  if (!strcmp(cmd, "lowbatt")) { ui::play(KmAnim::LowBatt); sound::lowBattery(); return; }
  if (!strcmp(cmd, "sync")) {
    uint32_t t0 = millis();
    bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
    if (ok) store::saveSyncEpoch(kclock::lastSyncEpoch());
    Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                  (unsigned long)(millis() - t0), kclock::date());
    refreshUi();
    return;
  }
  if (!strncmp(cmd, "date ", 5)) {
    uint32_t d = (uint32_t)strtoul(cmd + 5, nullptr, 10);
    if (validSimDate(d)) {
      kclock::setSimDate(d);
      if (d != 0) gLastSeenDate = d;
      Serial.printf("DATE sim=%u known=%d\n", kclock::date(), (int)kclock::timeKnown());
      refreshUi();
    } else {
      Serial.println("ERR bad date");
    }
    return;
  }
  if (!strncmp(cmd, "hour ", 5)) {
    int h = atoi(cmd + 5);
    kclock::setSimHour(h);
    Serial.printf("HOUR sim=%d night=%d\n", kclock::hour(), (int)kclock::isNight());
    refreshUi();
    return;
  }
  if (!strcmp(cmd, "reboot")) {
    Serial.println("REBOOT");
    delay(200);
    ESP.restart();
    return;
  }
  if (!strcmp(cmd, "wipe")) {
    store::clear();
    Serial.println("WIPE ok, rebooting");
    delay(200);
    ESP.restart();
    return;
  }
  Serial.printf("ERR unknown: %s\n", cmd);
}

static void handleButtons() {
  uint32_t now = millis();
  if (gScreenOff && (M5.BtnA.wasPressed() || M5.BtnB.wasPressed())) {
    wakeWebScreen();
    gSuppressA = M5.BtnA.isPressed();
    gSuppressB = M5.BtnB.isPressed();
  }
  if (M5.BtnA.wasPressed()) {
    gAPress = now;
    gALong = false;
    gLastInput = now;
    net::wake();
  }
  if (M5.BtnA.isPressed() && !gALong && !gSuppressA && now - gAPress >= KM_UNDO_LONGPRESS_MS) {
    gALong = true;
    doUndo();
  }
  if (M5.BtnA.wasReleased()) {
    if (!gALong && !gSuppressA) doStamp();
    gSuppressA = false;
    gLastInput = now;
  }

  if (M5.BtnB.wasPressed()) {
    gBPress = now;
    gBLong = false;
    gLastInput = now;
    net::wake();
  }
  if (M5.BtnB.isPressed() && !gBLong && !gSuppressB && now - gBPress >= KM_SYNC_LONGPRESS_MS) {
    gBLong = true;
    uint32_t t0 = millis();
    bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
    if (ok) store::saveSyncEpoch(kclock::lastSyncEpoch());
    Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                  (unsigned long)(millis() - t0), kclock::date());
    if (!ok) {
      ui::play(KmAnim::Grumpy);
      sound::grumpy();
    }
    refreshUi();
  }
  if (M5.BtnB.wasReleased()) {
    if (!gBLong && !gSuppressB) {
      ui::setPage(ui::page() == KmPage::Home ? KmPage::Stats : KmPage::Home);
    }
    gSuppressB = false;
    gLastInput = now;
  }
}

static void wakeWebScreen() {
  if (!gScreenOff) return;
  gScreenOff = false;
  M5.Display.setBrightness(128);
  ui::setPaused(false);
  ui::markDirty();
}

static void sleepScreen() {
  M5.Display.setBrightness(0);
  M5.Display.sleep();
  M5.Display.waitDisplay();
  while (true) {
    M5.Power.lightSleep(500 * 1000, false);
    M5.update();
    if (M5.BtnA.isPressed() || M5.BtnB.isPressed()) break;
    motion::update();
    if (motion::strongShake()) break;
  }
  M5.Display.wakeup();
  M5.Display.waitDisplay();
  M5.Display.setBrightness(128);
  M5.Speaker.begin();
  M5.Speaker.setVolume(140);
  gDimmed = false;
  gLastInput = millis();
  gSuppressA = M5.BtnA.isPressed();
  gSuppressB = M5.BtnB.isPressed();
  gALong = true;
  gBLong = true;
  refreshUi();
  ui::markDirty();
}

static void powerIdle() {
  uint32_t idle = millis() - gLastInput;
  if (net::wants()) {
    if (!gDimmed && idle > KM_DIM_AFTER_MS) {
      gDimmed = true;
      M5.Display.setBrightness(40);
    }
    if (!gScreenOff && idle > KM_SLEEP_AFTER_MS) {
      gScreenOff = true;
      M5.Display.setBrightness(0);
      ui::setPaused(true);
    }
    return;
  }
  wakeWebScreen();
  if (!gDimmed && idle > KM_DIM_AFTER_MS) {
    gDimmed = true;
    M5.Display.setBrightness(40);
  }
  if (idle > KM_SLEEP_AFTER_MS) {
    if (M5.Power.isCharging()) {
      gLastInput = millis();
      return;
    }
    sleepScreen();
  }
}

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  Serial.begin(115200);
  M5.Display.setRotation(0);
  M5.Display.setBrightness(128);
  M5.Speaker.setVolume(140);

  store::load(gState);
  hist::begin();
  kclock::begin();
  net::begin(httpStamp, httpState);
  ui::begin();
  refreshUi();

  Serial.printf("BOOT kemiao-journal board=%d total=%u lastDate=%u\n",
                (int)M5.getBoard(), gState.total, gState.lastStampDate);
  uint32_t t0 = millis();
  bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
  if (ok) store::saveSyncEpoch(kclock::lastSyncEpoch());
  Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                (unsigned long)(millis() - t0), kclock::date());

  gLastSeenDate = kclock::date();
  gLastInput = millis();
  checkBattery();
  refreshUi();
}

void loop() {
  M5.update();
  pollSerial();
  handleButtons();

  motion::update();
  if (motion::washTriggered() && ui::page() == KmPage::Home && !ui::animating()) {
    wakeWebScreen();
    ui::play(KmAnim::Wash);
    sound::wash();
    gLastInput = millis();
  }

  net::update();
  if (net::consumeActivity()) {
    gLastInput = millis();
    wakeWebScreen();
    refreshUi();
  }

  static uint32_t lastTick = 0;
  if (millis() - lastTick >= 500) {
    lastTick = millis();
    uint32_t d = kclock::date();
    if (d != 0 && gLastSeenDate != 0 && d != gLastSeenDate) {
      if (d > gLastSeenDate) {
        ui::play(KmAnim::WakeDay);
        sound::wakeDay();
      }
      gLastSeenDate = d;
    }
    refreshUi();
  }

  static uint32_t lastBatt = 0;
  if (millis() - lastBatt >= 30000) {
    lastBatt = millis();
    checkBattery();
  }

  sound::update();
  ui::update();
  powerIdle();
  delay(2);
}