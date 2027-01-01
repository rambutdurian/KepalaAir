// KepalaAir UPSTREAM sensor node (Cytron Maker Feather AIoT S3, ESP32-S3)
//
// 10 Hz: power strips -> read ADC1 -> calibrate -> SurgeDetector -> up/surge (QoS1) on a fast rise
//  1 Hz: up/telemetry with level, rise rate, rain and local WATCH state (5 Hz for 30 s after a surge)
//  2 s : up/heartbeat
// Last Will: retained {"state":"offline"} on up/status
//
// Onboard RGB: blue blink = connecting, green = NORMAL, yellow = WATCH, red flash = surge sent,
//              white = calibration mode, purple flash = sending buffered telemetry
// Hold the user button 3 s to enter/leave calibration mode (see docs/calibration.md).
#include <Arduino.h>
#include <RTClib.h>
#include <WiFi.h>
#include <Wire.h>
#include <esp_random.h>

#include "calibration.h"
#include "config.h"
#include "detector.h"
#include "ka_mqtt.h"
#include "ka_protocol.h"
#include "ka_time.h"
#include "secrets.h"

// Bench test build (pio run -e bench): no Wi-Fi, no broker. Readings go to the serial monitor
// and the LED shows the local state, so the node can be checked on its own.
#ifdef KA_BENCH
static const bool BENCH = true;
#else
static const bool BENCH = false;
#endif

static ka::Mqtt mqtt;
static RTC_DS3231 rtc;
static bool rtcOk = false;
static SurgeDetector det;

static char bootId[9];
static uint32_t seq = 0;
static uint32_t eventCount = 0;
static char tTelemetry[64], tSurge[64], tHeartbeat[64], tStatus[64];

// shared between sampler task and loop()
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
struct Snapshot {
  float wl1, wl2, level, rise;
  float mv1, mv2, mvRain;  // raw readings, printed by the bench build
  int rainPct;
  bool watch;
  const char* watchReason;
  const char* fault;
};
static Snapshot snap = {};
static volatile uint32_t fastUntil = 0;
static volatile uint32_t surgeFlashUntil = 0;
static volatile bool calMode = false;
static volatile float calMv1 = 0, calMv2 = 0;  // last raw readings, for calibration MARK lines

static uint32_t nextSeq() {  // called from two tasks
  portENTER_CRITICAL(&mux);
  uint32_t v = ++seq;
  portEXIT_CRITICAL(&mux);
  return v;
}

// --------------------------------------------------------------------------- offline buffer
struct Buffered {
  uint32_t seq;
  int64_t ts;
  bool synced;
  Snapshot s;
};
static Buffered ring[OFFLINE_BUFFER_N];
static int ringHead = 0, ringCount = 0;

static void bufferPush(const Buffered& b) {
  ring[(ringHead + ringCount) % OFFLINE_BUFFER_N] = b;
  if (ringCount < OFFLINE_BUFFER_N) ringCount++;
  else ringHead = (ringHead + 1) % OFFLINE_BUFFER_N;  // overwrite oldest
}

// --------------------------------------------------------------------------- helpers
static void topic(char* out, const char* suffix) { snprintf(out, 64, KA_ROOT "/%s/%s", KA_SITE, suffix); }

static float readMv(int sigPin) { return (float)analogReadMilliVolts(sigPin); }

static void rgb(uint8_t r, uint8_t g, uint8_t b) { neopixelWrite(PIN_RGB, r, g, b); }

static int rainPercent(float mv) {
  float pct = (RAIN_DRY_MV - mv) * 100.0f / (RAIN_DRY_MV - RAIN_WET_MV);
  return (int)constrain(pct, 0.0f, 100.0f);
}

static int formatTelemetry(char* buf, size_t n, uint32_t sq, int64_t ts, bool synced, const Snapshot& s, bool replay) {
  return snprintf(buf, n,
                  "{\"boot_id\":\"%s\",\"seq\":%lu,\"ts\":%lld,\"ts_synced\":%s,\"wl1_cm\":%.2f,\"wl2_cm\":%.2f,"
                  "\"level_cm\":%.2f,\"rise_cms\":%.3f,\"rain_pct\":%d,\"local_state\":\"%s\"%s%s%s}",
                  bootId, (unsigned long)sq, (long long)ts, synced ? "true" : "false", s.wl1, s.wl2, s.level, s.rise,
                  s.rainPct, s.watch ? KA_WATCH : KA_NORMAL, s.watch ? ",\"watch_reason\":\"" : "",
                  s.watch ? s.watchReason : "", s.watch ? "\"" : "");
}

