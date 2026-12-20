#ifndef DS2S_SWITCHPRO_DATA_H
#define DS2S_SWITCHPRO_DATA_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
extern const uint8_t ds2s_sp_report_descriptor[];
extern const size_t ds2s_sp_report_descriptor_size;
extern const uint8_t ds2s_sp_factory_config_data[0xEFF];
extern const uint8_t ds2s_sp_user_calibration_data[0x3F];
#ifdef __cplusplus
}
#endif
#endif
