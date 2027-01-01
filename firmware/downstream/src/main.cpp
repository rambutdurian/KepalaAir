// KepalaAir DOWNSTREAM warning node (second Cytron Maker Feather AIoT S3)
//
// Acts on whichever arrives first:
//   * kepalaair/<site>/up/surge  (fast path, straight from the upstream node via the broker)
//   * kepalaair/<site>/alert     (authoritative, retained, versioned state from the cloud)
//   * WL3 probe gets wet         (last-resort local trigger, works with no cloud at all)
//   * BTN_MANUAL                 (ranger on site)
// EVACUATE is latched in NVS and only released by an alert whose cleared_event_id matches.
// Lead time (siren on -> water at WL3) is measured here on the monotonic clock.
#include <Arduino.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <WiFi.h>
#include <esp_random.h>

#include "config.h"
#include "ka_mqtt.h"
#include "ka_protocol.h"
#include "ka_time.h"
#include "secrets.h"

#define SERVO_BITS 14  // the ESP32-S3 LEDC timer supports 14 bits at most
#if ESP_ARDUINO_VERSION_MAJOR >= 3
#define SERVO_ATTACH() ledcAttach(PIN_SERVO, 50, SERVO_BITS)
#define SERVO_WRITE(duty) ledcWrite(PIN_SERVO, duty)
#else
#define SERVO_CH 2
#define SERVO_ATTACH() (ledcSetup(SERVO_CH, 50, SERVO_BITS), ledcAttachPin(PIN_SERVO, SERVO_CH))
#define SERVO_WRITE(duty) ledcWrite(SERVO_CH, duty)
#endif

enum class Show { STARTING, NORMAL, WATCH, EVACUATE, OFFLINE };

static ka::Mqtt mqtt;
static Preferences prefs;
static char bootId[9];
static uint32_t seq = 0, localEvents = 0;
static char tEvent[64], tHeartbeat[64], tStatus[64], tAlert[64], tSurge[64], tTest[64];

// ---- state (only touched from loop())
static bool latched = false;
static char latchedEvent[40] = "";
static int64_t warningUs = 0;          // monotonic time the siren went on
static bool arrivalReported = false;   // WL3 arrival already sent for this latch
static bool synced = false;            // received an alert since the last (re)connect
static uint32_t alertVersion = 0;
static int64_t alertIssuedMs = 0;
static char hazard[12] = "BOOT";
static bool upOnline = false;
static bool acked = false;
static uint32_t silenceUntil = 0, selfTestUntil = 0;
static float wl3Cm = 0;
static Show shown = Show::STARTING;

static void topic(char* out, const char* suffix) { snprintf(out, 64, KA_ROOT "/%s/%s", KA_SITE, suffix); }

// --------------------------------------------------------------------------- publishing
static void publishEvent(const char* type, const char* eventId, long leadMs = -1) {
  char buf[256];
  int n = snprintf(buf, sizeof buf, "{\"type\":\"%s\",\"event_id\":\"%s\",\"boot_id\":\"%s\",\"seq\":%lu,\"ts\":%lld,\"ts_synced\":%s",
                   type, eventId ? eventId : "", bootId, (unsigned long)++seq, (long long)ka::utcMs(),
                   ka::ntpSynced() ? "true" : "false");
  if (leadMs >= 0) n += snprintf(buf + n, sizeof buf - n, ",\"lead_time_ms\":%ld", leadMs);
  snprintf(buf + n, sizeof buf - n, "}");
  mqtt.publish(tEvent, buf, 1, false);
  Serial.printf("event %s %s %s\n", type, eventId ? eventId : "", leadMs >= 0 ? String(leadMs).c_str() : "");
}

static const char* showName(Show s) {
  switch (s) {
    case Show::NORMAL: return KA_NORMAL;
    case Show::WATCH: return KA_WATCH;
    case Show::EVACUATE: return KA_EVACUATE;
    case Show::OFFLINE: return "OFFLINE";
    default: return "BOOT";
  }
}

