#include "ka_mqtt.h"

#include <esp_idf_version.h>

namespace ka {

static const int TX_QUEUE_N = 16, TX_RESERVED = 4;
static const char* kOffline = "{\"state\":\"offline\"}";

bool Mqtt::begin(const MqttConfig& c) {
  rx_ = xQueueCreate(8, sizeof(MqttMsg));
  tx_ = xQueueCreate(TX_QUEUE_N, sizeof(TxMsg));
  if (!rx_ || !tx_) return false;
  disconnectedAt_ = millis();

  esp_mqtt_client_config_t cfg = {};
#if ESP_IDF_VERSION_MAJOR >= 5
  // Arduino-ESP32 3.x (ESP-IDF 5.x): nested config structure
  cfg.broker.address.uri = c.uri;
  if (c.caPem) cfg.broker.verification.certificate = c.caPem;
  cfg.credentials.client_id = c.clientId;
  cfg.credentials.username = c.username;
  cfg.credentials.authentication.password = c.password;
  cfg.session.last_will.topic = c.willTopic;
  cfg.session.last_will.msg = kOffline;
  cfg.session.last_will.qos = 1;
  cfg.session.last_will.retain = 1;
  cfg.session.keepalive = c.keepaliveS;
  cfg.network.reconnect_timeout_ms = 2000;
  cfg.network.timeout_ms = 5000;
  cfg.buffer.size = 1024;
#else
  // Arduino-ESP32 2.x (ESP-IDF 4.4): flat config structure
  cfg.uri = c.uri;
  if (c.caPem) cfg.cert_pem = c.caPem;
  cfg.client_id = c.clientId;
  cfg.username = c.username;
  cfg.password = c.password;
  cfg.lwt_topic = c.willTopic;
  cfg.lwt_msg = kOffline;
  cfg.lwt_qos = 1;
  cfg.lwt_retain = 1;
  cfg.keepalive = c.keepaliveS;
  cfg.reconnect_timeout_ms = 2000;
  cfg.network_timeout_ms = 5000;
  cfg.buffer_size = 1024;
#endif

  client_ = esp_mqtt_client_init(&cfg);
  if (!client_) return false;
  esp_mqtt_client_register_event(client_, (esp_mqtt_event_id_t)ESP_EVENT_ANY_ID, &Mqtt::onEvent, this);
  if (xTaskCreate(&Mqtt::txTask, "mqtt_tx", 8192, this, 5, nullptr) != pdPASS) return false;
  return esp_mqtt_client_start(client_) == ESP_OK;
}

void Mqtt::onEvent(void* arg, esp_event_base_t, int32_t id, void* data) {
  Mqtt* self = static_cast<Mqtt*>(arg);
  auto* ev = static_cast<esp_mqtt_event_handle_t>(data);
  switch ((esp_mqtt_event_id_t)id) {
    case MQTT_EVENT_CONNECTED:
      self->connected_ = true;
      self->justConnected_ = true;
      break;
    case MQTT_EVENT_DISCONNECTED:
      if (self->connected_) self->disconnectedAt_ = millis();
      self->connected_ = false;
      break;
    case MQTT_EVENT_ERROR: {
      // say why in plain words: this is the first thing to check when a node stays offline
      int rc = ev->error_handle ? (int)ev->error_handle->connect_return_code : 0;
      if (ev->error_handle && ev->error_handle->error_type == MQTT_ERROR_TYPE_CONNECTION_REFUSED)
        Serial.printf("MQTT refused (code %d): check MQTT_USER and MQTT_PASS\n", rc);
      else
        Serial.println("MQTT cannot reach the server: check Wi-Fi, MQTT_URI, port 8883 and the certificate");
      break;
    }
    case MQTT_EVENT_DATA: {
      // Our messages are small; ignore fragments of anything larger than the buffer.
      if (ev->current_data_offset != 0 || ev->total_data_len > ev->data_len) break;
      MqttMsg m;
      int tl = min(ev->topic_len, (int)sizeof(m.topic) - 1);
      int dl = min(ev->data_len, (int)sizeof(m.payload) - 1);
      memcpy(m.topic, ev->topic, tl);
      m.topic[tl] = 0;
      memcpy(m.payload, ev->data, dl);
      m.payload[dl] = 0;
      xQueueSend(self->rx_, &m, 0);  // drop if the queue is full rather than block the MQTT task
      break;
    }
    default:
      break;
  }
}

bool Mqtt::publish(const char* topic, const char* payload, int qos, bool retain) {
  if (!client_ || !tx_) return false;
  if (qos == 0 && !connected_) return false;              // QoS0 while offline is pointless
  if (qos == 0 && room() <= TX_RESERVED) return false;    // keep places free for surge and status messages
  if (strlen(topic) >= sizeof(MqttMsg::topic) || strlen(payload) >= sizeof(MqttMsg::payload)) return false;
  TxMsg t;
  strcpy(t.m.topic, topic);
  strcpy(t.m.payload, payload);
  t.qos = qos;
  t.retain = retain;
  return xQueueSend(tx_, &t, 0) == pdTRUE;
}

// esp_mqtt_client_publish() sends at once but can block on a bad link, so it runs in its own task and the
// 10 Hz sampler never waits. esp_mqtt_client_enqueue() alone would wait for the MQTT task to wake up.
void Mqtt::txTask(void* arg) {
  Mqtt* self = static_cast<Mqtt*>(arg);
  static TxMsg t;
  for (;;) {
    if (xQueueReceive(self->tx_, &t, portMAX_DELAY) != pdTRUE) continue;
    if (self->connected_)
      esp_mqtt_client_publish(self->client_, t.m.topic, t.m.payload, 0, t.qos, t.retain ? 1 : 0);
    else if (t.qos > 0)
      esp_mqtt_client_enqueue(self->client_, t.m.topic, t.m.payload, 0, t.qos, t.retain ? 1 : 0, true);
  }
}

bool Mqtt::subscribe(const char* topic, int qos) {
  return client_ && connected_ && esp_mqtt_client_subscribe(client_, topic, qos) >= 0;
}

bool Mqtt::poll(MqttMsg& out) { return rx_ && xQueueReceive(rx_, &out, 0) == pdTRUE; }

bool Mqtt::takeJustConnected() {
  if (!justConnected_) return false;
  justConnected_ = false;
  return true;
}

}  // namespace ka
