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