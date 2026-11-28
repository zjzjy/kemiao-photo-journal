#include "net.h"
#include <Arduino.h>
#include <M5Unified.h>
#include <WiFi.h>
#include <WebServer.h>
#include "config.h"
#include "web_page.h"

namespace {
WebServer s_server(80);
bool s_cfg = false;
bool s_want = false;
bool s_serverUp = false;
bool s_activity = false;
char s_ip[16] = "";
uint32_t s_wantSince = 0;
uint32_t s_lastReq = 0;
uint32_t s_lastRetry = 0;
uint32_t s_reqs = 0;
net::StampFn s_stampFn = nullptr;
net::StateFn s_stateFn = nullptr;

void fillIp() {
  IPAddress ip = WiFi.localIP();
  snprintf(s_ip, sizeof(s_ip), "%u.%u.%u.%u", ip[0], ip[1], ip[2], ip[3]);
}

void noteReq() {
  s_lastReq = millis();
  s_activity = true;
  s_reqs++;
}

void handleRoot() {
  noteReq();
  s_server.sendHeader("Cache-Control", "no-store");
  s_server.send_P(200, "text/html; charset=utf-8", KEMIAO_PAGE);
}

void handleState() {
  noteReq();
  net::HttpState st{};
  if (s_stateFn) st = s_stateFn();
  char b[128];
  snprintf(b, sizeof(b),
           "{\"ok\":1,\"total\":%lu,\"today\":%d,\"streak\":%u,\"known\":%d,\"ip\":\"%s\"}",
           (unsigned long)st.total, (int)st.today, (unsigned)st.streak,
           (int)st.known, s_ip);
  s_server.send(200, "application/json", b);
}

void handleStamp() {
  noteReq();
  net::StampInfo r{};
  bool ok = s_stampFn && s_stampFn(r);
  char b[160];
  snprintf(b, sizeof(b),
           "{\"ok\":%d,\"total\":%lu,\"today\":%d,\"streak\":%u,"
           "\"event\":%u,\"unlock\":%u,\"milestone\":%d}",
           (int)ok, (unsigned long)r.total, (int)r.today, (unsigned)r.streak,
           (unsigned)r.event, (unsigned)r.unlock, (int)r.milestone);
  s_server.send(200, "application/json", b);
}

void handleFavicon() { s_server.send(204); }
}  // namespace

void net::begin(StampFn stampFn, StateFn stateFn) {
  s_stampFn = stampFn;
  s_stateFn = stateFn;
  s_cfg = strlen(KM_WIFI_SSID) > 0;
  s_server.on("/", HTTP_GET, handleRoot);
  s_server.on("/state", HTTP_GET, handleState);
  s_server.on("/stamp", HTTP_POST, handleStamp);
  s_server.on("/favicon.ico", HTTP_GET, handleFavicon);
  s_server.onNotFound([]() { s_server.send(404, "text/plain", "not found"); });
  if (s_cfg) wake();
}

bool net::configured() { return s_cfg; }
bool net::wants() { return s_cfg && s_want; }
bool net::active() { return s_want && WiFi.status() == WL_CONNECTED; }

void net::wake() {
  if (!s_cfg || s_want) return;
  s_want = true;
  s_wantSince = millis();
  s_lastRetry = millis() - KM_NET_RETRY_MS;
  WiFi.mode(WIFI_STA);
  WiFi.begin(KM_WIFI_SSID, KM_WIFI_PASS);
}

void net::off() {
  s_want = false;
  s_serverUp = false;
  s_ip[0] = 0;
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

bool net::ensureConnected(uint32_t timeoutMs) {
  if (!s_cfg) return false;
  if (!s_want) {
    s_want = true;
    s_wantSince = millis();
    WiFi.mode(WIFI_STA);
    WiFi.begin(KM_WIFI_SSID, KM_WIFI_PASS);
  } else if (WiFi.status() != WL_CONNECTED) {
    WiFi.begin(KM_WIFI_SSID, KM_WIFI_PASS);
  }
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) delay(50);
  return WiFi.status() == WL_CONNECTED;
}

void net::update() {
  if (!s_cfg || !s_want) return;
  if (WiFi.status() == WL_CONNECTED) {
    if (!s_serverUp) {
      s_server.begin();
      s_serverUp = true;
      s_lastReq = millis();
      fillIp();
      Serial.printf("NET up ip=%s\n", s_ip);
    }
    s_server.handleClient();
    if (!M5.Power.isCharging() && (uint32_t)(millis() - s_lastReq) > KM_NET_IDLE_MS) {
      Serial.println("NET idle off");
      off();
    }
    return;
  }
  if (s_serverUp) {
    s_serverUp = false;
    s_ip[0] = 0;
    Serial.println("NET lost");
  }
  if ((uint32_t)(millis() - s_wantSince) > KM_NET_CONNECT_MAX_MS) {
    Serial.println("NET giveup");
    off();
    return;
  }
  if ((uint32_t)(millis() - s_lastRetry) >= KM_NET_RETRY_MS) {
    s_lastRetry = millis();
    WiFi.reconnect();
  }
}

bool net::consumeActivity() {
  bool a = s_activity;
  s_activity = false;
  return a;
}

const char* net::ip() { return s_ip; }

void net::debugPrint() {
  Serial.printf("NET cfg=%d want=%d conn=%d ip=%s req=%lu status=%d\n",
                (int)s_cfg, (int)s_want, (int)(WiFi.status() == WL_CONNECTED),
                s_ip[0] ? s_ip : "-", (unsigned long)s_reqs, (int)WiFi.status());
}

void net::scanPrint() {
  int n = WiFi.scanNetworks();
  Serial.printf("SCAN n=%d\n", n);
  for (int i = 0; i < n && i < 15; i++) {
    Serial.printf("AP rssi=%d ch=%d auth=%d ssid=\"%s\"\n",
                  WiFi.RSSI(i), WiFi.channel(i),
                  (int)WiFi.encryptionType(i), WiFi.SSID(i).c_str());
  }
  Serial.printf("SCAN cfgssid=\"%s\" len=%u\n", KM_WIFI_SSID,
                (unsigned)strlen(KM_WIFI_SSID));
}