// --------------------------------------------------------------------------- 10 Hz sampler task
static void publishSurge(SurgeDetector::Trigger t) {
  char eventId[32], buf[256];
  snprintf(eventId, sizeof eventId, "up-%s-%lu", bootId, (unsigned long)++eventCount);
  snprintf(buf, sizeof buf,
           "{\"event_id\":\"%s\",\"boot_id\":\"%s\",\"seq\":%lu,\"ts_detect\":%lld,\"ts_synced\":%s,"
           "\"level_cm\":%.2f,\"rise_cms\":%.3f,\"confirm\":\"%s\"}",
           eventId, bootId, (unsigned long)nextSeq(), (long long)ka::utcMs(), ka::ntpSynced() ? "true" : "false",
           det.levelCm(), det.riseCms(), SurgeDetector::name(t));
  mqtt.publish(tSurge, buf, 1, false);  // QoS1, never retained, never replayed from the RAM buffer
  Serial.printf("SURGE %s rise=%.2f cm/s level=%.2f cm (%s)\n", eventId, det.riseCms(), det.levelCm(), SurgeDetector::name(t));
  tone(PIN_BUZZER, 2700, 150);
}

static void samplerTask(void*) {
  TickType_t last = xTaskGetTickCount();
  uint32_t lastSurge = 0, rainSince = 0, slowRiseSince = 0, watchLast = 0, orderFaultSince = 0;
  bool everSurged = false;
  for (;;) {
    vTaskDelayUntil(&last, pdMS_TO_TICKS(SAMPLE_PERIOD_MS));
    // power -> settle -> read -> power off (less electrolysis on the strips)
    digitalWrite(PIN_WL1_PWR, HIGH);
    digitalWrite(PIN_WL2_PWR, HIGH);
    digitalWrite(PIN_RAIN_PWR, HIGH);
    vTaskDelay(pdMS_TO_TICKS(SENSOR_SETTLE_MS));
    float mv1 = 0, mv2 = 0, mvRain = 0;  // averaged: single readings move by about 150 mV in still water
    for (int i = 0; i < ADC_AVG_N; i++) {
      mv1 += readMv(PIN_WL1_SIG) / ADC_AVG_N;
      mv2 += readMv(PIN_WL2_SIG) / ADC_AVG_N;
      mvRain += readMv(PIN_RAIN_SIG) / ADC_AVG_N;
      vTaskDelay(pdMS_TO_TICKS(1));
    }
    digitalWrite(PIN_WL1_PWR, LOW);
    digitalWrite(PIN_WL2_PWR, LOW);
    digitalWrite(PIN_RAIN_PWR, LOW);

    if (calMode) {
      calMv1 = mv1;
      calMv2 = mv2;
      static uint32_t lastPrint = 0;
      if (millis() - lastPrint >= 500) {
        lastPrint = millis();
        Serial.printf("RAW,%lu,%.0f,%.0f,%.0f\n", (unsigned long)millis(), mv1, mv2, mvRain);
      }
      continue;
    }

    float cm1 = calLookup(CAL_WL1, mv1), cm2 = calLookup(CAL_WL2, mv2);
    SurgeDetector::Trigger trig = det.step(cm1, cm2);
    uint32_t now = millis();

    if (trig != SurgeDetector::NONE && (!everSurged || now - lastSurge >= SURGE_COOLDOWN_MS)) {
      everSurged = true;
      lastSurge = now;
      fastUntil = now + FAST_MODE_MS;
      surgeFlashUntil = now + 5000;
      publishSurge(trig);
    }

    // local WATCH rule
    int rain = rainPercent(mvRain);
    rainSince = rain >= RAIN_WET_PCT ? (rainSince ? rainSince : now) : 0;
    bool raining = rainSince && now - rainSince >= RAIN_MIN_MS;
    slowRiseSince = det.riseCms() >= R_WATCH_CMS ? (slowRiseSince ? slowRiseSince : now) : 0;
    bool slowRise = slowRiseSince && now - slowRiseSince >= R_WATCH_HOLD_MS;
    const char* reason = nullptr;
    if (raining && slowRise) reason = "rain + slow rise upstream";
    else if (det.levelCm() >= L_WATCH_CM) reason = "high water upstream";
    if (reason) watchLast = now;

    // sensor fault checks
    const char* fault = nullptr;
    if (mv1 > ADC_RAIL_MV || mv2 > ADC_RAIL_MV) fault = "ADC_RAIL";
    bool orderBad = det.wl2Filtered() >= WL_WET_CM && det.wl1Filtered() < WL_WET_CM;
    orderFaultSince = orderBad ? (orderFaultSince ? orderFaultSince : now) : 0;
    if (orderFaultSince && now - orderFaultSince >= FAULT_ORDER_MS) fault = "WL_ORDER";

    portENTER_CRITICAL(&mux);
    snap.wl1 = det.wl1Filtered();
    snap.wl2 = det.wl2Filtered();
    snap.level = det.levelCm();
    snap.rise = det.riseCms();
    snap.mv1 = mv1;
    snap.mv2 = mv2;
    snap.mvRain = mvRain;
    snap.rainPct = rain;
    bool holdWatch = watchLast && now - watchLast < WATCH_HOLD_MS;
    snap.watch = holdWatch;
    if (reason) snap.watchReason = reason;
    snap.fault = fault;
    portEXIT_CRITICAL(&mux);
  }
}

