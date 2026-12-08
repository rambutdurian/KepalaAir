// Copy this file to secrets.h (which is git-ignored) and fill in your values.
#pragma once

#define WIFI_SSID   "your-wifi"
#define WIFI_PASS   "your-wifi-password"

#define KA_SITE     "demo01"
#define MQTT_URI    "mqtts://YOUR.VM.IP.ADDRESS:8883"   // use "mqtt://...:1883" only for first bring-up
#define MQTT_USER   "downstream"
#define MQTT_PASS   "change-me"

// Contents of cloud/mosquitto/certs/ca.crt (the PUBLIC CA certificate, not the key).
// Set to nullptr when using plain mqtt:// for bring-up.
static const char MQTT_CA_PEM[] = R"PEM(
-----BEGIN CERTIFICATE-----
paste ca.crt here
-----END CERTIFICATE-----
)PEM";
