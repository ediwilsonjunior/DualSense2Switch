// Transporte USB do Switch Pro. Sequência de inicialização e laço de envio seguem
// SwitchProDriver.cpp de churunfa/SwitchProControllerEsp32S3 (MIT, Copyright (c) 2026 crf).
// Ver THIRD_PARTY_NOTICES.md. NÃO compilado/testado neste repositório até a Etapa de testes físicos.
#include "usb_switch_pro.h"

#include <Adafruit_TinyUSB.h>
#include <esp_random.h>

#include "ds2s_switchpro.h"
#include "ds2s_switchpro_data.h"

namespace {

Adafruit_USBD_HID g_hid;
ds2s_sp_t g_sp;
SemaphoreHandle_t g_mutex = nullptr;

struct Lock {
    Lock() { xSemaphoreTake(g_mutex, portMAX_DELAY); }
    ~Lock() { xSemaphoreGive(g_mutex); }
};

bool usb_tx(uint8_t report_id, const uint8_t *data, void *) {
    return tud_hid_ready() && tud_hid_report(report_id, data, DS2S_SP_REPORT_SIZE);
}

void on_set_report(uint8_t report_id, hid_report_type_t report_type, uint8_t const *buffer, uint16_t bufsize) {
    if (report_type != HID_REPORT_TYPE_OUTPUT) return;
    Lock lock;
    ds2s_sp_set_report(&g_sp, report_id, buffer, bufsize);
}

void usb_task(void *) {
    // Como na referência: reanexa se já estava montado e espera o host enumerar.
    if (TinyUSBDevice.mounted()) {
        TinyUSBDevice.detach();
        delay(10);
        TinyUSBDevice.attach();
    }
    while (!TinyUSBDevice.mounted()) delay(100);
    for (;;) {
        if (tud_suspended()) tud_remote_wakeup();
        {
            Lock lock;
            ds2s_sp_poll(&g_sp, millis(), usb_tx, nullptr);
        }
        delay(1);
    }
}

}  // namespace

void UsbSwitchPro::begin() {
    g_mutex = xSemaphoreCreateMutex();

    const uint32_t r = esp_random();
    const uint8_t mac_tail[3] = {(uint8_t)r, (uint8_t)(r >> 8), (uint8_t)(r >> 16)};
    ds2s_sp_init(&g_sp, mac_tail, millis());

    // Identidade do dispositivo: VID/PID do Pro Controller (somente para uso pessoal, console próprio).
    TinyUSBDevice.setID(0x057E, 0x2009);
    TinyUSBDevice.setDeviceVersion(0x0200);
    TinyUSBDevice.setManufacturerDescriptor("Nintendo Co., Ltd");
    TinyUSBDevice.setProductDescriptor("Switch Pro Controller");
    TinyUSBDevice.setSerialDescriptor("000000000001");

    g_hid = Adafruit_USBD_HID(ds2s_sp_report_descriptor, (uint16_t)ds2s_sp_report_descriptor_size,
                              HID_ITF_PROTOCOL_NONE, 2, true);
    g_hid.setPollInterval(4);
    g_hid.setReportDescriptor(ds2s_sp_report_descriptor, (uint16_t)ds2s_sp_report_descriptor_size);
    g_hid.setStringDescriptor("Nintendo Switch Pro Controller");
    g_hid.setReportCallback(nullptr, on_set_report);
    g_hid.begin();

    xTaskCreate(usb_task, "ds2s_usb", 4096, nullptr, 5, nullptr);
}

void UsbSwitchPro::set_input(const ds2s_ns_input_t &input) {
    if (g_mutex == nullptr) return;
    Lock lock;
    ds2s_sp_set_input(&g_sp, &input);
}

bool UsbSwitchPro::mounted() const { return TinyUSBDevice.mounted(); }

bool UsbSwitchPro::ready() const { return g_sp.is_ready; }
