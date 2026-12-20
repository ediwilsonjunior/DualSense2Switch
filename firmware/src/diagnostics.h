#pragma once
#include <Arduino.h>

#include "ds2s_rx.h"

class WifiManager;
class UsbSwitchPro;

// Relatório periódico em Serial0 (porta UART/COM): Wi-Fi, pacotes, erros, estado USB.
class Diagnostics {
public:
    void poll(uint32_t now_ms, const ds2s_rx_t &rx, const WifiManager &wifi, const UsbSwitchPro &usb,
              uint32_t datagrams);

private:
    uint32_t last_ms_ = 0;
    uint32_t last_received_ = 0;
};
