#include "ui.h"
#include <Arduino.h>
#include <M5Unified.h>
#include <math.h>
#include "config.h"
#include "sprites.h"
#include "history.h"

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
bool s_paused = false;
uint32_t s_lastDraw = 0;
uint32_t s_blinkUntil = 0;
uint32_t s_nextBlink = 2000;
uint32_t s_fpsWin = 0;
uint32_t s_fpsFrames = 0;
uint32_t s_fpsVal = 0;
char s_netIp[16] = "";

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

void drawWashScene(uint32_t now) {
  float prog = (float)(now - s_animStart) / (float)s_animDur;
  if (prog > 1.0f) prog = 1.0f;

  float sp = prog / 0.12f;
  if (sp > 1.0f) sp = 1.0f;
  float ease = 1.0f - (1.0f - sp) * (1.0f - sp);
  int off = (int)((1.0f - ease) * 46.0f);

  const int cx = 11, cw = 113, ch = 132;
  int cy = 26 + off;
  s_canvas.fillRoundRect(cx + 3, cy + 3, cw, ch, 8, C_LINE);
  s_canvas.fillRoundRect(cx, cy, cw, ch, 8, TFT_WHITE);
  s_canvas.drawRoundRect(cx, cy, cw, ch, 8, C_LINE);

  const int wx = 19, wy = 34 + off, ww = 97, wh = 96;
  s_canvas.fillRect(wx, wy, ww, wh, C_BG);
  s_canvas.pushImage(wx, wy, 96, 96, spr_wash, KM_KEY_COLOR);

  float dp = (prog - 0.12f) / 0.56f;
  if (dp < 0) dp = 0;
  if (dp > 1) dp = 1;
  int revealH = (int)(dp * 96.0f);
  if (revealH < 96) {
    s_canvas.fillRect(wx, wy + revealH, ww, wh - revealH, C_BG);
    if (revealH >= 8) s_canvas.fillRect(wx, wy + revealH - 8, ww, 8, 0xB596);
    if (revealH >= 2) s_canvas.fillRect(wx, wy + revealH - 2, ww, 2, C_FG);
  }

  if (prog >= 0.68f) {
    const int px = 67, py = wy + 48;
    for (int k = 0; k < 8; k++) {
      float ang = k * 0.7854f + (now - s_animStart) * 0.004f;
      int r = 50 + 8 * (k % 3 - 1);
      int x = px + (int)(cosf(ang) * r);
      int y = py + (int)(sinf(ang) * r * 0.8f);
      if (x > 13 && x < 122 && y > cy + 4 && y < cy + ch - 34) {
        s_canvas.fillCircle(x, y, 2, C_FG);
      }
    }
  }

  s_canvas.setFont(&fonts::efontCN_12);
  s_canvas.setTextColor(prog >= 0.68f ? C_FG : C_MUTED);
  s_canvas.setTextDatum(middle_center);
  s_canvas.drawString(prog >= 0.68f ? "洗好啦！" : "正在冲洗…", 67, cy + ch - 16);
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
    case KmAnim::Stamp: {
      spr = spr_stamp;
      uint32_t t = now - s_animStart;
      yoff = (t < 120) ? -8 + (int)(t * 8 / 120) : 0;
      break;
    }
    case KmAnim::Undo: spr = spr_idle; break;
    case KmAnim::UndoFail: spr = spr_idle; break;
    case KmAnim::Checkin: spr = spr_cheer; break;
    case KmAnim::Unlock: spr = unlockSprite(s_animLvl); break;
    case KmAnim::Grumpy: spr = spr_grumpy; break;
    case KmAnim::WakeDay: spr = spr_blink; break;
    case KmAnim::Milestone: spr = spr_cheer; break;
    default: break;
  }

  if (s_anim == KmAnim::Wash) {
    drawWashScene(now);
    return;
  }

  s_canvas.pushImage(SPR_X, SPR_Y + yoff, 96, 96, spr, KM_KEY_COLOR);

  if (s_anim == KmAnim::Checkin || s_anim == KmAnim::Unlock ||
      s_anim == KmAnim::Milestone ||
      (s_anim == KmAnim::Stamp && s_in.js.total > 0 &&
       s_in.js.total % KM_STAMP_CHIRP_EVERY == 0)) {
    drawSparkles(now);
  }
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

  if (s_netIp[0]) {
    s_canvas.setFont(&fonts::efontCN_12);
    s_canvas.setTextColor(C_BAR);
    s_canvas.setTextDatum(middle_center);
    s_canvas.drawString(s_netIp, 67, 228);
  }

  if (s_anim == KmAnim::UndoFail) {
    s_canvas.setTextColor(C_RED);
    s_canvas.drawString("没有可撤销的", 67, 128);
  } else if (s_anim == KmAnim::Unlock) {
    char lb[16];
    uint8_t lv = s_animLvl ? s_animLvl : 1;
    snprintf(lb, sizeof(lb), "解锁 %lu 张", (unsigned long)KM_TIERS[lv - 1]);
    s_canvas.drawString(lb, 67, 128);
  } else if (s_anim == KmAnim::Milestone) {
    char lb[16];
    snprintf(lb, sizeof(lb), "连续%u天！", (unsigned)s_animLvl);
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
  s_canvas.drawString("克喵手账", 67, 28);

  s_canvas.setFont(&fonts::efontCN_16);
  s_canvas.setTextColor(C_FG);
  char buf[40];
  if (td < 0) snprintf(buf, sizeof(buf), "今日 ? 张");
  else snprintf(buf, sizeof(buf), "今日 %d 张", (int)td);
  s_canvas.drawString(buf, 67, 50);
  snprintf(buf, sizeof(buf), "累计 %lu 张", (unsigned long)s_in.js.total);
  s_canvas.drawString(buf, 67, 74);

  s_canvas.setFont(&fonts::efontCN_12);
  snprintf(buf, sizeof(buf), "连续 %u 天 · 最长 %u 天", (unsigned)st, (unsigned)s_in.js.best);
  s_canvas.drawString(buf, 67, 96);

  uint16_t h7[7];
  uint16_t h30[KM_HIST_DAYS];
  if (s_in.dateKnown) {
    hist::lastNDays(s_in.today, h7, 7);
    hist::lastNDays(s_in.today, h30, KM_HIST_DAYS);
  } else {
    memset(h7, 0, sizeof(h7));
    memset(h30, 0, sizeof(h30));
  }

  s_canvas.setTextColor(C_MUTED);
  s_canvas.setTextDatum(middle_left);
  s_canvas.drawString("近7天", 10, 114);
  s_canvas.setTextDatum(middle_right);
  if (s_in.dateKnown) {
    uint32_t sum = 0;
    uint8_t active = 0;
    for (int i = 0; i < 7; i++) {
      sum += h7[i];
      if (h7[i]) active++;
    }
    snprintf(buf, sizeof(buf), "共%lu张·%u天", (unsigned long)sum, (unsigned)active);
  } else {
    strcpy(buf, "--");
  }
  s_canvas.drawString(buf, 125, 114);

  uint16_t dots = journal::weekDots(s_in.js, s_in.today, s_in.dateKnown);
  int x0 = 26;
  for (int i = 0; i < 7; i++) {
    int cx = x0 + (6 - i) * 14;
    if (dots & (1u << i)) s_canvas.fillCircle(cx, 130, 5, C_FG);
    else s_canvas.drawCircle(cx, 130, 5, C_LINE);
  }
  s_canvas.drawCircle(x0 + 6 * 14, 130, 7, C_FG);

  s_canvas.setTextDatum(middle_left);
  s_canvas.drawString("近30天", 10, 148);
  s_canvas.setTextDatum(middle_right);
  if (s_in.dateKnown) {
    uint32_t sum = 0;
    for (int i = 0; i < KM_HIST_DAYS; i++) sum += h30[i];
    snprintf(buf, sizeof(buf), "共%lu张", (unsigned long)sum);
  } else {
    strcpy(buf, "--");
  }
  s_canvas.drawString(buf, 125, 148);

  uint16_t maxv = 1;
  for (int i = 0; i < KM_HIST_DAYS; i++) {
    if (h30[i] > maxv) maxv = h30[i];
  }
  const int baseY = 192, maxH = 34, bw = 3;
  for (int i = 0; i < KM_HIST_DAYS; i++) {
    int x = 8 + (KM_HIST_DAYS - 1 - i) * 4;
    uint16_t v = h30[i];
    if (v) {
      int bh = (int)v * maxH / maxv;
      if (bh < 2) bh = 2;
      s_canvas.fillRect(x, baseY - bh, bw, bh, (i == 0) ? C_FG : C_BAR);
    } else {
      s_canvas.fillRect(x, baseY - 1, bw, 1, C_LINE);
    }
  }

  drawProgress(20, 202, 95, 10);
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
  s_netIp[0] = 0;
  if (in.netOn && in.netIp) {
    strncpy(s_netIp, in.netIp, sizeof(s_netIp) - 1);
    s_netIp[sizeof(s_netIp) - 1] = 0;
  }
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
    case KmAnim::Stamp: s_animDur = 900; break;
    case KmAnim::Undo: s_animDur = 350; break;
    case KmAnim::UndoFail: s_animDur = 450; break;
    case KmAnim::Checkin: s_animDur = 900; break;
    case KmAnim::Unlock: s_animDur = 1600; break;
    case KmAnim::Wash: s_animDur = 2200; break;
    case KmAnim::Milestone: s_animDur = 1400; break;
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

void ui::setPaused(bool paused) {
  if (s_paused == paused) return;
  s_paused = paused;
  if (!paused) s_dirty = true;
}

void ui::update() {
  if (s_paused) return;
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
  else if (s_page == KmPage::Home) period = 100;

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