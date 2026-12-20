#include "ds2s_rx.h"

#include <string.h>

void ds2s_rx_init(ds2s_rx_t *rx, uint32_t timeout_ms) {
    memset(rx, 0, sizeof(*rx));
    rx->timeout_ms = timeout_ms;
    ds2s_controller_neutral(&rx->state);
}

bool ds2s_rx_check_timeout(ds2s_rx_t *rx, uint32_t now_ms) {
    if (rx->connected && (uint32_t)(now_ms - rx->last_rx_ms) > rx->timeout_ms) {
        rx->connected = false;
        ds2s_controller_neutral(&rx->state);
        rx->stats.timeouts++;
        return true;
    }
    return false;
}

bool ds2s_rx_feed(ds2s_rx_t *rx, const uint8_t *data, size_t len, uint32_t now_ms) {
    ds2s_rx_check_timeout(rx, now_ms);

    uint32_t seq = 0;
    ds2s_controller_t c;
    ds2s_status_t st = ds2s_parse(data, len, &seq, &c);
    if (st != DS2S_OK) {
        rx->stats.invalid[st]++;
        return false;
    }
    if (rx->connected) {
        int32_t diff = ds2s_seq_diff(seq, rx->last_seq);
        if (diff <= 0) {
            rx->stats.out_of_order++;
            return false;
        }
        rx->stats.lost += (uint32_t)(diff - 1);
    } else {
        /* Primeiro pacote ou retorno após timeout: aceita qualquer seq (remetente pode ter reiniciado). */
        if (rx->ever_connected) rx->stats.reconnects++;
        rx->connected = true;
        rx->ever_connected = true;
    }
    rx->last_seq = seq;
    rx->last_rx_ms = now_ms;
    rx->state = c;
    rx->stats.received++;
    return true;
}

ds2s_controller_t ds2s_rx_state(ds2s_rx_t *rx, uint32_t now_ms) {
    ds2s_rx_check_timeout(rx, now_ms);
    if (!rx->connected) {
        ds2s_controller_t n;
        ds2s_controller_neutral(&n);
        return n;
    }
    return rx->state;
}
