/*
 * Motor do protocolo USB do Switch Pro (handshake, subcomandos, "SPI flash").
 * Sem I/O: o transporte USB (TinyUSB) fica em firmware/src/usb_switch_pro.cpp.
 *
 * Port em C da lógica de SwitchProDriver.cpp de churunfa/SwitchProControllerEsp32S3
 * (MIT, Copyright (c) 2026 crf; origem GP2040-CE, MIT, OpenStickCommunity 2024).
 * Ver THIRD_PARTY_NOTICES.md. Diferenças deliberadas em relação à referência:
 *   - verificação de tamanho dos relatórios recebidos e do intervalo de leitura da "SPI flash"
 *     (a referência lê sem checar limites);
 *   - sem threads/mutex (o chamador serializa o acesso).
 */
#ifndef DS2S_SWITCHPRO_H
#define DS2S_SWITCHPRO_H

#include <stdbool.h>

#include "ds2s_nintendo_map.h"

#ifdef __cplusplus
extern "C" {
#endif

#define DS2S_SP_REPORT_SIZE 64
#define DS2S_SP_KEEPALIVE_MS 5

typedef struct {
    uint8_t report[DS2S_SP_REPORT_SIZE];       /* resposta em construção / enfileirada */
    uint8_t input_report[DS2S_SP_REPORT_SIZE]; /* relatório 0x30 corrente */
    uint8_t device_info[12];
    uint8_t mac[6];
    uint8_t queued_report_id;
    uint8_t last_report_counter;
    uint8_t player_id;
    uint8_t input_mode;
    uint32_t last_report_ms;
    bool report_queued;
    bool is_ready;       /* host habilitou o envio de relatórios de entrada */
    bool is_initialized; /* identificação inicial (0x81 0x01) já enviada */
    bool imu_enabled;
    bool vibration_enabled;
} ds2s_sp_t;

/* `mac_tail`: 3 bytes aleatórios (esp_random) para os últimos bytes do MAC. */
void ds2s_sp_init(ds2s_sp_t *sp, const uint8_t mac_tail[3], uint32_t now_ms);

/* Trata um relatório OUTPUT do host. `report_id` é o valor recebido do callback USB;
 * `buf[0]` é o ID do relatório Switch (0x01, 0x80, ...). */
void ds2s_sp_set_report(ds2s_sp_t *sp, uint8_t report_id, const uint8_t *buf, uint16_t len);

/* Atualiza botões e analógicos do relatório de entrada. */
void ds2s_sp_set_input(ds2s_sp_t *sp, const ds2s_ns_input_t *in);

/* Envio: `tx` tenta enviar um relatório de 64 bytes (retorna false se o USB não está pronto). */
typedef bool (*ds2s_sp_tx_fn)(uint8_t report_id, const uint8_t *data, void *ctx);

/* Equivale a SwitchProDriver::process(false). Retorna true se algo foi enviado. */
bool ds2s_sp_poll(ds2s_sp_t *sp, uint32_t now_ms, ds2s_sp_tx_fn tx, void *ctx);

#ifdef __cplusplus
}
#endif
#endif
