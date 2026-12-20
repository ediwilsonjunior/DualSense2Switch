#include "ds2s_protocol.h"

#include <string.h>

static uint16_t rd16(const uint8_t *p) { return (uint16_t)(p[0] | (p[1] << 8)); }
static uint32_t rd32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

uint16_t ds2s_crc16(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFF; /* CRC-16/CCITT-FALSE */
    for (size_t i = 0; i < len; i++) {
        crc ^= (uint16_t)data[i] << 8;
        for (int b = 0; b < 8; b++) {
            crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
        }
    }
    return crc;
}

ds2s_status_t ds2s_parse(const uint8_t *data, size_t len, uint32_t *seq, ds2s_controller_t *out) {
    if (data == NULL || len != DS2S_PACKET_SIZE) return DS2S_ERR_LENGTH;
    if (memcmp(data, "DS2S", 4) != 0) return DS2S_ERR_MAGIC;
    if (rd16(data + 24) != ds2s_crc16(data, 24)) return DS2S_ERR_CRC;
    if (data[4] != DS2S_VERSION) return DS2S_ERR_VERSION;
    if (data[5] != DS2S_TYPE_STATE) return DS2S_ERR_TYPE;

    ds2s_controller_t c;
    c.buttons = rd32(data + 10);
    c.lx = rd16(data + 14);
    c.ly = rd16(data + 16);
    c.rx = rd16(data + 18);
    c.ry = rd16(data + 20);
    c.l2 = data[22];
    c.r2 = data[23];
    if ((c.buttons & ~DS2S_BUTTONS_MASK) != 0 || c.lx > DS2S_STICK_MAX || c.ly > DS2S_STICK_MAX ||
        c.rx > DS2S_STICK_MAX || c.ry > DS2S_STICK_MAX) {
        return DS2S_ERR_RANGE;
    }
    *seq = rd32(data + 6);
    *out = c;
    return DS2S_OK;
}

const char *ds2s_status_name(ds2s_status_t status) {
    static const char *const names[DS2S_STATUS_COUNT] = {"ok", "length", "magic", "crc", "version", "type", "range"};
    return ((unsigned)status < DS2S_STATUS_COUNT) ? names[status] : "unknown";
}

int32_t ds2s_seq_diff(uint32_t n, uint32_t last) { return (int32_t)(n - last); }

void ds2s_controller_neutral(ds2s_controller_t *c) {
    memset(c, 0, sizeof(*c));
    c->lx = c->ly = c->rx = c->ry = DS2S_STICK_CENTER;
}