static void publishStatus() {
  char buf[220];
  snprintf(buf, sizeof buf,
           "{\"state\":\"online\",\"shown\":\"%s\",\"siren\":%s,\"flag_up\":%s,\"latched\":%s,\"event_id\":\"%s\",\"boot_id\":\"%s\"}",
           showName(shown), (shown == Show::EVACUATE && millis() >= silenceUntil) ? "true" : "false",
           shown == Show::EVACUATE ? "true" : "false", latched ? "true" : "false", latchedEvent, bootId);
  mqtt.publish(tStatus, buf, 1, true);  // reports what was COMMANDED; there is no actuator feedback
}

// --------------------------------------------------------------------------- latch
static void saveLatch() {
  prefs.putBool("latched", latched);
  prefs.putString("event", latchedEvent);
}

static void latch(const char* eventId, const char* why) {
  if (latched) return;
  latched = true;
  strlcpy(latchedEvent, eventId, sizeof latchedEvent);
  warningUs = ka::monoUs();
  arrivalReported = false;
  acked = false;
  silenceUntil = 0;
  saveLatch();
  Serial.printf("*** EVACUATE (%s) %s\n", why, eventId);
  publishEvent(KA_EV_WARNING_ACTIVE, eventId);
}

static void unlatch() {
  latched = false;
  latchedEvent[0] = 0;
  acked = false;
  saveLatch();
  Serial.println("ALL-CLEAR: latch released");
}

static void newLocalEventId(char* out, size_t n) { snprintf(out, n, "dn-%s-%lu", bootId, (unsigned long)++localEvents); }

// --------------------------------------------------------------------------- incoming messages
static void handleSurge(JsonDocument& d) {
  const char* eventId = d["event_id"] | "";
  int64_t tsDetect = d["ts_detect"] | (int64_t)0;
  bool fresh = !ka::ntpSynced() || !(d["ts_synced"] | false) || ka::utcMs() - tsDetect < KA_STALE_SURGE_MS;
  if (*eventId && fresh) latch(eventId, "fast path");
}

static void handleAlert(JsonDocument& d) {
  uint32_t version = d["version"] | 0;
  int64_t issued = d["ts_issued"] | (int64_t)0;
  // ignore stale alerts (e.g. an old retained copy): accept only newer versions,
  // or a newer issue time (covers a cloud service that lost its version counter)
  if (synced && version <= alertVersion && issued <= alertIssuedMs) return;
  alertVersion = version;
  alertIssuedMs = issued;
  synced = true;
  strlcpy(hazard, d["hazard"] | "NORMAL", sizeof hazard);
  upOnline = d["up_online"] | false;
  const char* eventId = d["event_id"] | "";
  const char* cleared = d["cleared_event_id"] | "";

  if (strcmp(hazard, KA_EVACUATE) == 0 && *eventId) {
    if (!latched) latch(eventId, "cloud alert");
    else if (strcmp(latchedEvent, eventId) != 0) {  // converge on the cloud's incident id
      strlcpy(latchedEvent, eventId, sizeof latchedEvent);
      saveLatch();
    }
    acked = strcmp(d["ack"] | "", KA_ACK_DONE) == 0;
  } else if (latched && *cleared && strcmp(cleared, latchedEvent) == 0) {
    unlatch();
  }
  // any other NORMAL/WATCH while latched is ignored: only a matching ALL-CLEAR releases the latch
}

static void handleMessages() {
  ka::MqttMsg m;
  while (mqtt.poll(m)) {
    JsonDocument d;
    if (deserializeJson(d, m.payload)) continue;
    if (strcmp(m.topic, tSurge) == 0) handleSurge(d);
    else if (strcmp(m.topic, tAlert) == 0) handleAlert(d);
    else if (strcmp(m.topic, tTest) == 0 && !latched) {
      selfTestUntil = millis() + SELFTEST_MS;
      publishEvent(KA_EV_TEST, "");
    }
  }
}

