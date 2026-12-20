#include "udp_receiver.h"

#include "config.h"

bool UdpReceiver::begin(uint16_t port) {
    started_ = udp_.begin(port) == 1;
    return started_;
}

void UdpReceiver::stop() {
    udp_.stop();
    started_ = false;
}

void UdpReceiver::poll(ds2s_rx_t &rx, uint32_t now_ms) {
    if (!started_) return;
    uint8_t buf[64];
    for (int i = 0; i < DS2S_UDP_MAX_PER_LOOP; i++) {
        const int size = udp_.parsePacket();
        if (size <= 0) break;
        udp_.read(buf, sizeof(buf));
        datagrams_++;
        // Datagrama maior que o buffer: o núcleo rejeita por tamanho sem ler `buf`.
        ds2s_rx_feed(&rx, buf, (size_t)size, now_ms);
    }
}
