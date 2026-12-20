#include "diagnostics.h"

#include "config.h"
#include "usb_switch_pro.h"
#include "wifi_manager.h"

void Diagnostics::poll(uint32_t now_ms, const ds2s_rx_t &rx, const WifiManager &wifi, const UsbSwitchPro &usb,
                       uint32_t datagrams) {
    if ((uint32_t)(now_ms - last_ms_) < DS2S_DIAG_PERIOD_MS) return;
    const uint32_t elapsed = now_ms - last_ms_;
    last_ms_ = now_ms;
    const uint32_t pps = (uint32_t)(((uint64_t)(rx.stats.received - last_received_) * 1000u) / (elapsed ? elapsed : 1));
    last_received_ = rx.stats.received;

    const ds2s_rx_stats_t &s = rx.stats;
    Serial0.printf(
        "[DS2S] wifi=%s ip=%s rssi=%d | udp=%lu ok=%lu (%lu/s) perdidos=%lu fora_ordem=%lu "
        "inv[len=%lu magic=%lu crc=%lu ver=%lu tipo=%lu faixa=%lu] timeouts=%lu reconex=%lu sinal=%s | usb=%s\n",
        wifi.connected() ? "ok" : "OFF", wifi.connected() ? wifi.ip().toString().c_str() : "-",
        wifi.connected() ? wifi.rssi() : 0, (unsigned long)datagrams, (unsigned long)s.received, (unsigned long)pps,
        (unsigned long)s.lost, (unsigned long)s.out_of_order, (unsigned long)s.invalid[DS2S_ERR_LENGTH],
        (unsigned long)s.invalid[DS2S_ERR_MAGIC], (unsigned long)s.invalid[DS2S_ERR_CRC],
        (unsigned long)s.invalid[DS2S_ERR_VERSION], (unsigned long)s.invalid[DS2S_ERR_TYPE],
        (unsigned long)s.invalid[DS2S_ERR_RANGE], (unsigned long)s.timeouts, (unsigned long)s.reconnects,
        rx.connected ? "ok" : "SEM", usb.ready() ? "pronto" : (usb.mounted() ? "montado" : "desconectado"));
}
