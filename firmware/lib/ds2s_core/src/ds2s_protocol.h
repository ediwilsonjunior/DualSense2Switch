/* Protocolo UDP v1 (ver shared/PROTOCOL.md). C puro, sem dependência de hardware. */
#ifndef DS2S_PROTOCOL_H
#define DS2S_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define DS2S_PACKET_SIZE 26
#define DS2S_VERSION 1
#define DS2S_TYPE_STATE 1
#define DS2S_STICK_CENTER 2048
#define DS2S_STICK_MAX 4095
#define DS2S_BUTTONS_MASK ((1UL << 18) - 1)

typedef enum {
    DS2S_OK = 0,
    DS2S_ERR_LENGTH,
    DS2S_ERR_MAGIC,
    DS2S_ERR_CRC,
    DS2S_ERR_VERSION,
    DS2S_ERR_TYPE,
    DS2S_ERR_RANGE,
    DS2S_STATUS_COUNT
} ds2s_status_t;

/* Botões (mesmos bits do Python: desktop/dualsense2switch/state.py). */
enum {
    DS2S_BTN_B = 1u << 0, DS2S_BTN_A = 1u << 1, DS2S_BTN_Y = 1u << 2, DS2S_BTN_X = 1u << 3,
    DS2S_BTN_L = 1u << 4, DS2S_BTN_R = 1u << 5, DS2S_BTN_ZL = 1u << 6, DS2S_BTN_ZR = 1u << 7,
    DS2S_BTN_MINUS = 1u << 8, DS2S_BTN_PLUS = 1u << 9, DS2S_BTN_LSTICK = 1u << 10,
    DS2S_BTN_RSTICK = 1u << 11, DS2S_BTN_HOME = 1u << 12, DS2S_BTN_CAPTURE = 1u << 13,
    DS2S_BTN_DPAD_UP = 1u << 14, DS2S_BTN_DPAD_DOWN = 1u << 15,
    DS2S_BTN_DPAD_LEFT = 1u << 16, DS2S_BTN_DPAD_RIGHT = 1u << 17
};

typedef struct {
    uint32_t buttons;
    uint16_t lx, ly, rx, ry; /* 0..4095, centro 2048, Y: cima = maior */
    uint8_t l2, r2;          /* 0..255 */
} ds2s_controller_t;

uint16_t ds2s_crc16(const uint8_t *data, size_t len);

/* Valida (length, magic, crc, version, type, range) e extrai. `seq` e `out` só são
 * escritos em DS2S_OK. */
ds2s_status_t ds2s_parse(const uint8_t *data, size_t len, uint32_t *seq, ds2s_controller_t *out);

const char *ds2s_status_name(ds2s_status_t status);

/* Diferença com sinal módulo 2^32 (>0: `n` é mais recente que `last`). */
int32_t ds2s_seq_diff(uint32_t n, uint32_t last);

void ds2s_controller_neutral(ds2s_controller_t *c);

#ifdef __cplusplus
}
#endif
#endif
