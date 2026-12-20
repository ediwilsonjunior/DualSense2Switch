#pragma once
#include <Arduino.h>

#include "ds2s_nintendo_map.h"

// Transporte USB (Adafruit TinyUSB) do emulador Switch Pro. Toda a lógica de protocolo
// está em ds2s_switchpro.c; esta classe só liga o motor ao TinyUSB e é independente de UDP.
class UsbSwitchPro {
public:
    void begin();
    void set_input(const ds2s_ns_input_t &input);
    bool mounted() const;  // host USB enumerou o dispositivo
    bool ready() const;    // host habilitou o envio de relatórios de entrada
};