// --------------------------------------------------------------------------- WL3 probe
static void sampleWl3() {
  static uint32_t last = 0, dryStart = 0;
  static int wetCount = 0;
  if (millis() - last < WL3_PERIOD_MS) return;
  last = millis();
  digitalWrite(PIN_WL3_PWR, HIGH);
  delayMicroseconds(WL3_SETTLE_US);
  int mv = analogReadMilliVolts(PIN_WL3_SIG);
  digitalWrite(PIN_WL3_PWR, LOW);
  wl3Cm = mv / 500.0f;  // rough display value only; arrival uses the threshold below
  bool wet = mv >= WL3_WET_MV;
  wetCount = wet ? wetCount + 1 : 0;

  if (wetCount == WL3_WET_SAMPLES && !arrivalReported) {
    arrivalReported = true;
    if (latched) {
      long leadMs = (long)((ka::monoUs() - warningUs) / 1000);
      publishEvent(KA_EV_ARRIVAL, latchedEvent, leadMs);
    } else {
      char id[40];
      newLocalEventId(id, sizeof id);
      latch(id, "WL3 local trigger: no warning was received!");
      publishEvent(KA_EV_LOCAL_TRIGGER, id, 0);
    }
  }
  if (!wet) {
    if (!dryStart) dryStart = millis();
    if (!latched && arrivalReported && millis() - dryStart >= WL3_REARM_DRY_MS) arrivalReported = false;
  } else {
    dryStart = 0;
  }
}

// --------------------------------------------------------------------------- buttons
static void handleButtons() {
  static uint32_t testDown = 0, manDown = 0;
  static bool longDone = false;
  uint32_t now = millis();
  bool test = digitalRead(PIN_BTN_TEST) == LOW, man = digitalRead(PIN_BTN_MANUAL) == LOW;

  if (test && !testDown) { testDown = now; longDone = false; }
  if (test && testDown && !longDone && now - testDown >= 3000 && latched) {
    longDone = true;
    silenceUntil = now + SILENCE_MS;
    publishEvent(KA_EV_LOCAL_SILENCE, latchedEvent);
  }
  if (!test && testDown) {
    if (!longDone && now - testDown >= 40 && !latched) {
      selfTestUntil = now + SELFTEST_MS;
      publishEvent(KA_EV_TEST, "");
    }
    testDown = 0;
  }

  if (man && !manDown) manDown = now;
  if (!man && manDown) {
    if (now - manDown >= 40 && !latched) {
      char id[40];
      newLocalEventId(id, sizeof id);
      latch(id, "manual alarm button");
      publishEvent(KA_EV_MANUAL_ALARM, id);
    }
    manDown = 0;
  }
}

// --------------------------------------------------------------------------- outputs
static void setServo(bool up) {
  static int last = -1;
  if (last == (int)up) return;
  last = up;
  uint32_t us = up ? SERVO_UP_US : SERVO_DOWN_US;
  SERVO_WRITE((uint32_t)(us * ((1UL << SERVO_BITS) - 1) / 20000UL));
}

static void drive() {
  uint32_t now = millis();
  bool linkLost = !mqtt.connected() && now - mqtt.disconnectedSinceMs() >= LINK_FAILSAFE_MS;

  Show s;
  if (latched) s = Show::EVACUATE;
  else if (!synced || linkLost || !upOnline) s = Show::OFFLINE;  // never green without fresh, complete information
  else if (strcmp(hazard, KA_WATCH) == 0) s = Show::WATCH;
  else s = Show::NORMAL;
  if (s != shown) {
    shown = s;
    Serial.printf("showing %s\n", showName(s));
    publishStatus();
  }

  bool r = false, y = false, g = false, siren = false;
  if (now < selfTestUntil) {
    r = y = g = siren = (now / 250) % 2;
    setServo(true);
  } else {
    switch (s) {
      case Show::NORMAL: g = true; break;
      case Show::WATCH:
        y = (now / 500) % 2;
        siren = (now % 30000) < 100;  // short chirp every 30 s
        break;
      case Show::EVACUATE:
        r = (now / 100) % 2;
        siren = now >= silenceUntil && (now % 600) < 400;  // 400 ms on / 200 ms off
        break;
      case Show::OFFLINE:
      case Show::STARTING:
        r = (now / 500) % 2;
        y = !r;
        siren = (now % 60000) < 50;  // tiny chirp once a minute so silence is never "normal"
        break;
    }
    setServo(s == Show::EVACUATE);
  }
  digitalWrite(PIN_LED_RED, r);
  digitalWrite(PIN_LED_YELLOW, y);
  digitalWrite(PIN_LED_GREEN, g);
  digitalWrite(PIN_SIREN, siren);
  digitalWrite(PIN_LED_ACK, latched && acked);
}