// --------------------------------------------------------------------------- setup
static void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // modem sleep adds 100+ ms latency
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    rgb(0, 0, (millis() / 250) % 2 ? 40 : 0);
    delay(50);
  }
  Serial.printf("WiFi %s, IP %s\n", WiFi.status() == WL_CONNECTED ? "connected" : "NOT connected",
                WiFi.localIP().toString().c_str());
}

static void setupTime() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  rtcOk = rtc.begin();
  bool ntp = WiFi.status() == WL_CONNECTED && ka::startNtp(10000);
  if (ntp) {
    if (rtcOk) rtc.adjust(DateTime((uint32_t)time(nullptr)));
    Serial.println("time: NTP synced (RTC updated)");
  } else if (rtcOk && !rtc.lostPower()) {
    struct timeval tv = {(time_t)rtc.now().unixtime(), 0};
    settimeofday(&tv, nullptr);
    Serial.println("time: from DS3231 (ts_synced=false until NTP succeeds)");
  } else {
    Serial.println("time: NO valid clock");
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_VP_EN, OUTPUT);
  digitalWrite(PIN_VP_EN, HIGH);
  for (int p : {PIN_WL1_PWR, PIN_WL2_PWR, PIN_RAIN_PWR}) {
    pinMode(p, OUTPUT);
    digitalWrite(p, LOW);
  }
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);  // full 0..~3.1 V range
  rgb(0, 0, 40);

  snprintf(bootId, sizeof bootId, "%08lx", (unsigned long)esp_random());
  topic(tTelemetry, KA_T_UP_TELEMETRY);
  topic(tSurge, KA_T_UP_SURGE);
  topic(tHeartbeat, KA_T_UP_HEARTBEAT);
  topic(tStatus, KA_T_UP_STATUS);
  Serial.printf("\nKepalaAir upstream, boot_id %s, site %s\n", bootId, KA_SITE);

  if (BENCH) Serial.println("BENCH TEST build: Wi-Fi and MQTT are off");
  else connectWifi();
  setupTime();

  static char clientId[32];
  snprintf(clientId, sizeof clientId, "ka-up-%s", bootId);
  ka::MqttConfig cfg;
  cfg.uri = MQTT_URI;
  cfg.caPem = strncmp(MQTT_URI, "mqtts", 5) == 0 ? MQTT_CA_PEM : nullptr;
  cfg.clientId = clientId;
  cfg.username = MQTT_USER;
  cfg.password = MQTT_PASS;
  cfg.willTopic = tStatus;
  if (!BENCH && !mqtt.begin(cfg)) Serial.println("MQTT init failed");

  // the sampler gets its own task so Wi-Fi / MQTT work never delays a sample
  xTaskCreatePinnedToCore(samplerTask, "sampler", 6144, nullptr, 5, nullptr, 1);
}

// --------------------------------------------------------------------------- bench test output
static void printBench(const Snapshot& s) {
  char clock[24] = "NOT FOUND";
  if (rtcOk) {
    DateTime t = rtc.now();
    snprintf(clock, sizeof clock, "%02d:%02d:%02d%s", t.hour(), t.minute(), t.second(), rtc.lostPower() ? " (not set)" : "");
  }
  Serial.printf("WL1 %4.0f mV %.1f cm | WL2 %4.0f mV %.1f cm | rain %4.0f mV %3d%% | rise %5.2f cm/s | clock %s | %s%s%s\n",
                s.mv1, s.wl1, s.mv2, s.wl2, s.mvRain, s.rainPct, s.rise, clock, s.watch ? KA_WATCH : KA_NORMAL,
                s.fault ? " | FAULT " : "", s.fault ? s.fault : "");
}

