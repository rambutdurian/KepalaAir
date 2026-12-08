#include "ka_time.h"

#include <esp_sntp.h>

namespace ka {

static volatile bool g_synced = false;

static void onSync(struct timeval*) { g_synced = true; }

bool startNtp(uint32_t timeoutMs) {
  sntp_set_time_sync_notification_cb(onSync);
  sntp_set_sync_interval(10 * 60 * 1000);  // re-sync every 10 minutes
  configTime(0, 0, "time.google.com", "pool.ntp.org");  // UTC
  uint32_t start = millis();
  while (!g_synced && millis() - start < timeoutMs) delay(100);
  return g_synced;
}

bool ntpSynced() { return g_synced; }
void setNtpSynced(bool v) { g_synced = v; }

}  // namespace ka
