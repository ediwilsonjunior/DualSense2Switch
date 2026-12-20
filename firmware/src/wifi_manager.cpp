#include "wifi_manager.h"

#include "config.h"

void WifiManager::begin(const char *ssid, const char *password) {
    ssid_ = ssid;
    password_ = password;
    WiFi.persistent(false);
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.setAutoReconnect(true);
    WiFi.begin(ssid_, password_);
    last_attempt_ms_ = millis();
}

void WifiManager::poll(uint32_t now_ms) {
    if (connected()) return;
    if ((uint32_t)(now_ms - last_attempt_ms_) >= DS2S_WIFI_RETRY_MS) {
        last_attempt_ms_ = now_ms;
        WiFi.disconnect();
        WiFi.begin(ssid_, password_);
    }
}
