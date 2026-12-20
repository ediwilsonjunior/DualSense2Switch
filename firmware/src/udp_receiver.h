#pragma once
#include <Arduino.h>
#include <WiFiUdp.h>

#include "ds2s_rx.h"

// Lê datagramas UDP e entrega ao ds2s_rx (validação/ordem/timeout ficam no núcleo C).
class UdpReceiver {
public:
    bool begin(uint16_t port);
    void stop();
    bool started() const { return started_; }
    void poll(ds2s_rx_t &rx, uint32_t now_ms);
    uint32_t datagrams() const { return datagrams_; }

private:
    WiFiUDP udp_;
    bool started_ = false;
    uint32_t datagrams_ = 0;
};
