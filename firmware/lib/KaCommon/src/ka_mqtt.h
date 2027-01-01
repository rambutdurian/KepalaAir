// Thin wrapper around ESP-IDF's esp-mqtt client (bundled with the Arduino-ESP32 core).
// Why not PubSubClient: it can only *publish* at QoS 0, and our surge/event messages need QoS 1.
//
// * TLS with a pinned CA certificate (never skips verification)
// * Last Will (retained "offline") on the node's status topic
// * Non-blocking publish via esp_mqtt_client_enqueue()
// * Incoming messages are copied into a FreeRTOS queue; the Arduino loop() drains it,
//   so application state is only ever touched from one task.
#pragma once
#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <mqtt_client.h>

namespace ka {

struct MqttMsg {
  char topic[96];
  char payload[640];
};

struct MqttConfig {
  const char* uri;        // "mqtts://34.1.2.3:8883" (or "mqtt://...:1883" for first bring-up only)
  const char* caPem;      // CA certificate (PEM) when uri starts with mqtts://, else nullptr
  const char* clientId;
  const char* username;
  const char* password;
  const char* willTopic;  // retained {"state":"offline"} published by the broker if we vanish
  int keepaliveS = 10;    // broker declares us dead after ~1.5 x keepalive; 4 s dropped the link on a phone hotspot
};

class Mqtt {
 public:
  bool begin(const MqttConfig& cfg);
  bool connected() const { return connected_; }
  // Non-blocking: the message is handed to a sender task. Returns false if it was not accepted.
  // QoS1 messages are kept in the outbox and resent after a reconnect.
  bool publish(const char* topic, const char* payload, int qos = 0, bool retain = false);
  bool subscribe(const char* topic, int qos = 1);
  // Free places in the send queue (used to pace the replay of buffered telemetry).
  int room() const { return tx_ ? (int)uxQueueSpacesAvailable(tx_) : 0; }
  // Pops one received message (returns false if none). Call from loop().
  bool poll(MqttMsg& out);
  // Set by the event handler; read + cleared by loop() to (re)send status/subscriptions.
  bool takeJustConnected();
  uint32_t disconnectedSinceMs() const { return connected_ ? 0 : disconnectedAt_; }

 private:
  struct TxMsg {
    MqttMsg m;
    int qos;
    bool retain;
  };
  static void txTask(void* arg);
  static void onEvent(void* arg, esp_event_base_t base, int32_t id, void* data);
  esp_mqtt_client_handle_t client_ = nullptr;
  QueueHandle_t rx_ = nullptr;
  QueueHandle_t tx_ = nullptr;
  volatile bool connected_ = false;
  volatile bool justConnected_ = false;
  volatile uint32_t disconnectedAt_ = 0;
};

}  // namespace ka