// --------------------------------------------------------------------------- setup / loop
void setup() {
  Serial.begin(115200);
  for (int p : {PIN_LED_RED, PIN_LED_YELLOW, PIN_LED_GREEN, PIN_SIREN, PIN_LED_ACK, PIN_WL3_PWR}) {
    pinMode(p, OUTPUT);
    digitalWrite(p, LOW);
  }
  pinMode(PIN_VP_EN, OUTPUT);
  digitalWrite(PIN_VP_EN, HIGH);
  pinMode(PIN_BTN_TEST, INPUT_PULLUP);
  pinMode(PIN_BTN_MANUAL, INPUT_PULLUP);
  analogSetPinAttenuation(PIN_WL3_SIG, ADC_11db);
  SERVO_ATTACH();
  setServo(false);

  snprintf(bootId, sizeof bootId, "%08lx", (unsigned long)esp_random());
  topic(tEvent, KA_T_DOWN_EVENT);
  topic(tHeartbeat, KA_T_DOWN_HEARTBEAT);
  topic(tStatus, KA_T_DOWN_STATUS);
  topic(tAlert, KA_T_ALERT);
  topic(tSurge, KA_T_UP_SURGE);
  topic(tTest, KA_T_CMD_TEST);
  Serial.printf("\nKepalaAir downstream, boot_id %s, site %s\n", bootId, KA_SITE);

  // restore an evacuation that was active before a reboot / brown-out: siren back on immediately
  prefs.begin("kepalaair", false);
  if (prefs.getBool("latched", false)) {
    latched = true;
    strlcpy(latchedEvent, prefs.getString("event", "restored").c_str(), sizeof latchedEvent);
    warningUs = ka::monoUs();
    arrivalReported = true;  // lead time unknown after a reboot: do not report a fake one
    Serial.printf("restored EVACUATE latch for %s\n", latchedEvent);
  }
  drive();

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) { drive(); delay(20); }
  Serial.printf("WiFi %s, IP %s\n", WiFi.status() == WL_CONNECTED ? "connected" : "NOT connected",
                WiFi.localIP().toString().c_str());
  if (WiFi.status() == WL_CONNECTED) ka::startNtp(10000);

  static char clientId[32];
  snprintf(clientId, sizeof clientId, "ka-down-%s", bootId);
  ka::MqttConfig cfg;
  cfg.uri = MQTT_URI;
  cfg.caPem = strncmp(MQTT_URI, "mqtts", 5) == 0 ? MQTT_CA_PEM : nullptr;
  cfg.clientId = clientId;
  cfg.username = MQTT_USER;
  cfg.password = MQTT_PASS;
  cfg.willTopic = tStatus;
  if (!mqtt.begin(cfg)) Serial.println("MQTT init failed");
}

void loop() {
  static uint32_t lastHb = 0;
  if (mqtt.takeJustConnected()) {
    synced = false;  // wait for the retained alert before we are allowed to show green
    mqtt.subscribe(tAlert, 1);
    mqtt.subscribe(tSurge, 1);
    mqtt.subscribe(tTest, 1);
    publishStatus();
    if (latched && !arrivalReported) publishEvent(KA_EV_WARNING_ACTIVE, latchedEvent);  // let the cloud know
    Serial.printf("MQTT connected, Wi-Fi signal %d dBm\n", WiFi.RSSI());
  }
  handleMessages();
  sampleWl3();
  handleButtons();
  drive();

  if (millis() - lastHb >= HEARTBEAT_MS) {
    lastHb = millis();
    char buf[200];
    snprintf(buf, sizeof buf, "{\"boot_id\":\"%s\",\"seq\":%lu,\"ts\":%lld,\"uptime_s\":%lu,\"rssi\":%d,\"wl3_cm\":%.2f,\"ts_synced\":%s}",
             bootId, (unsigned long)++seq, (long long)ka::utcMs(), (unsigned long)(millis() / 1000), WiFi.RSSI(), wl3Cm,
             ka::ntpSynced() ? "true" : "false");
    mqtt.publish(tHeartbeat, buf, 0, false);
  }
  delay(5);
}
