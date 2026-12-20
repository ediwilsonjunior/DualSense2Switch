#include "ds2s_nintendo_map.h"

#include <string.h>

/* Bits do relatório (LSB primeiro), da struct SwitchInputReport da referência. */
#define NS0_Y 0x01
#define NS0_X 0x02
#define NS0_B 0x04
#define NS0_A 0x08
#define NS0_R 0x40
#define NS0_ZR 0x80

#define NS1_MINUS 0x01
#define NS1_PLUS 0x02
#define NS1_RSTICK 0x04
#define NS1_LSTICK 0x08
#define NS1_HOME 0x10
#define NS1_CAPTURE 0x20
#define NS1_CHARGING_GRIP 0x80 /* a referência inicia o relatório com chargingGrip = 1 */

#define NS2_DOWN 0x01
#define NS2_UP 0x02
#define NS2_RIGHT 0x04
#define NS2_LEFT 0x08
#define NS2_L 0x40
#define NS2_ZL 0x80

void ds2s_pack_stick(uint16_t x, uint16_t y, uint8_t out[3]) {
    x &= 0x0FFF;
    y &= 0x0FFF;
    out[0] = (uint8_t)(x & 0xFF);
    out[1] = (uint8_t)(((x >> 8) & 0x0F) | ((y & 0x0F) << 4));
    out[2] = (uint8_t)(y >> 4);
}

uint16_t ds2s_stick_x(const uint8_t d[3]) { return (uint16_t)(d[0] | ((d[1] & 0x0F) << 8)); }
uint16_t ds2s_stick_y(const uint8_t d[3]) { return (uint16_t)((d[1] >> 4) | (d[2] << 4)); }

void ds2s_map_to_nintendo(const ds2s_controller_t *in, ds2s_ns_input_t *out) {
    memset(out, 0, sizeof(*out));
    const uint32_t b = in->buttons;
    if (b & DS2S_BTN_Y) out->buttons[0] |= NS0_Y;
    if (b & DS2S_BTN_X) out->buttons[0] |= NS0_X;
    if (b & DS2S_BTN_B) out->buttons[0] |= NS0_B;
    if (b & DS2S_BTN_A) out->buttons[0] |= NS0_A;
    if (b & DS2S_BTN_R) out->buttons[0] |= NS0_R;
    if (b & DS2S_BTN_ZR) out->buttons[0] |= NS0_ZR;

    if (b & DS2S_BTN_MINUS) out->buttons[1] |= NS1_MINUS;
    if (b & DS2S_BTN_PLUS) out->buttons[1] |= NS1_PLUS;
    if (b & DS2S_BTN_RSTICK) out->buttons[1] |= NS1_RSTICK;
    if (b & DS2S_BTN_LSTICK) out->buttons[1] |= NS1_LSTICK;
    if (b & DS2S_BTN_HOME) out->buttons[1] |= NS1_HOME;
    if (b & DS2S_BTN_CAPTURE) out->buttons[1] |= NS1_CAPTURE;
    out->buttons[1] |= NS1_CHARGING_GRIP;

    if (b & DS2S_BTN_DPAD_DOWN) out->buttons[2] |= NS2_DOWN;
    if (b & DS2S_BTN_DPAD_UP) out->buttons[2] |= NS2_UP;
    if (b & DS2S_BTN_DPAD_RIGHT) out->buttons[2] |= NS2_RIGHT;
    if (b & DS2S_BTN_DPAD_LEFT) out->buttons[2] |= NS2_LEFT;
    if (b & DS2S_BTN_L) out->buttons[2] |= NS2_L;
    if (b & DS2S_BTN_ZL) out->buttons[2] |= NS2_ZL;

    ds2s_pack_stick(in->lx, in->ly, out->left_stick);
    ds2s_pack_stick(in->rx, in->ry, out->right_stick);
}
