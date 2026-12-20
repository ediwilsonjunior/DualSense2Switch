#include <Arduino.h>

#include "config.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "Copie firmware/include/secrets.example.h para firmware/include/secrets.h e preencha o Wi-Fi."
#endif

#include "diagnostics.h"
#include "ds2s_nintendo_map.h"
#include "ds2s_rx.h"
#include "udp_receiver.h"
#include "usb_switch_pro.h"
#include "wifi_manager.h"

static ds2s_rx_t g_rx;
static WifiManager g_wifi;
static UdpReceiver g_udp;
static UsbSwitchPro g_usb;
static Diagnostics g_diag;

void setup() {
    Serial0.begin(DS2S_LOG_BAUD);
    ds2s_rx_init(&g_rx, DS2S_TIMEOUT_MS);
    g_usb.begin();
    g_wifi.begin(DS2S_WIFI_SSID, DS2S_WIFI_PASSWORD);
    Serial0.println("[DS2S] iniciado");
}

void loop() {
    const uint32_t now = millis();

    g_wifi.poll(now);
    if (g_wifi.connected()) {
        if (!g_udp.started() && g_udp.begin(DS2S_UDP_PORT)) {
            Serial0.printf("[DS2S] UDP :%d em %s\n", DS2S_UDP_PORT, g_wifi.ip().toString().c_str());
        }
    } else if (g_udp.started()) {
        g_udp.stop();
    }
    g_udp.poll(g_rx, now);

    // Estado neutro (solta tudo) quando não há sinal dentro do timeout.
    const ds2s_controller_t state = ds2s_rx_state(&g_rx, now);
    ds2s_ns_input_t ns;
    ds2s_map_to_nintendo(&state, &ns);
    g_usb.set_input(ns);

    g_diag.poll(now, g_rx, g_wifi, g_usb, g_udp.datagrams());
    delay(1);
}
