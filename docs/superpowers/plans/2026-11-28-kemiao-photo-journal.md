# 克喵拍照手账 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 M5StickS3 上实现"克喵拍照手账"v1：逐张盖章计数、按天打卡连签、成长解锁、统计页、双摇洗照片、夜间姿态与低功耗待机。

**Architecture:** Arduino sketch（`kemiao_journal/`）分模块：纯逻辑 `journal`（日期/连签/周位图/解锁）、`clock`（SNTP + 模拟日期）、`store`（NVS）、`ui`（M5Canvas 全屏双缓冲 + 精灵动画）、`sound`（合成音符序列）、`motion`（IMU 双摇）、`selftest`（串口断言套件）。所有调试走 USB 串口命令（date/stamp/undo/state/sync/selftest/reboot/wipe），跨天与断签免等待验证。

**Tech Stack:** Arduino C++ (ESP32 core 3.3.10-cn) + M5Unified/M5GFX 0.3.0；Python 3.12 + Pillow 13（素材管线）；arduino-cli 1.6.0。

## Global Constraints

- 工程目录：`C:\Users\Hanah\Desktop\AI硬件\kemiao_journal\`，sketch 主文件必须叫 `kemiao_journal.ino`（目录名 = ino 名）。
- CLI：`C:/Users/Hanah/.arduino-cli/bin/arduino-cli.exe`（不在 PATH，必须写全路径）。
- 编译参数（逐字使用）：
  - FQBN：`esp32:esp32:esp32s3`
  - board-options：`PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,USBMode=hwcdc,CDCOnBoot=cdc`
  - build-property：`build.extra_flags=-mfix-esp32-psram-cache-issue -DCORE_DEBUG_LEVEL=5`
- 目录不是 git 仓库，不初始化 git；每个任务以"编译 + 烧录 + 串口/目视验证"作为检查点，替代 commit。
- 涉及烧录时若板子未连接：暂停并请用户连接（用户 2026-11-28 明确要求"需要我连接开发板的时候叫我"）。首次连接后若一直插着，后续任务可直接烧录；若中途断开，重新请求连接。
- 串口/监控波特率 115200（USB CDC）。
- 硬件事实（已在本机库源码核实，勿改）：StickS3 BtnA=GPIO11、BtnB=GPIO12，低电平按下；屏幕 135×240（rotation 0，竖屏）；内置 I2S 扬声器/麦克风；BMI270 IMU（`M5.Imu.update()` 后 `M5.Imu.getImuData()`）。
- `M5Unified 0.3.0` 的 `M5.Power.lightSleep(us, touch_wakeup)` 支持定时唤醒；**没有 IMU 中断唤醒 API**。v1 熄屏休眠采用"定时 500ms 轮询 + A/B 按键判定 + 强摇晃判定"，不做硬件中断唤醒（与设计文档的差异，实现验收以本计划为准）。
- 精灵：96×96，RGB565，透明色键 `0xF81F`；数组按文件名生成 `spr_<name>[9216] PROGMEM`。
- NVS 命名空间 `kemiao`，键：`lastStampDate`(u32) `todayCount`(u16) `total`(u32) `streak`(u16) `best`(u16) `weekBits`(u8) `celebratedLvl`(u8) `lastSyncEpoch`(u32)。
- 解锁档：10/50/200/500/1000（`KM_TIERS`）。
- 夜间：23:00–06:00；长按撤销阈值 500ms；B 长按 800ms 重新校时；降亮 10s；熄屏休眠 60s；低电阈值 15%。
- WiFi 凭据只写在 `config.h` 占位符，由用户烧录前自行填写；**任何凭据不得写进聊天记录或计划文件**。
- UI 文案中文，字体 `fonts::efontCN_16` / `fonts::efontCN_12`。
- 主循环不得有长阻塞（手动 sync 最长 10s 属设计允许；其余 delay ≤10ms/次）。
- 所有时间与日期按 UTC+8；日期编码 `yyyymmdd`（如 20261128）。

---

## 文件结构

```
kemiao_journal/
├─ kemiao_journal.ino   # M5 初始化、主循环、按键/串口、休眠唤醒（Task 9 为最终版）
├─ config.h             # WiFi 占位符、时区、档位、阈值、颜色键
├─ clock.h/.cpp         # SNTP、模拟日期、深夜判断
├─ journal.h/.cpp       # 纯逻辑：盖章/撤销/连签/weekBits/解锁/显示派生
├─ store.h/.cpp         # NVS 读写与损坏兜底
├─ selftest.h/.cpp      # 串口断言套件（封面规则）
├─ sound.h/.cpp         # 合成音效音符序列（非阻塞）
├─ motion.h/.cpp        # IMU 双摇 + 强摇唤醒判定
├─ ui.h/.cpp            # 双页渲染、待机动画、庆祝/洗照片动画
└─ sprites.h            # 生成产物（Task 5）
tools/
├─ prep_sprite.py       # 参考图 → 96×96 透明 PNG
└─ img2rgb565.py        # PNG → sprites.h
assets/sprites/*.png    # 正式精灵源图（Task 5）
```

---

### Task 1: 工程骨架 + M0 环境冒烟

**Files:**
- Create: `kemiao_journal/config.h`
- Create: `kemiao_journal/kemiao_journal.ino`

**Interfaces:**
- Produces: 工程可编译、可烧录；屏幕显示中文标题；串口打印 `BOOT` 行；记录 COM 端口供后续任务使用。

- [ ] **Step 1: 写 config.h**

```cpp
#pragma once

// 烧录前自行填写；留空则跳过联网校时（离线降级路径）
#define KM_WIFI_SSID ""
#define KM_WIFI_PASS ""

#define KM_TZ "CST-8"
#define KM_NTP1 "ntp.aliyun.com"
#define KM_NTP2 "cn.pool.ntp.org"
#define KM_SYNC_TIMEOUT_MS 10000

#define KM_NIGHT_START 23
#define KM_NIGHT_END 6
#define KM_UNDO_LONGPRESS_MS 500
#define KM_SYNC_LONGPRESS_MS 800
#define KM_DIM_AFTER_MS 10000
#define KM_SLEEP_AFTER_MS 60000
#define KM_LOW_BATT_PCT 15

#define KM_SHAKE_G 2.2f
#define KM_SHAKE_WINDOW_MS 600
#define KM_SHAKE_COOLDOWN_MS 3000

#define KM_SPRITE_W 96
#define KM_SPRITE_H 96

static const uint32_t KM_TIERS[5] = {10, 50, 200, 500, 1000};
#define KM_TIER_COUNT 5
```

- [ ] **Step 2: 写冒烟版 kemiao_journal.ino**

```cpp
#include <M5Unified.h>
#include "config.h"

static bool gBootLogged = false;

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  Serial.begin(115200);
  M5.Display.setRotation(0);
  M5.Display.setBrightness(128);
  M5.Display.fillScreen(TFT_WHITE);
  M5.Display.setTextColor(TFT_BLACK);
  M5.Display.setFont(&fonts::efontCN_16);
  M5.Display.setTextDatum(middle_center);
  M5.Display.drawString("克喵手账", 67, 96);
  M5.Display.setFont(&fonts::efontCN_12);
  M5.Display.drawString("M0 smoke", 67, 126);
}

void loop() {
  M5.update();
  if (!gBootLogged && millis() > 2000) {
    gBootLogged = true;
    Serial.printf("BOOT kemiao-journal board=%d\n", (int)M5.getBoard());
  }
  delay(10);
}
```

- [ ] **Step 3: 编译**

Run（Git Bash，工程根目录）:

```bash
CLI="C:/Users/Hanah/.arduino-cli/bin/arduino-cli.exe"
"$CLI" compile --fqbn esp32:esp32:esp32s3 \
  --board-options "PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,USBMode=hwcdc,CDCOnBoot=cdc" \
  --build-property "build.extra_flags=-mfix-esp32-psram-cache-issue -DCORE_DEBUG_LEVEL=5" \
  "C:/Users/Hanah/Desktop/AI硬件/kemiao_journal"
```

Expected: 输出 `Sketch uses ... bytes` 且无 error；末行类似 `Used platform ...`。

- [ ] **Step 4: 请用户连接开发板（暂停点）**

发消息："现在需要把 M5StickS3 用 USB 连上电脑，连好告诉我。" 用户确认后：

```bash
"$CLI" board list
```

Expected: 出现一行带 `COMx` 的 ESP32-S3 设备。记录该端口，后续命令用 `COMx` 替换实际值（假设为 `COM5`）。

- [ ] **Step 5: 烧录并验证**

```bash
"$CLI" compile --upload -p COM5 --fqbn esp32:esp32:esp32s3 \
  --board-options "PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,USBMode=hwcdc,CDCOnBoot=cdc" \
  --build-property "build.extra_flags=-mfix-esp32-psram-cache-issue -DCORE_DEBUG_LEVEL=5" \
  "C:/Users/Hanah/Desktop/AI硬件/kemiao_journal"
```

Expected: `Connecting... Chip is ESP32-S3`、`Hash of data verified`、`Hard resetting`。

目视：屏幕白底黑字"克喵手账 / M0 smoke"。
读串口：

```bash
{ sleep 4; sleep 3; } | timeout 12 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected: 包含 `BOOT kemiao-journal board=` 一行（数字为板型枚举值即可）。

- [ ] **Step 6: 检查点**

M0 达成。若后续任何任务提示板子未连接，先暂停请用户插板。

---

### Task 2: clock 模块（校时 / 模拟日期 / 深夜判断）

**Files:**
- Create: `kemiao_journal/clock.h`
- Create: `kemiao_journal/clock.cpp`
- Modify: `kemiao_journal/kemiao_journal.ino`

**Interfaces:**
- Produces:
  - `void kclock::begin()`
  - `bool kclock::sync(uint32_t timeoutMs)`（WiFi+SNTP，成功关 WiFi；无凭据立即 false）
  - `bool kclock::timeKnown()`（真实校时或模拟日期已注入）
  - `bool kclock::hasRealTime()`（仅真实校时）
  - `uint32_t kclock::date()`（yyyymmdd；未知返回 0）
  - `int kclock::hour()` / `int kclock::minute()`（未知返回 -1）
  - `bool kclock::isNight()`（23:00–06:00；时间未知返回 false）
  - `void kclock::setSimDate(uint32_t d)` / `uint32_t kclock::simDate()`
  - `void kclock::setLastSyncEpoch(uint32_t e)` / `uint32_t kclock::lastSyncEpoch()`

- [ ] **Step 1: 写 clock.h**

```cpp
#pragma once
#include <cstdint>

namespace kclock {
  void begin();
  bool sync(uint32_t timeoutMs);
  bool timeKnown();
  bool hasRealTime();
  uint32_t date();
  int hour();
  int minute();
  bool isNight();
  void setSimDate(uint32_t d);
  uint32_t simDate();
  void setLastSyncEpoch(uint32_t e);
  uint32_t lastSyncEpoch();
}
```

- [ ] **Step 2: 写 clock.cpp**

```cpp
#include "clock.h"
#include <Arduino.h>
#include <WiFi.h>
#include <time.h>
#include "config.h"

namespace {
bool s_synced = false;
uint32_t s_simDate = 0;
uint32_t s_lastSync = 0;

constexpr time_t KM_VALID_TIME = 1700000000; // 2023-11-15
}  // namespace

void kclock::begin() {}

bool kclock::sync(uint32_t timeoutMs) {
  if (strlen(KM_WIFI_SSID) == 0) return false;
  WiFi.mode(WIFI_STA);
  WiFi.begin(KM_WIFI_SSID, KM_WIFI_PASS);
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) delay(50);
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
    return false;
  }
  configTzTime(KM_TZ, KM_NTP1, KM_NTP2);
  time_t now = 0;
  while (millis() - start < timeoutMs) {
    now = time(nullptr);
    if (now > KM_VALID_TIME) break;
    delay(100);
  }
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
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
  if (!s_synced) return -1;
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  return t.tm_hour;
}

int kclock::minute() {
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
void kclock::setLastSyncEpoch(uint32_t e) { s_lastSync = e; }
uint32_t kclock::lastSyncEpoch() { return s_lastSync; }
```

- [ ] **Step 3: ino 接入 clock 与串口命令**

把 `kemiao_journal.ino` 整体替换为：

```cpp
#include <M5Unified.h>
#include "config.h"
#include "clock.h"

static char gLine[64];
static size_t gLineLen = 0;

static void handleLine(char* cmd);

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

static bool validSimDate(uint32_t d) {
  if (d == 0) return true;
  uint32_t y = d / 10000, m = (d / 100) % 100, day = d % 100;
  if (y < 2000 || y > 2099 || m < 1 || m > 12 || day < 1) return false;
  static const uint8_t daysIn[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  uint8_t maxDay = daysIn[m - 1];
  if (m == 2 && ((y % 4 == 0 && y % 100 != 0) || y % 400 == 0)) maxDay = 29;
  return day <= maxDay;
}

static void handleLine(char* cmd) {
  if (!strcmp(cmd, "sync")) {
    uint32_t t0 = millis();
    bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
    Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                  (unsigned long)(millis() - t0), kclock::date());
    return;
  }
  if (!strncmp(cmd, "date ", 5)) {
    uint32_t d = (uint32_t)strtoul(cmd + 5, nullptr, 10);
    if (validSimDate(d)) {
      kclock::setSimDate(d);
      Serial.printf("DATE sim=%u known=%d\n", kclock::date(), (int)kclock::timeKnown());
    } else {
      Serial.println("ERR bad date");
    }
    return;
  }
  Serial.printf("ERR unknown: %s\n", cmd);
}

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  Serial.begin(115200);
  M5.Display.setRotation(0);
  M5.Display.setBrightness(128);
  M5.Display.fillScreen(TFT_WHITE);
  M5.Display.setTextColor(TFT_BLACK);
  M5.Display.setFont(&fonts::efontCN_16);
  M5.Display.setTextDatum(middle_center);
  M5.Display.drawString("克喵手账", 67, 96);

  kclock::begin();
  Serial.printf("BOOT clock ready\n");
  uint32_t t0 = millis();
  bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
  Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                (unsigned long)(millis() - t0), kclock::date());
}

void loop() {
  M5.update();
  pollSerial();
  delay(4);
}
```

- [ ] **Step 4: 编译 + 烧录 + 验证**

编译/烧录用 Task 1 Step 5 的命令。然后：

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/serial.ps1 -Port COM3 -Dtr 1 -Rts 0 -Seconds 6 -GapMs 800 -Commands $'date 20261128\ndate 20261301\nsync'
```

注：arduino-cli monitor 在非交互 Bash 中不可用，统一用 `tools/serial.ps1`（PowerShell SerialPort，DTR=1/RTS=0 不触发复位）。

Expected：
- 启动：`SYNC fail ...`（无凭据，立即返回）
- `DATE sim=20261128 known=1`
- `ERR bad date`
- 手动 `sync` 再 `SYNC fail`

- [ ] **Step 5: 检查点**

时间未知降级与模拟日期可用。若用户已填 WiFi 凭据，此处应额外看到 `SYNC ok`（≤5s 正常，≤10s 超时）。

---

### Task 3: journal 纯逻辑 + selftest（TDD）

**Files:**
- Create: `kemiao_journal/journal.h`
- Create: `kemiao_journal/journal.cpp`
- Create: `kemiao_journal/selftest.h`
- Create: `kemiao_journal/selftest.cpp`
- Modify: `kemiao_journal/kemiao_journal.ino`

**Interfaces:**
- Produces（后续任务依赖的确切签名）:
  - `struct JournalState { uint32_t lastStampDate; uint16_t todayCount; uint32_t total; uint16_t streak; uint16_t best; uint8_t weekBits; uint8_t celebratedLvl; }`
  - `enum class JournalEvent : uint8_t { Counted, CheckedIn, CountedNoDate }`
  - `struct StampResult { JournalEvent event; uint8_t unlockedLvl; }`
  - `StampResult journal::stamp(JournalState&, uint32_t today, bool dateKnown)`
  - `bool journal::undo(JournalState&, uint32_t today, bool dateKnown)`
  - `int16_t journal::shownToday(const JournalState&, uint32_t today, bool dateKnown)`（-1 表示"?"）
  - `uint16_t journal::shownStreak(const JournalState&, uint32_t today, bool dateKnown)`
  - `uint8_t journal::tierOf(uint32_t total)`（0..5）
  - `uint32_t journal::nextTier(uint32_t total)`（0=已满级）
  - `uint16_t journal::weekDots(const JournalState&, uint32_t today, bool dateKnown)`（bit i = 今天-i 是否打卡，i:0..6）
  - `int32_t journal::dayGap(uint32_t fromDate, uint32_t toDate)`
  - `int selftest_run()`（0=全过，>0=失败数）

规则要点（实现必须逐条满足）：
- 当天第一张 = 打卡；同日再盖只加 todayCount。
- lastStampDate 为昨天 → streak+1；为今天 → 不变；更早/缺失 → streak=1；best=max(best,streak)。
- weekBits 仅在打卡时更新：`(weekBits<<gap | 1) & 0x7F`，gap>7 直接置 1，首日置 1；同日不动。
- 日期未知：只 `total++`，不动日期字段与打卡，event=CountedNoDate，shownToday=-1。
- 时钟回拨（today 早于 lastStampDate）：只 `total++`，不动打卡字段。
- 撤销：仅 `dateKnown && lastStampDate==today && todayCount>0` 时 `todayCount--; total--`；不回滚 streak/weekBits/best/lastStampDate。否则返回 false。
- 解锁：`tierOf(total) > celebratedLvl` 时一次性返回 unlockedLvl 并写入 celebratedLvl。
- shownStreak：`lastStampDate==0 → 0`；日期未知 → 原样 streak；`dayGap>1 → 0`；否则 streak。
- weekDots：`today-i` 对应 `bit = i - gap`，命中 0..6 且在 weekBits 中就置位；日期未知或 lastStampDate=0 返回 0。

- [ ] **Step 1: 写 journal.h**

```cpp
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
```

- [ ] **Step 2: 写 journal.cpp 的桩（让编译通过、selftest 失败）**

```cpp
#include "journal.h"

int32_t journal::dayGap(uint32_t, uint32_t) { return 0; }
StampResult journal::stamp(JournalState& s, uint32_t, bool) { s.total++; return {JournalEvent::Counted, 0}; }
bool journal::undo(JournalState&, uint32_t, bool) { return false; }
int16_t journal::shownToday(const JournalState&, uint32_t, bool) { return 0; }
uint16_t journal::shownStreak(const JournalState&, uint32_t, bool) { return 0; }
uint8_t journal::tierOf(uint32_t) { return 0; }
uint32_t journal::nextTier(uint32_t) { return 0; }
uint16_t journal::weekDots(const JournalState&, uint32_t, bool) { return 0; }
```

- [ ] **Step 3: 写 selftest.h / selftest.cpp（完整的断言套件）**

selftest.h:

```cpp
#pragma once
int selftest_run();
```

selftest.cpp:

```cpp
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
    CHECK(s.streak == 3, "gap3 streak");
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
```

- [ ] **Step 4: ino 接入（RAM 状态版）**

在 Task 2 版本上修改 `kemiao_journal.ino`：
1. 文件头 include 增加：

```cpp
#include "journal.h"
#include "selftest.h"
```

2. 文件级静态变量增加：

```cpp
static JournalState gState{};
```

3. `handleLine` 中 `"sync"` 分支前增加：

```cpp
  if (!strcmp(cmd, "stamp")) {
    bool known = kclock::timeKnown();
    uint32_t today = kclock::date();
    StampResult r = journal::stamp(gState, today, known);
    Serial.printf("STAMP total=%u today=%d streak=%u event=%u unlock=%u\n",
                  gState.total, (int)journal::shownToday(gState, today, known),
                  (unsigned)journal::shownStreak(gState, today, known),
                  (unsigned)r.event, (unsigned)r.unlockedLvl);
    return;
  }
  if (!strcmp(cmd, "undo")) {
    bool known = kclock::timeKnown();
    uint32_t today = kclock::date();
    bool ok = journal::undo(gState, today, known);
    Serial.printf("UNDO %s total=%u today=%d\n", ok ? "ok" : "none",
                  gState.total, (int)journal::shownToday(gState, today, known));
    return;
  }
  if (!strcmp(cmd, "selftest")) {
    selftest_run();
    return;
  }
```

- [ ] **Step 5: 运行 selftest 验证失败（TDD 红灯）**

编译烧录后：

```bash
{ sleep 4; printf "selftest\n"; sleep 3; } | timeout 12 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected: 多行 `FAIL [...]` 与 `SELFTEST pass=? fail=...`，`fail>0`。

- [ ] **Step 6: 实现 journal.cpp（绿灯）**

整体替换：

```cpp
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
  if (gap < 0) return s.streak;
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
```

- [ ] **Step 7: 重新烧录，selftest 全绿**

```bash
{ sleep 4; printf "selftest\n"; sleep 3; } | timeout 12 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected: `SELFTEST pass=46 fail=0`（断言共 46 条；fail 必须为 0）。

- [ ] **Step 8: 检查点**

M2 的逻辑部分达成（串口模拟日期 + 全断言）。

---

### Task 4: store（NVS 持久化）

**Files:**
- Create: `kemiao_journal/store.h`
- Create: `kemiao_journal/store.cpp`
- Modify: `kemiao_journal/kemiao_journal.ino`

**Interfaces:**
- Produces:
  - `void store::load(JournalState&)`（缺失/非法值 → 默认）
  - `void store::save(const JournalState&)`
  - `void store::clear()`
  - `void store::saveSyncEpoch(uint32_t)` / `uint32_t store::loadSyncEpoch()`

- [ ] **Step 1: 写 store.h**

```cpp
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
```

- [ ] **Step 2: 写 store.cpp**

```cpp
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
  s_prefs.putUInt("lastSyncEpoch", epoch);
}

uint32_t store::loadSyncEpoch() {
  s_prefs.begin(NS, false);
  return s_prefs.getUInt("lastSyncEpoch", 0);
}
```

- [ ] **Step 3: ino 接入**

在 Task 3 版本上修改：
1. include 增加 `#include "store.h"`。
2. `setup()` 中 `kclock::begin();` 之前加：

```cpp
  store::load(gState);
  Serial.printf("BOOT load total=%u lastDate=%u\n", gState.total, gState.lastStampDate);
```

3. 启动 sync 成功后加 `store::saveSyncEpoch(kclock::lastSyncEpoch());`
4. `handleLine` 的 `stamp` 与 `undo` 分支在打印前各加 `store::save(gState);`（成功撤销才存）。
5. `handleLine` 增加：

```cpp
  if (!strcmp(cmd, "state")) {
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
```

- [ ] **Step 4: 烧录并验证持久化**

```bash
{ sleep 4; printf "date 20261128\n"; sleep 1; printf "stamp\nstamp\nstamp\n"; sleep 1; printf "state\n"; sleep 1; printf "reboot\n"; sleep 6; printf "state\n"; sleep 2; printf "wipe\n"; sleep 5; printf "state\n"; sleep 2; } | timeout 30 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected：
- 首次 `state`：mem 与 nvs 一致（total=3, today=3, last=20261128）
- `reboot` 后：`BOOT load total=3 lastDate=20261128`，`state` 两行一致
- `wipe` 后：`BOOT load total=0 lastDate=0`，`STATE ... total=0`

- [ ] **Step 5: 检查点**

M1 的持久化部分达成（断电重启计数保留、损坏/缺失默认值）。

---

### Task 5: 素材管线 + sprites.h

**Files:**
- Create: `tools/prep_sprite.py`
- Create: `tools/img2rgb565.py`
- Create: `assets/sprites/*.png`（12 张）
- Create: `kemiao_journal/sprites.h`（生成）
- Modify: `kemiao_journal/kemiao_journal.ino`（临时画廊）

**Interfaces:**
- Produces: `sprites.h` 内 `spr_idle / spr_blink / spr_sleep / spr_stamp / spr_cheer / spr_wash / spr_grumpy / spr_unlock1..5`，均为 `const uint16_t[9216] PROGMEM`，透明键 `0xF81F`（`sprites.h` 自带 `KM_KEY_COLOR`）。

- [ ] **Step 1: 写 tools/prep_sprite.py**

```python
#!/usr/bin/env python3
"""把参考图清理成 96x96 透明底精灵。
用法: python prep_sprite.py <in.png> <out.png> [--crop l,t,r,b]
"""
import sys
from PIL import Image, ImageDraw


def clean(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    w, h = im.size
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        try:
            ImageDraw.floodfill(im, corner, (0, 0, 0, 0), thresh=60)
        except Exception:
            pass
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    side = max(im.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im)
    inner = int(96 * 0.92)
    square = square.resize((inner, inner), Image.LANCZOS)
    out = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    out.paste(square, ((96 - inner) // 2, (96 - inner) // 2), square)
    return out


def main() -> None:
    args = sys.argv[1:]
    crop = None
    if "--crop" in args:
        i = args.index("--crop")
        crop = tuple(int(v) for v in args[i + 1].split(","))
        del args[i:i + 2]
    if len(args) != 2:
        print("usage: prep_sprite.py <in> <out> [--crop l,t,r,b]")
        sys.exit(2)
    im = Image.open(args[0]).convert("RGBA")
    if crop:
        im = im.crop(crop)
    clean(im).save(args[1])
    print(f"saved {args[1]}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 写 tools/img2rgb565.py**

```python
#!/usr/bin/env python3
"""把 96x96 PNG 批量转成 sprites.h（RGB565 + 透明键 0xF81F）。
用法: python img2rgb565.py <a.png> <b.png> ... <out.h>
"""
import os
import sys
from PIL import Image

KEY = 0xF81F


def to565(r: int, g: int, b: int) -> int:
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def convert(path: str):
    im = Image.open(path).convert("RGBA")
    if im.size != (96, 96):
        raise SystemExit(f"{path}: expected 96x96, got {im.size}")
    px = im.load()
    data = []
    for y in range(96):
        for x in range(96):
            r, g, b, a = px[x, y]
            data.append(KEY if a < 128 else to565(r, g, b))
    return data


def main() -> None:
    if len(sys.argv) < 3:
        print("usage: img2rgb565.py <in...> <out.h>")
        sys.exit(2)
    files = sys.argv[1:-1]
    out = sys.argv[-1]
    with open(out, "w", encoding="utf-8") as fp:
        fp.write("// Generated by tools/img2rgb565.py. Do not edit.\n")
        fp.write("#pragma once\n#include <cstdint>\n#include <pgmspace.h>\n\n")
        fp.write(f"static const uint16_t KM_KEY_COLOR = 0x{KEY:04X};\n\n")
        for path in files:
            name = "spr_" + os.path.splitext(os.path.basename(path))[0]
            data = convert(path)
            fp.write(f"static const uint16_t {name}[9216] PROGMEM = {{\n")
            for i in range(0, 9216, 16):
                fp.write("  " + ",".join(f"0x{v:04X}" for v in data[i:i + 16]) + ",\n")
            fp.write("};\n\n")
    print(f"written {out}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: 从草稿图裁出 6 个基础姿态**

```bash
python tools/prep_sprite.py "vibe_images/kemiao-sprite-draft_1795850812994_930c80e8.png" assets/sprites/idle.png  --crop 0,0,341,512
python tools/prep_sprite.py "vibe_images/kemiao-sprite-draft_1795850812994_930c80e8.png" assets/sprites/blink.png --crop 341,0,682,512
python tools/prep_sprite.py "vibe_images/kemiao-sprite-draft_1795850812994_930c80e8.png" assets/sprites/sleep.png --crop 682,0,1024,512
python tools/prep_sprite.py "vibe_images/kemiao-sprite-draft_1795850812994_930c80e8.png" assets/sprites/cheer.png --crop 0,512,341,1024
python tools/prep_sprite.py "vibe_images/kemiao-sprite-draft_1795850812994_930c80e8.png" assets/sprites/stamp.png --crop 341,512,682,1024
python tools/prep_sprite.py "vibe_images/kemiao-sprite-draft_1795850812994_930c80e8.png" assets/sprites/wash.png  --crop 682,512,1024,1024
```

Expected: 6 个 `saved assets/sprites/*.png`。

- [ ] **Step 4: 生成 6 个扩展姿态（ImageGen）**

逐个调用 ImageGen（参考图分别为对应的原贴纸），prompt 统一模板：

> 使用参考图中的同一只克喵角色（纯黑圆润剪影、白色大椭圆眼或白色闭眼弧线、小礼帽、极简黑白贴纸风），只画一个角色，居中，纯浅米白背景 #FAF7EF，无文字、无边框、无水印、无其他角色。姿态：{姿态}。输出正方形，身体约占画面 70%。

| 输出文件 | ImageGen 参考图 | 姿态描述 |
|---|---|---|
| `grumpy`（起床气） | `assets/kemiao/惊吓.webp` | 被吵醒炸毛：炸开的尾巴、瞪大的白眼、贴在头上的帽 |
| `unlock1`（10 张） | `assets/kemiao/打劫.webp` | 伸出爪子讨要东西的坏笑姿态 |
| `unlock2`（50 张） | `assets/kemiao/打电动.webp` | 趴着打掌机、沉浸投入 |
| `unlock3`（200 张） | `assets/kemiao/爱钱.webp` | 躺在一叠钞票上幸福打滚 |
| `unlock4`（500 张） | `assets/kemiao/鞠躬.jpg` | 脱帽鞠躬、优雅致意 |
| `unlock5`（1000 张） | `assets/kemiao/克喵占领世界.jpg` | 踩在小小地球仪上、双手叉腰仰头 |

生成图保存在 `vibe_images/` 下（用 `ls -t vibe_images | head` 找到最新文件，替换下面命令中的占位文件名），逐个跑：

```bash
python tools/prep_sprite.py "vibe_images/<生成文件1>" assets/sprites/grumpy.png
python tools/prep_sprite.py "vibe_images/<生成文件2>" assets/sprites/unlock1.png
python tools/prep_sprite.py "vibe_images/<生成文件3>" assets/sprites/unlock2.png
python tools/prep_sprite.py "vibe_images/<生成文件4>" assets/sprites/unlock3.png
python tools/prep_sprite.py "vibe_images/<生成文件5>" assets/sprites/unlock4.png
python tools/prep_sprite.py "vibe_images/<生成文件6>" assets/sprites/unlock5.png
```

若某张生成图带文字或背景清理不干净：换 prompt 重新生成一次，不得手改脚本后跳过检查。

- [ ] **Step 5: 生成 sprites.h**

```bash
python tools/img2rgb565.py assets/sprites/idle.png assets/sprites/blink.png assets/sprites/sleep.png assets/sprites/stamp.png assets/sprites/cheer.png assets/sprites/wash.png assets/sprites/grumpy.png assets/sprites/unlock1.png assets/sprites/unlock2.png assets/sprites/unlock3.png assets/sprites/unlock4.png assets/sprites/unlock5.png kemiao_journal/sprites.h
```

Expected: `written kemiao_journal/sprites.h`；文件含 12 个数组、每个 9216 个值。

- [ ] **Step 6: 临时画廊验证 12 帧**

在 ino 顶部加 `#include "sprites.h"`；`setup()` 末尾临时加入（Task 6 会删除）：

```cpp
  const uint16_t* gallery[] = {spr_idle, spr_blink, spr_sleep, spr_stamp, spr_cheer, spr_wash,
                               spr_grumpy, spr_unlock1, spr_unlock2, spr_unlock3, spr_unlock4, spr_unlock5};
  for (uint8_t i = 0; i < 12; i++) {
    M5.Display.fillScreen(TFT_WHITE);
    M5.Display.pushImage(19, 72, 96, 96, gallery[i], 0xF81F);
    M5.Display.setFont(&fonts::efontCN_12);
    M5.Display.setTextDatum(middle_center);
    char buf[16];
    snprintf(buf, sizeof(buf), "%u/12", (unsigned)(i + 1));
    M5.Display.drawString(buf, 67, 190);
    delay(900);
  }
```

烧录后目视：12 帧依次出现，透明背景（白底上无米色方块），比例/表情可接受。

- [ ] **Step 7: 检查点**

12 张 96×96 精灵可用。任何一张不可接受 → 回到 Step 4 重生成该张并重跑 Step 5。

---

### Task 6: UI 双页渲染 + 待机/夜睡动画

**Files:**
- Create: `kemiao_journal/ui.h`
- Create: `kemiao_journal/ui.cpp`
- Modify: `kemiao_journal/kemiao_journal.ino`（移除画廊、接入 ui）

**Interfaces:**
- Produces:
  - `struct UiInput { JournalState js; uint32_t today; bool dateKnown; bool realTime; int hour; int minute; bool night; int batteryPct; }`
  - `enum class KmPage : uint8_t { Home, Stats }`
  - `enum class KmAnim : uint8_t { None, Stamp, Undo, UndoFail, Checkin, Unlock, Wash, Grumpy, WakeDay, LowBatt }`
  - `void ui::begin()`
  - `void ui::setInput(const UiInput&)`
  - `void ui::setPage(KmPage)` / `KmPage ui::page()`
  - `void ui::play(KmAnim, uint8_t lvl = 0)`（强制回主页；Wash/LowBatt 除外）
  - `bool ui::animating()`
  - `void ui::markDirty()`
  - `void ui::update()`（内部 20–25fps 重绘并 push）
  - `uint32_t ui::fps()`

布局（135×240 竖屏，rotation 0）：状态条 y≈12（左时间 font16、右电量 font12）；精灵 96×96 位于 x=19,y=34（呼吸 ±2px）；主页"今日 N 张" font16 y=146、"累计N·连续N天" font12 y=168、进度条 x=20,y=184,w=95,h=10、标签 y=204。统计页：标题 y=30；四行 y=56/84/112/140；点阵 7 点 y=176（今天最右，r=5，间距 14）；进度条 y=196；标签 y=218。

- [ ] **Step 1: 写 ui.h**

```cpp
#pragma once
#include <cstdint>
#include "journal.h"

enum class KmPage : uint8_t { Home, Stats };
enum class KmAnim : uint8_t { None, Stamp, Undo, UndoFail, Checkin, Unlock, Wash, Grumpy, WakeDay, LowBatt };

struct UiInput {
  JournalState js;
  uint32_t today;
  bool dateKnown;
  bool realTime;
  int hour;
  int minute;
  bool night;
  int batteryPct;
};

namespace ui {
  void begin();
  void setInput(const UiInput& in);
  void setPage(KmPage p);
  KmPage page();
  void play(KmAnim a, uint8_t lvl = 0);
  bool animating();
  void markDirty();
  void update();
  uint32_t fps();
}
```

- [ ] **Step 2: 写 ui.cpp（完整实现，含全部动画绘制分支）**

```cpp
#include "ui.h"
#include <M5Unified.h>
#include <math.h>
#include "config.h"
#include "sprites.h"

namespace {
M5Canvas s_canvas(&M5.Display);
UiInput s_in{};
KmPage s_page = KmPage::Home;
KmAnim s_anim = KmAnim::None;
uint8_t s_animLvl = 0;
uint32_t s_animStart = 0;
uint32_t s_animDur = 0;
uint32_t s_animUntil = 0;
bool s_dirty = true;
uint32_t s_lastDraw = 0;
uint32_t s_blinkUntil = 0;
uint32_t s_nextBlink = 2000;
uint32_t s_fpsWin = 0;
uint32_t s_fpsFrames = 0;
uint32_t s_fpsVal = 0;

constexpr uint16_t C_BG = 0xFFBD;    // #FAF7EF
constexpr uint16_t C_FG = 0x0000;
constexpr uint16_t C_MUTED = 0x8410;
constexpr uint16_t C_LINE = 0xC618;
constexpr uint16_t C_RED = 0xE249;
constexpr uint16_t C_BAR = 0x52AA;
constexpr int SPR_X = 19;
constexpr int SPR_Y = 34;

const uint16_t* unlockSprite(uint8_t lvl) {
  switch (lvl) {
    case 1: return spr_unlock1;
    case 2: return spr_unlock2;
    case 3: return spr_unlock3;
    case 4: return spr_unlock4;
    case 5: return spr_unlock5;
    default: return spr_cheer;
  }
}

void drawStatus() {
  char buf[16];
  if (s_in.realTime) {
    snprintf(buf, sizeof(buf), "%02d:%02d", s_in.hour, s_in.minute);
  } else {
    strcpy(buf, "--:--");
  }
  s_canvas.setFont(&fonts::efontCN_16);
  s_canvas.setTextColor(C_FG);
  s_canvas.setTextDatum(middle_left);
  s_canvas.drawString(buf, 6, 12);

  char bb[8];
  int pct = s_in.batteryPct;
  if (pct < 0) strcpy(bb, "--");
  else snprintf(bb, sizeof(bb), "%d%%", pct);
  uint16_t c = (pct >= 0 && pct < KM_LOW_BATT_PCT) ? C_RED : C_FG;
  s_canvas.setFont(&fonts::efontCN_12);
  s_canvas.setTextColor(c);
  s_canvas.setTextDatum(middle_right);
  s_canvas.drawString(bb, 129, 12);
}

void drawSparkles(uint32_t now) {
  const int cx = 67, cy = SPR_Y + 48;
  for (int k = 0; k < 8; k++) {
    float ang = k * 0.7854f + (now - s_animStart) * 0.004f;
    int r = 46 + 10 * (k % 3 - 1);
    int x = cx + (int)(cosf(ang) * r);
    int y = cy + (int)(sinf(ang) * r * 0.8f);
    s_canvas.fillCircle(x, y, 2, C_FG);
  }
}

void drawWashScan(uint32_t now) {
  float prog = (float)(now - s_animStart) / (float)s_animDur;
  if (prog > 1.0f) prog = 1.0f;
  int baseY = SPR_Y + (int)(prog * 96);
  for (int i = 0; i < 4; i++) {
    int y = baseY - i * 10;
    if (y >= SPR_Y && y < SPR_Y + 96) s_canvas.fillRect(SPR_X, y, 96, 2, TFT_WHITE);
  }
}

void drawTear(uint32_t now) {
  float prog = (float)(now - s_animStart) / (float)s_animDur;
  if (prog > 1.0f) prog = 1.0f;
  int x = SPR_X + (int)(prog * 96);
  s_canvas.drawLine(x, 136, x, 214, C_RED);
}

void drawProgress(int bx, int by, int bw, int bh) {
  uint32_t total = s_in.js.total;
  uint32_t target = journal::nextTier(total);
  uint32_t prev = 0;
  for (int i = 0; i < KM_TIER_COUNT; i++) {
    if (target != 0 && KM_TIERS[i] < target) prev = KM_TIERS[i];
  }
  s_canvas.drawRoundRect(bx, by, bw, bh, 4, C_LINE);
  char label[24];
  if (target != 0) {
    float frac = (float)(total - prev) / (float)(target - prev);
    if (frac < 0) frac = 0;
    if (frac > 1) frac = 1;
    int fill = (int)(frac * (bw - 4));
    s_canvas.fillRoundRect(bx + 2, by + 2, fill, bh - 4, 3, C_BAR);
    snprintf(label, sizeof(label), "距解锁%lu", (unsigned long)target);
  } else {
    s_canvas.fillRoundRect(bx + 2, by + 2, bw - 4, bh - 4, 3, C_BAR);
    strcpy(label, "已满级");
  }
  s_canvas.setFont(&fonts::efontCN_12);
  s_canvas.setTextColor(C_MUTED);
  s_canvas.setTextDatum(middle_center);
  s_canvas.drawString(label, 67, by + bh + 12);
}

void drawHome(uint32_t now) {
  const uint16_t* spr = spr_idle;
  int yoff = (int)lroundf(sinf((float)now / 620.0f) * 1.6f);
  bool blinking = now < s_blinkUntil;
  if (s_in.night) {
    spr = spr_sleep;
    yoff = 0;
  } else if (blinking) {
    spr = spr_blink;
  }

  switch (s_anim) {
    case KmAnim::Stamp: spr = spr_stamp; yoff = (now - s_animStart < 80) ? -3 : 0; break;
    case KmAnim::Undo: spr = spr_idle; break;
    case KmAnim::UndoFail: spr = spr_idle; break;
    case KmAnim::Checkin: spr = spr_cheer; break;
    case KmAnim::Unlock: spr = unlockSprite(s_animLvl); break;
    case KmAnim::Wash: spr = spr_wash; break;
    case KmAnim::Grumpy: spr = spr_grumpy; break;
    case KmAnim::WakeDay: spr = spr_blink; break;
    default: break;
  }

  s_canvas.pushImage(SPR_X, SPR_Y + yoff, 96, 96, spr, KM_KEY_COLOR);

  if (s_anim == KmAnim::Checkin || s_anim == KmAnim::Unlock) drawSparkles(now);
  if (s_anim == KmAnim::Wash) drawWashScan(now);
  if (s_anim == KmAnim::Undo) drawTear(now);

  int16_t td = journal::shownToday(s_in.js, s_in.today, s_in.dateKnown);
  char b1[24];
  if (td < 0) snprintf(b1, sizeof(b1), "今日 ? 张");
  else snprintf(b1, sizeof(b1), "今日 %d 张", (int)td);
  s_canvas.setFont(&fonts::efontCN_16);
  s_canvas.setTextColor(C_FG);
  s_canvas.setTextDatum(middle_center);
  s_canvas.drawString(b1, 67, 146);

  char b2[32];
  snprintf(b2, sizeof(b2), "累计%lu·连续%u天", (unsigned long)s_in.js.total,
           (unsigned)journal::shownStreak(s_in.js, s_in.today, s_in.dateKnown));
  s_canvas.setFont(&fonts::efontCN_12);
  s_canvas.setTextColor(C_MUTED);
  s_canvas.drawString(b2, 67, 168);

  drawProgress(20, 184, 95, 10);

  if (s_anim == KmAnim::UndoFail) {
    s_canvas.setTextColor(C_RED);
    s_canvas.drawString("没有可撤销的", 67, 128);
  } else if (s_anim == KmAnim::Unlock) {
    char lb[16];
    uint8_t lv = s_animLvl ? s_animLvl : 1;
    snprintf(lb, sizeof(lb), "解锁 %lu 张", (unsigned long)KM_TIERS[lv - 1]);
    s_canvas.drawString(lb, 67, 128);
  } else if (s_anim == KmAnim::WakeDay) {
    s_canvas.drawString("新的一天", 67, 128);
  }
}

void drawStats(uint32_t now) {
  int16_t td = journal::shownToday(s_in.js, s_in.today, s_in.dateKnown);
  uint16_t st = journal::shownStreak(s_in.js, s_in.today, s_in.dateKnown);

  s_canvas.setFont(&fonts::efontCN_12);
  s_canvas.setTextColor(C_MUTED);
  s_canvas.setTextDatum(middle_center);
  s_canvas.drawString("克喵手账", 67, 30);

  s_canvas.setFont(&fonts::efontCN_16);
  s_canvas.setTextColor(C_FG);
  char buf[32];
  if (td < 0) snprintf(buf, sizeof(buf), "今日 ? 张");
  else snprintf(buf, sizeof(buf), "今日 %d 张", (int)td);
  s_canvas.drawString(buf, 67, 56);
  snprintf(buf, sizeof(buf), "累计 %lu 张", (unsigned long)s_in.js.total);
  s_canvas.drawString(buf, 67, 84);
  snprintf(buf, sizeof(buf), "连续 %u 天", (unsigned)st);
  s_canvas.drawString(buf, 67, 112);
  snprintf(buf, sizeof(buf), "最长 %u 天", (unsigned)s_in.js.best);
  s_canvas.drawString(buf, 67, 140);

  s_canvas.setFont(&fonts::efontCN_12);
  s_canvas.setTextColor(C_MUTED);
  s_canvas.drawString("近 7 天", 67, 158);

  uint16_t dots = journal::weekDots(s_in.js, s_in.today, s_in.dateKnown);
  int x0 = 26;
  for (int i = 0; i < 7; i++) {
    int cx = x0 + (6 - i) * 14;
    if (dots & (1u << i)) s_canvas.fillCircle(cx, 176, 5, C_FG);
    else s_canvas.drawCircle(cx, 176, 5, C_LINE);
  }
  s_canvas.drawCircle(x0 + 6 * 14, 176, 7, C_FG);

  drawProgress(20, 196, 95, 10);
}

void drawFrame(uint32_t now) {
  s_canvas.fillScreen(C_BG);
  drawStatus();
  if (s_page == KmPage::Home) drawHome(now);
  else drawStats(now);
  s_canvas.pushSprite(0, 0);

  s_fpsFrames++;
  if (now - s_fpsWin >= 1000) {
    s_fpsVal = s_fpsFrames * 1000 / (now - s_fpsWin);
    s_fpsFrames = 0;
    s_fpsWin = now;
  }
}
}  // namespace

void ui::begin() {
  s_canvas.createSprite(135, 240);
  s_canvas.fillScreen(C_BG);
  s_fpsWin = millis();
  s_dirty = true;
}

void ui::setInput(const UiInput& in) {
  s_in = in;
  s_dirty = true;
}

void ui::setPage(KmPage p) {
  s_page = p;
  s_dirty = true;
}

KmPage ui::page() { return s_page; }

void ui::play(KmAnim a, uint8_t lvl) {
  uint32_t now = millis();
  s_anim = a;
  s_animLvl = lvl;
  s_animStart = now;
  switch (a) {
    case KmAnim::Stamp: s_animDur = 250; break;
    case KmAnim::Undo: s_animDur = 350; break;
    case KmAnim::UndoFail: s_animDur = 450; break;
    case KmAnim::Checkin: s_animDur = 900; break;
    case KmAnim::Unlock: s_animDur = 1600; break;
    case KmAnim::Wash: s_animDur = 1600; break;
    case KmAnim::Grumpy: s_animDur = 400; break;
    case KmAnim::WakeDay: s_animDur = 800; break;
    case KmAnim::LowBatt: s_animDur = 800; break;
    default: s_animDur = 1; break;
  }
  s_animUntil = now + s_animDur;
  if (a != KmAnim::Wash && a != KmAnim::LowBatt) s_page = KmPage::Home;
  s_dirty = true;
}

bool ui::animating() { return s_anim != KmAnim::None; }

void ui::markDirty() { s_dirty = true; }

void ui::update() {
  uint32_t now = millis();
  if (s_anim != KmAnim::None && now >= s_animUntil) {
    s_anim = KmAnim::None;
    s_dirty = true;
  }

  if (s_page == KmPage::Home && !s_in.night && s_anim == KmAnim::None) {
    if (now >= s_blinkUntil && now >= s_nextBlink) {
      s_blinkUntil = now + 120;
      s_nextBlink = now + 3500 + (random(3000));
    }
  }

  uint32_t period = 0;
  if (s_anim != KmAnim::None) period = 40;
  else if (s_page == KmPage::Home) period = 50;

  if (period != 0 && now - s_lastDraw >= period) {
    drawFrame(now);
    s_lastDraw = now;
    s_dirty = false;
  } else if (s_dirty) {
    drawFrame(now);
    s_lastDraw = now;
    s_dirty = false;
  }
}

uint32_t ui::fps() { return s_fpsVal; }
```

- [ ] **Step 3: ino 接入 ui（删除画廊）**

在 Task 4 版本上修改：
1. include 增加 `#include "ui.h"`。
2. 删除 Task 5 Step 6 的临时画廊代码块。
3. `setup()` 中 `store::load(gState);` 之后加：

```cpp
  ui::begin();
```

4. 增加辅助函数（放在 `handleLine` 之前）：

```cpp
static int gBatt = 100;

static int batteryPercent() {
  int32_t p = M5.Power.getBatteryLevel();
  if (p >= 0 && p <= 100) gBatt = (int)p;
  return gBatt;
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
  ui::setInput(in);
}
```

5. `handleLine` 中 `stamp`/`undo` 分支打印前调用 `refreshUi();`；`date` 分支结束前也调用 `refreshUi();`。
6. `loop()` 末尾（`pollSerial();` 之后）加：

```cpp
  static uint32_t lastTick = 0;
  if (millis() - lastTick >= 500) {
    lastTick = millis();
    refreshUi();
  }
  ui::update();
```

7. `setup()` 末尾 `refreshUi();`

- [ ] **Step 4: 烧录验证**

Expected：
- 主页：左上 `--:--`，右上电量；黑猫待机，约 20fps 呼吸（±2px），每 3.5–6.5s 眨眼 120ms；底部"今日 ? 张 / 累计0·连续0天"、进度条与"距解锁10"。
- 串口 `date 20261128` 后主页变"今日 0 张"（今日派生）；`stamp` 后 `今日 1 张`，连续 1 天。

目视验证后读 `state` 应含 `fps=`（Step 5 的最终版才有；此处可跳过）。

- [ ] **Step 5: 检查点**

M3 的渲染基础达成：无撕裂、动画流畅。

---

### Task 7: 交互 + 音效 + 打卡/解锁庆祝

**Files:**
- Create: `kemiao_journal/sound.h`
- Create: `kemiao_journal/sound.cpp`
- Modify: `kemiao_journal/kemiao_journal.ino`（按键、doStamp/doUndo、音效、低电）

**Interfaces:**
- Produces:
  - `void sound::stamp() / checkin() / tear() / unlock() / wash() / grumpy() / wakeDay() / lowBattery()`
  - `void sound::update()`（主循环调用，非阻塞音符推进）
  - `static void doStamp()` / `static void doUndo()`（ino 内，串口与按键共用）

- [ ] **Step 1: 写 sound.h**

```cpp
#pragma once

namespace sound {
  void stamp();
  void checkin();
  void tear();
  void unlock();
  void wash();
  void grumpy();
  void wakeDay();
  void lowBattery();
  void update();
}
```

- [ ] **Step 2: 写 sound.cpp**

```cpp
#include "sound.h"
#include <Arduino.h>
#include <M5Unified.h>

namespace {
struct KmNote { uint16_t hz; uint16_t ms; uint16_t gapMs; };

const KmNote SEQ_STAMP[]   = {{180, 50, 0}, {120, 40, 0}};
const KmNote SEQ_CHECKIN[] = {{2093, 70, 40}, {2637, 100, 0}};
const KmNote SEQ_TEAR[]    = {{1200, 30, 10}, {900, 30, 10}, {600, 40, 0}};
const KmNote SEQ_UNLOCK[]  = {{523, 90, 40}, {659, 90, 40}, {784, 90, 40}, {1047, 180, 0}};
const KmNote SEQ_WASH[]    = {{3000, 40, 15}, {2500, 40, 15}, {2000, 40, 15}, {1600, 60, 0}};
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
void sound::checkin() { start(SEQ_CHECKIN, 2); }
void sound::tear() { start(SEQ_TEAR, 3); }
void sound::unlock() { start(SEQ_UNLOCK, 4); }
void sound::wash() { start(SEQ_WASH, 4); }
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
```

- [ ] **Step 3: ino 交互接线**

在 Task 6 版本上修改：
1. include 增加 `#include "sound.h"`。
2. `setup()` 中 `ui::begin();` 之后加 `M5.Speaker.setVolume(140);`
3. 增加 `doStamp/doUndo/checkBattery/handleButtons`（放在 `refreshUi` 之后）：

```cpp
static bool gLowBattDone = false;

static void doStamp() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  StampResult r = journal::stamp(gState, today, known);
  store::save(gState);
  sound::stamp();
  if (r.event == JournalEvent::CheckedIn) {
    ui::play(KmAnim::Checkin);
    sound::checkin();
  } else if (kclock::isNight()) {
    ui::play(KmAnim::Grumpy);
    sound::grumpy();
  } else {
    ui::play(KmAnim::Stamp);
  }
  if (r.unlockedLvl != 0) {
    ui::play(KmAnim::Unlock, r.unlockedLvl);
    sound::unlock();
  }
  refreshUi();
  Serial.printf("STAMP total=%u today=%d streak=%u event=%u unlock=%u\n",
                gState.total, (int)journal::shownToday(gState, today, known),
                (unsigned)journal::shownStreak(gState, today, known),
                (unsigned)r.event, (unsigned)r.unlockedLvl);
}

static void doUndo() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  if (journal::undo(gState, today, known)) {
    store::save(gState);
    ui::play(KmAnim::Undo);
    sound::tear();
    Serial.printf("UNDO ok total=%u today=%d\n", gState.total,
                  (int)journal::shownToday(gState, today, known));
  } else {
    ui::play(KmAnim::UndoFail);
    sound::grumpy();
    Serial.println("UNDO none");
  }
  refreshUi();
}

static void checkBattery() {
  int p = batteryPercent();
  if (p < KM_LOW_BATT_PCT && !gLowBattDone) {
    gLowBattDone = true;
    ui::play(KmAnim::LowBatt);
    sound::lowBattery();
  }
}

static bool gALong = false;
static bool gBLong = false;
static uint32_t gAPress = 0;
static uint32_t gBPress = 0;

static void handleButtons() {
  uint32_t now = millis();
  if (M5.BtnA.wasPressed()) {
    gAPress = now;
    gALong = false;
  }
  if (M5.BtnA.isPressed() && !gALong && now - gAPress >= KM_UNDO_LONGPRESS_MS) {
    gALong = true;
    doUndo();
  }
  if (M5.BtnA.wasReleased() && !gALong) {
    doStamp();
  }

  if (M5.BtnB.wasPressed()) {
    gBPress = now;
    gBLong = false;
  }
  if (M5.BtnB.isPressed() && !gBLong && now - gBPress >= KM_SYNC_LONGPRESS_MS) {
    gBLong = true;
    uint32_t t0 = millis();
    bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
    if (ok) store::saveSyncEpoch(kclock::lastSyncEpoch());
    Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                  (unsigned long)(millis() - t0), kclock::date());
    refreshUi();
  }
  if (M5.BtnB.wasReleased() && !gBLong) {
    ui::setPage(ui::page() == KmPage::Home ? KmPage::Stats : KmPage::Home);
  }
}
```

4. `handleLine` 中 `stamp`/`undo` 分支的原有实现替换为：

```cpp
  if (!strcmp(cmd, "stamp")) { doStamp(); return; }
  if (!strcmp(cmd, "undo")) { doUndo(); return; }
```

5. `loop()` 中增加 `handleButtons();`、`sound::update();`，每 30s 调用 `checkBattery()`：

```cpp
void loop() {
  M5.update();
  pollSerial();
  handleButtons();
  static uint32_t lastTick = 0;
  if (millis() - lastTick >= 500) {
    lastTick = millis();
    refreshUi();
  }
  static uint32_t lastBatt = 0;
  if (millis() - lastBatt >= 30000) {
    lastBatt = millis();
    checkBattery();
  }
  sound::update();
  ui::update();
  delay(2);
}
```

6. `setup()` 末尾调用一次 `checkBattery();`

- [ ] **Step 4: 烧录 + 功能验证**

```bash
{ sleep 4; printf "date 20261128\nstamp\n"; sleep 2; printf "undo\n"; sleep 1; printf "state\n"; sleep 1; } | timeout 12 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected：`STAMP ... event=1 unlock=0`、`UNDO ok`、`state` 计数归零但 `streak=1`（打卡不回滚）。目视：盖章帧+咚声；首张欢呼帧+叮声；长按 A 撕纸动画+音；主页/统计页 B 切换；统计页 7 点仅今天亮、最右点有外圈。

- [ ] **Step 5: 200 次盖章压力**

```bash
{ sleep 4; for i in $(seq 200); do printf "stamp\n"; sleep 0.03; done; sleep 2; printf "state\n"; sleep 2; } | timeout 40 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected: 200 行 `STAMP`，最后 `STATE mem ... total=`（含此前累计，按实际）无死机、无重启；随后按键仍灵敏。

- [ ] **Step 6: 检查点**

M1 交互反馈与 M3 音效达成；解锁庆祝在 total 跨 10 时出现（可 `date`+批量 stamp 触发，重启用 `state` 验证 celebratedLvl 不重复播）。

---

### Task 8: 洗照片（IMU 双摇）

**Files:**
- Create: `kemiao_journal/motion.h`
- Create: `kemiao_journal/motion.cpp`
- Modify: `kemiao_journal/kemiao_journal.ino`

**Interfaces:**
- Produces:
  - `void motion::update()`
  - `bool motion::washTriggered()`（消费式）
  - `bool motion::strongShake()`（消费式，供休眠唤醒判定）

- [ ] **Step 1: 写 motion.h**

```cpp
#pragma once

namespace motion {
  void update();
  bool washTriggered();
  bool strongShake();
}
```

- [ ] **Step 2: 写 motion.cpp**

```cpp
#include "motion.h"
#include <Arduino.h>
#include <M5Unified.h>
#include <math.h>
#include "config.h"

namespace {
uint32_t s_firstSpike = 0;
uint32_t s_lastSpike = 0;
uint32_t s_cooldownUntil = 0;
bool s_triggered = false;
bool s_strong = false;
}  // namespace

void motion::update() {
  M5.Imu.update();
  auto a = M5.Imu.getImuData().accel;
  float mag = sqrtf(a.x * a.x + a.y * a.y + a.z * a.z);
  float dev = fabsf(mag - 1.0f);
  uint32_t now = millis();

  if (dev > KM_SHAKE_G && now - s_lastSpike > 120) {
    s_lastSpike = now;
    if (s_firstSpike == 0 || now - s_firstSpike > KM_SHAKE_WINDOW_MS) {
      s_firstSpike = now;
    } else {
      if (now >= s_cooldownUntil) {
        s_triggered = true;
        s_cooldownUntil = now + KM_SHAKE_COOLDOWN_MS;
      }
      s_firstSpike = 0;
    }
  }
  if (s_firstSpike != 0 && now - s_firstSpike > KM_SHAKE_WINDOW_MS) s_firstSpike = 0;
  if (dev > 1.5f) s_strong = true;
}

bool motion::washTriggered() {
  if (!s_triggered) return false;
  s_triggered = false;
  return true;
}

bool motion::strongShake() {
  if (!s_strong) return false;
  s_strong = false;
  return true;
}
```

- [ ] **Step 3: ino 接入**

1. include 增加 `#include "motion.h"`。
2. `loop()` 中 `handleButtons();` 之后加：

```cpp
  motion::update();
  if (motion::washTriggered() && ui::page() == KmPage::Home && !ui::animating()) {
    ui::play(KmAnim::Wash);
    sound::wash();
  }
```

- [ ] **Step 4: 烧录验证**

Expected：主页快速摇两下（幅度大、间隔 <0.6s）→ 举拍立得帧 + 白线自上而下扫过 1.6s + "哗啦"音；3s 冷却内再摇无效；统计页摇动不触发。

- [ ] **Step 5: 检查点**

M4 的洗照片达成。

---

### Task 9: 电源管理 + 验收回归（M5）

**Files:**
- Modify: `kemiao_journal/kemiao_journal.ino`（最终版整体替换）

**Interfaces:**
- Consumes: 前八个任务的全部模块。
- Produces: 最终固件；10s 降亮、60s 熄屏休眠（500ms 定时轮询唤醒）、按键/强摇唤醒；低电红色提示；`state` 增加 fps/battery/idle。

- [ ] **Step 1: 整体替换 kemiao_journal.ino 为最终版**

```cpp
#include <M5Unified.h>
#include "config.h"
#include "clock.h"
#include "journal.h"
#include "store.h"
#include "ui.h"
#include "sound.h"
#include "motion.h"
#include "selftest.h"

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

static int batteryPercent() {
  int32_t p = M5.Power.getBatteryLevel();
  if (p >= 0 && p <= 100) gBatt = (int)p;
  return gBatt;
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

static void doStamp() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  StampResult r = journal::stamp(gState, today, known);
  store::save(gState);
  sound::stamp();
  if (r.event == JournalEvent::CheckedIn) {
    ui::play(KmAnim::Checkin);
    sound::checkin();
  } else if (kclock::isNight()) {
    ui::play(KmAnim::Grumpy);
    sound::grumpy();
  } else {
    ui::play(KmAnim::Stamp);
  }
  if (r.unlockedLvl != 0) {
    ui::play(KmAnim::Unlock, r.unlockedLvl);
    sound::unlock();
  }
  gLastInput = millis();
  refreshUi();
  Serial.printf("STAMP total=%u today=%d streak=%u event=%u unlock=%u\n",
                gState.total, (int)journal::shownToday(gState, today, known),
                (unsigned)journal::shownStreak(gState, today, known),
                (unsigned)r.event, (unsigned)r.unlockedLvl);
}

static void doUndo() {
  bool known = kclock::timeKnown();
  uint32_t today = kclock::date();
  if (journal::undo(gState, today, known)) {
    store::save(gState);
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
  Serial.printf("SYS batt=%d fps=%u heap=%u idle=%lus\n",
                gBatt, (unsigned)ui::fps(), (unsigned)ESP.getFreeHeap(),
                (unsigned long)((millis() - gLastInput) / 1000));
}

static void handleLine(char* cmd) {
  gLastInput = millis();
  if (!strcmp(cmd, "stamp")) { doStamp(); return; }
  if (!strcmp(cmd, "undo")) { doUndo(); return; }
  if (!strcmp(cmd, "selftest")) { selftest_run(); return; }
  if (!strcmp(cmd, "state")) { printState(); return; }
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
    if (d == 0 || (d >= 20000101 && d <= 20991231)) {
      kclock::setSimDate(d);
      if (d != 0) gLastSeenDate = d;
      Serial.printf("DATE sim=%u known=%d\n", kclock::date(), (int)kclock::timeKnown());
      refreshUi();
    } else {
      Serial.println("ERR bad date");
    }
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

static void handleButtons() {
  uint32_t now = millis();
  if (M5.BtnA.wasPressed()) {
    gAPress = now;
    gALong = false;
    gLastInput = now;
  }
  if (M5.BtnA.isPressed() && !gALong && !gSuppressA && now - gAPress >= KM_UNDO_LONGPRESS_MS) {
    gALong = true;
    doUndo();
  }
  if (M5.BtnA.wasReleased()) {
    if (!gALong && !gSuppressA) doStamp();
    gSuppressA = false;
  }

  if (M5.BtnB.wasPressed()) {
    gBPress = now;
    gBLong = false;
    gLastInput = now;
  }
  if (M5.BtnB.isPressed() && !gBLong && !gSuppressB && now - gBPress >= KM_SYNC_LONGPRESS_MS) {
    gBLong = true;
    uint32_t t0 = millis();
    bool ok = kclock::sync(KM_SYNC_TIMEOUT_MS);
    if (ok) store::saveSyncEpoch(kclock::lastSyncEpoch());
    Serial.printf("SYNC %s %lums date=%u\n", ok ? "ok" : "fail",
                  (unsigned long)(millis() - t0), kclock::date());
    refreshUi();
  }
  if (M5.BtnB.wasReleased()) {
    if (!gBLong && !gSuppressB) {
      ui::setPage(ui::page() == KmPage::Home ? KmPage::Stats : KmPage::Home);
    }
    gSuppressB = false;
  }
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
  if (!gDimmed && idle > KM_DIM_AFTER_MS) {
    gDimmed = true;
    M5.Display.setBrightness(40);
  }
  if (idle > KM_SLEEP_AFTER_MS) {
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
  kclock::begin();
  ui::begin();
  refreshUi();

  Serial.printf("BOOT kemiao-journal board=%d total=%u\n", (int)M5.getBoard(), gState.total);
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
    ui::play(KmAnim::Wash);
    sound::wash();
    gLastInput = millis();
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
```

- [ ] **Step 2: 烧录并验证电源行为**

Expected：
- 静置 10s：亮度降到 40；60s：熄屏。按 A/B 立即唤醒（<0.5s）并恢复亮度；按住不放不会误触发盖章/撤销；摇晃可唤醒。
- 唤醒后音效正常（重新 `M5.Speaker.begin()`）。

若唤醒后无声/花屏：在 `sleepScreen()` 唤醒段补 `M5.Display.wakeup(); M5.Display.waitDisplay();` 已有；若仍异常，改为熄屏不 `Display.sleep()`、只 `setBrightness(0)`（先改再验，逐项记录结果）。

- [ ] **Step 3: 深夜姿态验证（临时改阈值，验完还原）**

把 `config.h` 的 `KM_NIGHT_START` 改 `0`、`KM_NIGHT_END` 改 `24` → 编译烧录 → 主页应为睡觉帧；`stamp` 触发起床气帧 + 低鸣；验完改回 `23/6` 并重新烧录。

- [ ] **Step 4: 低电提示验证（临时改阈值，验完还原）**

把 `KM_LOW_BATT_PCT` 改 `100` → 烧录 → 电量文字变红 + 双响一次；重启不再次响（单次会话）。验完还原 15 并烧录。

- [ ] **Step 5: 全量回归（M1–M5）**

```bash
{ sleep 4; printf "wipe\n"; sleep 6; printf "state\n"; sleep 1; \
  printf "date 20261128\n"; sleep 1; printf "stamp\nstamp\n"; sleep 1; \
  printf "date 20261129\n"; sleep 1; printf "stamp\n"; sleep 1; printf "state\n"; sleep 1; \
  printf "selftest\n"; sleep 3; printf "reboot\n"; sleep 6; printf "state\n"; sleep 2; } \
| timeout 40 "$CLI" monitor -p COM5 -c baudrate=115200
```

Expected 逐条：
1. wipe 后默认值启动；2. 28 日两盖 → today=2,total=2,streak=1,wk=0x01；3. 29 日一盖 → today=1,total=3,streak=2,wk=0x03；4. selftest fail=0；5. reboot 后 NVS 保留（last=20261129,total=3）。
5. 目视：统计页点阵 28/29 两点亮；进度条"距解锁10"。
6. 待机续航：拔掉 USB，静置 1 小时，再接回读 `state` 电量（粗算 1h 掉电 ≤1.4% ⇒ ≥3 天；若明显更高，先检查 `state` idle 是否为熄屏状态）。

- [ ] **Step 6: 检查点**

M5 与全局验收（无阻塞崩溃、断网计数不丢、重启保留、降级路径可用）。

---

## 范围外（不在本计划）

- BLE 快门自动计数（v1.1）
- 照片墙/存图、心情/地点标签、外壳
- 配网 UI、热点模式

## 已知取舍

- IMU 中断唤醒不可用（M5Unified 0.3.0 无 API）→ 熄屏用 500ms 定时轮询 + 按键/强摇检测，唤醒延迟 ≤0.5s。
- 每次盖章写 8 个 NVS 键；按每日 200 张估算年写入 ~7.3 万次，低于 10 万寿命但在量级内，v1 接受。
- 精灵由 AI 生成图清理而来，非逐像素手绘；若有细节瑕疵在 Task 5 画廊阶段返工。