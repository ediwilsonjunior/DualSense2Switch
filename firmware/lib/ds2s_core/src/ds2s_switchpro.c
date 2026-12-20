#include "ds2s_switchpro.h"

#include <string.h>

#include "ds2s_switchpro_data.h"

/* IDs de relatório e subcomandos (SwitchProDescriptors.h da referência). */
enum { RID_OUTPUT_00 = 0x00, RID_FEATURE = 0x01, RID_OUTPUT_21 = 0x21, RID_OUTPUT_30 = 0x30,
       RID_CONFIGURATION = 0x80, RID_USB_INPUT_81 = 0x81 };
enum { SUB_IDENTIFY = 0x01, SUB_HANDSHAKE = 0x02, SUB_BAUD_RATE = 0x03, SUB_DISABLE_USB_TIMEOUT = 0x04,
       SUB_ENABLE_USB_TIMEOUT = 0x05 };
enum { CMD_GET_CONTROLLER_STATE = 0x00, CMD_BLUETOOTH_PAIR_REQUEST = 0x01, CMD_REQUEST_DEVICE_INFO = 0x02,
       CMD_SET_MODE = 0x03, CMD_TRIGGER_BUTTONS = 0x04, CMD_SET_SHIPMENT = 0x08, CMD_SPI_READ = 0x10,
       CMD_SPI_WRITE = 0x11, CMD_SET_NFC_IR_CONFIG = 0x21, CMD_SET_NFC_IR_STATE = 0x22,
       CMD_SET_PLAYER_LIGHTS = 0x30, CMD_GET_PLAYER_LIGHTS = 0x31, CMD_UNKNOWN_33 = 0x33,
       CMD_SET_HOME_LIGHT = 0x38, CMD_TOGGLE_IMU = 0x40, CMD_IMU_SENSITIVITY = 0x41, CMD_READ_IMU = 0x43,
       CMD_ENABLE_VIBRATION = 0x48, CMD_GET_VOLTAGE = 0x50 };

#define CONTROLLER_TYPE_PRO 0x03
#define FEATURE_MIN_LEN 16     /* a referência lê reportData[10..15] */
#define SPI_REPLY_OFFSET 20    /* dados da leitura SPI começam em report[20] */

/* Relatório 0x30 inicial (SwitchProDriver::resetSwitchReport): id 0x30, conexão/bateria 0x8E,
 * chargingGrip = 1, sticks centrados, rumble 0x09, IMU {0,0,4096,0,0,0} x3. */
static void reset_input_report(ds2s_sp_t *sp) {
    uint8_t *r = sp->input_report;
    memset(r, 0, DS2S_SP_REPORT_SIZE);
    r[0] = 0x30;
    r[2] = 0x8E;
    r[4] = 0x80;
    ds2s_pack_stick(DS2S_STICK_CENTER, DS2S_STICK_CENTER, &r[6]);
    ds2s_pack_stick(DS2S_STICK_CENTER, DS2S_STICK_CENTER, &r[9]);
    r[12] = 0x09;
    for (int i = 0; i < 3; i++) {
        r[13 + i * 12 + 4] = 0x00; /* accZ = 4096 (0x1000, little-endian) */
        r[13 + i * 12 + 5] = 0x10;
    }
}

void ds2s_sp_init(ds2s_sp_t *sp, const uint8_t mac_tail[3], uint32_t now_ms) {
    memset(sp, 0, sizeof(*sp));
    sp->mac[0] = 0x7c;
    sp->mac[1] = 0xbb;
    sp->mac[2] = 0x8a;
    memcpy(&sp->mac[3], mac_tail, 3);
    /* SwitchDeviceInfo: major 0x03, minor 0x49, tipo Pro, 0x02, MAC, 0x01, cores 0x02 */
    sp->device_info[0] = 0x03;
    sp->device_info[1] = 0x49;
    sp->device_info[2] = CONTROLLER_TYPE_PRO;
    sp->device_info[3] = 0x02;
    memcpy(&sp->device_info[4], sp->mac, 6);
    sp->device_info[10] = 0x01;
    sp->device_info[11] = 0x02;
    sp->input_mode = 0x21;
    sp->last_report_ms = now_ms;
    reset_input_report(sp);
}

