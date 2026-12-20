#pragma once
#include <Arduino.h>
#include <WiFi.h>

// Conexão Wi-Fi (STA) com reconexão automática e sem economia de energia (menor latência).
class WifiManager {
public:
    void begin(const char *ssid, const char *password);
    void poll(uint32_t now_ms);
    bool connected() const { return WiFi.status() == WL_CONNECTED; }
    IPAddress ip() const { return WiFi.localIP(); }
    int rssi() const { return WiFi.RSSI(); }

private:
    const char *ssid_ = nullptr;
    const char *password_ = nullptr;
    uint32_t last_attempt_ms_ = 0;
};