// --------------------------------------------------------------------------- loop: reporting + UI
void loop() {
  static uint32_t lastTel = 0, lastHb = 0, btnDown = 0;
  uint32_t now = millis();

  if (mqtt.takeJustConnected()) {
    char buf[160];
    snprintf(buf, sizeof buf, "{\"state\":\"online\",\"fw\":\"%s\",\"boot_id\":\"%s\",\"ip\":\"%s\"}", __DATE__,
             bootId, WiFi.localIP().toString().c_str());
    mqtt.publish(tStatus, buf, 1, true);
    Serial.printf("MQTT connected, Wi-Fi signal %d dBm\n", WiFi.RSSI());
  }

  Snapshot s;
  portENTER_CRITICAL(&mux);
  s = snap;
  portEXIT_CRITICAL(&mux);

  // telemetry (buffer it in RAM while offline; replayed later with "replay":true, never acted on)
  uint32_t period = now < fastUntil ? TELEMETRY_FAST_MS : TELEMETRY_MS;
  if (BENCH && !calMode && now - lastTel >= TELEMETRY_MS) {
    lastTel = now;
    printBench(s);
  } else if (!BENCH && !calMode && now - lastTel >= period) {
    lastTel = now;
    char buf[400];
    Buffered b = {nextSeq(), ka::utcMs(), ka::ntpSynced(), s};
    if (mqtt.connected()) {
      formatTelemetry(buf, sizeof buf, b.seq, b.ts, b.synced, s, false);
      if (!mqtt.publish(tTelemetry, buf, 0, false)) bufferPush(b);
    } else {
      bufferPush(b);
    }
  }
  // flush the buffer a few messages per loop once we are back online
  if (mqtt.connected() && ringCount > 0) {
    for (int i = 0; i < 5 && ringCount > 0 && mqtt.room() > 10; i++) {  // leave room for live messages
      char buf[420];
      const Buffered& b = ring[ringHead];
      int n = formatTelemetry(buf, sizeof buf - 20, b.seq, b.ts, b.synced, b.s, true);
      // insert ,"replay":true before the closing brace
      if (n > 0 && n < (int)sizeof buf - 20) strcpy(buf + n - 1, ",\"replay\":true}");
      if (!mqtt.publish(tTelemetry, buf, 0, false)) break;  // try again in the next loop
      ringHead = (ringHead + 1) % OFFLINE_BUFFER_N;
      ringCount--;
    }
  }

  if (!BENCH && now - lastHb >= HEARTBEAT_MS) {
    lastHb = now;
    char buf[300];
    float vbat = analogReadMilliVolts(PIN_VBAT) / VBAT_DIVIDER / 1000.0f;
    snprintf(buf, sizeof buf,
             "{\"boot_id\":\"%s\",\"seq\":%lu,\"ts\":%lld,\"uptime_s\":%lu,\"rssi\":%d,\"batt_v\":%.2f,"
             "\"queued\":%d,\"sensor_fault\":%s%s%s,\"rtc_ok\":%s,\"ts_synced\":%s}",
             bootId, (unsigned long)nextSeq(), (long long)ka::utcMs(), (unsigned long)(now / 1000), WiFi.RSSI(), vbat,
             ringCount, s.fault ? "\"" : "", s.fault ? s.fault : "null", s.fault ? "\"" : "", rtcOk ? "true" : "false",
             ka::ntpSynced() ? "true" : "false");
    mqtt.publish(tHeartbeat, buf, 0, false);
  }

  // button: hold 3 s = calibration mode on/off; short press in cal mode = print a marker line
  bool pressed = digitalRead(PIN_BUTTON) == LOW;
  if (pressed && !btnDown) btnDown = now;
  if (!pressed && btnDown) {
    uint32_t held = now - btnDown;
    btnDown = 0;
    if (held >= 3000) {
      calMode = !calMode;
      Serial.printf("calibration mode %s\n", calMode ? "ON: lower the water in 0.5 cm steps, press the button at each step" : "OFF");
    } else if (held >= 30 && calMode) {
      static int step = 0;
      Serial.printf("MARK,%d,%.0f,%.0f\n", step++, (float)calMv1, (float)calMv2);
    }
  }

  // status LED
  if (calMode) rgb(30, 30, 30);
  else if (!BENCH && !mqtt.connected()) rgb(0, 0, (now / 250) % 2 ? 40 : 0);
  else if (now < surgeFlashUntil) rgb((now / 100) % 2 ? 60 : 0, 0, 0);
  else if (ringCount > 0) rgb((now / 150) % 2 ? 30 : 0, 0, 30);
  else if (s.watch) rgb(40, 25, 0);
  else rgb(0, 30, 0);

  delay(10);
}
