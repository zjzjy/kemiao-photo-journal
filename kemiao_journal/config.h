#pragma once

// 烧录前自行填写；留空则跳过联网校时和手机网页盖章（离线降级路径）
// 真实凭据放同目录 config.local.h（已在 .gitignore，不会提交）
#if __has_include("config.local.h")
#include "config.local.h"
#endif
#ifndef KM_WIFI_SSID
#define KM_WIFI_SSID ""
#endif
#ifndef KM_WIFI_PASS
#define KM_WIFI_PASS ""
#endif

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

#define KM_NET_IDLE_MS (10UL * 60UL * 1000UL)
#define KM_NET_RETRY_MS 15000
#define KM_NET_CONNECT_MAX_MS 120000

#define KM_SHAKE_G 2.2f
#define KM_SHAKE_WINDOW_MS 600
#define KM_SHAKE_COOLDOWN_MS 3000

#define KM_SPRITE_W 96
#define KM_SPRITE_H 96

#define KM_HIST_DAYS 30
#define KM_STAMP_CHIRP_EVERY 10

static const uint32_t KM_TIERS[5] = {10, 50, 200, 500, 1000};
#define KM_TIER_COUNT 5