static void build_identify(ds2s_sp_t *sp) {
    memset(sp->report, 0, DS2S_SP_REPORT_SIZE);
    sp->report[0] = RID_USB_INPUT_81;
    sp->report[1] = SUB_IDENTIFY;
    sp->report[2] = 0x00;
    sp->report[3] = sp->device_info[2];
    for (int i = 0; i < 6; i++) sp->report[4 + i] = sp->mac[5 - i];
}

/* Leitura da "SPI flash" (SwitchProDriver::readSPIFlash). Só os bancos 0x6000 e 0x8000 existem;
 * o resto é 0xFF. Diferença da referência: limites do banco e do relatório são respeitados. */
static void read_spi_flash(uint8_t *dest, size_t dest_max, uint32_t address, uint8_t size) {
    size_t n = size;
    if (n > dest_max) n = dest_max;
    const uint32_t bank = address & 0xFFFFFF00u;
    const uint32_t offset = address & 0x000000FFu;
    const uint8_t *data = NULL;
    size_t data_len = 0;
    if (bank == 0x6000) {
        data = ds2s_sp_factory_config_data;
        data_len = sizeof(ds2s_sp_factory_config_data);
    } else if (bank == 0x8000) {
        data = ds2s_sp_user_calibration_data;
        data_len = sizeof(ds2s_sp_user_calibration_data);
    }
    memset(dest, 0xFF, n);
    if (data != NULL && offset < data_len) {
        size_t avail = data_len - offset;
        memcpy(dest, data + offset, n < avail ? n : avail);
    }
}

static void handle_config_report(ds2s_sp_t *sp, uint8_t sub_id) {
    uint8_t *r = sp->report;
    switch (sub_id) {
        case SUB_IDENTIFY:
            build_identify(sp);
            break;
        case SUB_HANDSHAKE:
            r[0] = RID_USB_INPUT_81;
            r[1] = SUB_HANDSHAKE;
            break;
        case SUB_BAUD_RATE:
            r[0] = RID_USB_INPUT_81;
            r[1] = SUB_BAUD_RATE;
            break;
        case SUB_DISABLE_USB_TIMEOUT:
            r[0] = RID_OUTPUT_30;
            r[1] = sub_id;
            sp->is_ready = true;
            break;
        case SUB_ENABLE_USB_TIMEOUT:
        default:
            r[0] = RID_OUTPUT_30;
            r[1] = sub_id;
            break;
    }
    sp->report_queued = true; /* a referência sempre responde */
}

