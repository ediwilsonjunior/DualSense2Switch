/* Estado do receptor: ordem, perdas, timeout e reconexão (espelha desktop/.../receiver.py). */
#ifndef DS2S_RX_H
#define DS2S_RX_H

#include <stdbool.h>

#include "ds2s_protocol.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint32_t received, lost, out_of_order, timeouts, reconnects;
    uint32_t invalid[DS2S_STATUS_COUNT]; /* indexado por ds2s_status_t */
} ds2s_rx_stats_t;

typedef struct {
    ds2s_controller_t state;
    ds2s_rx_stats_t stats;
    uint32_t timeout_ms;
    uint32_t last_seq;
    uint32_t last_rx_ms;
    bool connected;
    bool ever_connected;
} ds2s_rx_t;

void ds2s_rx_init(ds2s_rx_t *rx, uint32_t timeout_ms);

/* Processa um datagrama. true se o estado foi atualizado. `now_ms` é o relógio (millis). */
bool ds2s_rx_feed(ds2s_rx_t *rx, const uint8_t *data, size_t len, uint32_t now_ms);

/* true se acabou de expirar (estado volta a neutro). */
bool ds2s_rx_check_timeout(ds2s_rx_t *rx, uint32_t now_ms);

/* Estado atual; neutro se desconectado/expirado. */
ds2s_controller_t ds2s_rx_state(ds2s_rx_t *rx, uint32_t now_ms);

#ifdef __cplusplus
}
#endif
#endif
