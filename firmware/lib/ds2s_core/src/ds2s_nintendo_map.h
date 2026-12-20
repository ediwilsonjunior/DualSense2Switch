/* Estado do controle (protocolo DS2S) -> campos de entrada do relatório Switch Pro.
 * Layout de bits/sticks conforme SwitchInputReport / SwitchAnalog da referência
 * (churunfa/SwitchProControllerEsp32S3, src/switch/driver/SwitchProDescriptors.h). */
#ifndef DS2S_NINTENDO_MAP_H
#define DS2S_NINTENDO_MAP_H

#include "ds2s_protocol.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint8_t buttons[3];
    uint8_t left_stick[3];
    uint8_t right_stick[3];
} ds2s_ns_input_t;

void ds2s_map_to_nintendo(const ds2s_controller_t *in, ds2s_ns_input_t *out);

/* Empacota/desempacota analógico de 12 bits (X e Y) em 3 bytes. */
void ds2s_pack_stick(uint16_t x, uint16_t y, uint8_t out[3]);
uint16_t ds2s_stick_x(const uint8_t d[3]);
uint16_t ds2s_stick_y(const uint8_t d[3]);

#ifdef __cplusplus
}
#endif
#endif