static void handle_feature_report(ds2s_sp_t *sp, const uint8_t *d) {
    uint8_t *r = sp->report;
    const uint8_t cmd = d[10];

    r[0] = RID_OUTPUT_21;
    r[1] = sp->last_report_counter;
    r[2] = 0x8E;
    memcpy(r + 3, sp->input_report + 3, 3);  /* botões */
    memcpy(r + 6, sp->input_report + 6, 3);  /* analógico esquerdo */
    memcpy(r + 9, sp->input_report + 9, 3);  /* analógico direito */
    r[12] = sp->input_report[12];            /* rumble */

    switch (cmd) {
        case CMD_GET_CONTROLLER_STATE:
            r[13] = 0x80; r[14] = cmd; r[15] = 0x03;
            break;
        case CMD_BLUETOOTH_PAIR_REQUEST:
            r[13] = 0x81; r[14] = cmd; r[15] = 0x03;
            for (int i = 0; i < 6; i++) r[16 + i] = sp->mac[5 - i];
            break;
        case CMD_REQUEST_DEVICE_INFO:
            r[13] = 0x82; r[14] = 0x02;
            memcpy(&r[15], sp->device_info, sizeof(sp->device_info));
            break;
        case CMD_SET_MODE:
            sp->input_mode = d[11];
            r[13] = 0x80; r[14] = 0x03; r[15] = sp->input_mode;
            sp->is_ready = true;
            break;
        case CMD_TRIGGER_BUTTONS:
            r[13] = 0x83; r[14] = 0x04;
            break;
        case CMD_SET_SHIPMENT:
            r[13] = 0x80; r[14] = cmd;
            break;
        case CMD_SPI_READ: {
            const uint32_t address = ((uint32_t)d[14] << 24) | ((uint32_t)d[13] << 16) |
                                     ((uint32_t)d[12] << 8) | d[11];
            const uint8_t size = d[15];
            r[13] = 0x90;
            r[14] = d[10];
            r[15] = d[11]; r[16] = d[12]; r[17] = d[13]; r[18] = d[14]; r[19] = d[15];
            read_spi_flash(&r[SPI_REPLY_OFFSET], DS2S_SP_REPORT_SIZE - SPI_REPLY_OFFSET, address, size);
            break;
        }
        case CMD_SPI_WRITE:
            r[13] = 0x80; r[14] = d[10]; r[15] = 0x00; /* escrita ignorada, como na referência */
            break;
        case CMD_SET_NFC_IR_CONFIG:
        case CMD_SET_NFC_IR_STATE:
            r[13] = 0x80; r[14] = cmd;
            break;
        case CMD_SET_PLAYER_LIGHTS:
            sp->player_id = d[11];
            r[13] = 0x80; r[14] = cmd; r[15] = 0x03;
            break;
        case CMD_GET_PLAYER_LIGHTS:
            sp->player_id = d[11];
            r[13] = 0xB0; r[14] = cmd; r[15] = sp->player_id;
            break;
        case CMD_UNKNOWN_33:
            r[13] = 0x80; r[14] = cmd; r[15] = 0x03;
            break;
        case CMD_SET_HOME_LIGHT:
            r[13] = 0x80; r[14] = cmd; r[15] = 0x00;
            break;
        case CMD_TOGGLE_IMU:
            sp->imu_enabled = d[11] != 0;
            r[13] = 0x80; r[14] = cmd; r[15] = 0x00;
            break;
        case CMD_IMU_SENSITIVITY:
            r[13] = 0x80; r[14] = cmd; r[15] = 0x03; r[16] = 0x00; r[17] = 0x01; r[18] = 0x01;
            break;
        case CMD_ENABLE_VIBRATION:
            sp->vibration_enabled = d[11] != 0;
            r[13] = 0x80; r[14] = cmd; r[15] = 0x00;
            break;
        case CMD_READ_IMU:
            r[13] = 0xC0; r[14] = cmd; r[15] = d[11]; r[16] = d[12];
            break;
        case CMD_GET_VOLTAGE:
            r[13] = 0xD0; r[14] = 0x50; r[15] = 0x83; r[16] = 0x06;
            break;
        default:
            r[13] = 0x80; r[14] = cmd; r[15] = 0x03;
            break;
    }
    sp->report_queued = true;
}

void ds2s_sp_set_report(ds2s_sp_t *sp, uint8_t report_id, const uint8_t *buf, uint16_t len) {
    if (buf == NULL || len < 1) return;
    memset(sp->report, 0, DS2S_SP_REPORT_SIZE);
    const uint8_t switch_id = buf[0];
    if (switch_id == RID_FEATURE) {
        if (len < FEATURE_MIN_LEN) return;
        sp->queued_report_id = report_id;
        handle_feature_report(sp, buf);
    } else if (switch_id == RID_CONFIGURATION) {
        if (len < 2) return;
        sp->queued_report_id = report_id;
        handle_config_report(sp, buf[1]);
    }
    /* RID_OUTPUT_00 e demais (ex.: 0x10, rumble): sem resposta, como na referência. */
}

void ds2s_sp_set_input(ds2s_sp_t *sp, const ds2s_ns_input_t *in) {
    memcpy(&sp->input_report[3], in->buttons, 3);
    memcpy(&sp->input_report[6], in->left_stick, 3);
    memcpy(&sp->input_report[9], in->right_stick, 3);
}

static void note_sent(ds2s_sp_t *sp, uint32_t now_ms) {
    sp->last_report_counter = (uint8_t)(sp->last_report_counter + 1); /* 255 -> 0, como na referência */
    sp->last_report_ms = now_ms;
}

bool ds2s_sp_poll(ds2s_sp_t *sp, uint32_t now_ms, ds2s_sp_tx_fn tx, void *ctx) {
    if (!sp->is_initialized) {
        build_identify(sp);
        if (tx(0, sp->report, ctx)) {
            sp->is_initialized = true;
            note_sent(sp, now_ms);
            return true;
        }
    }
    if ((int32_t)(now_ms - sp->last_report_ms) < DS2S_SP_KEEPALIVE_MS) return false;

    if (sp->report_queued) {
        if (tx(sp->queued_report_id, sp->report, ctx)) {
            sp->report_queued = false;
            note_sent(sp, now_ms);
            return true;
        }
    }
    if (sp->is_ready) {
        sp->input_report[1] = sp->last_report_counter;
        if (tx(0, sp->input_report, ctx)) {
            note_sent(sp, now_ms);
            return true;
        }
    }
    return false;
}
