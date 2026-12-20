# Avisos de terceiros

## Código/dados incorporados

`firmware/lib/ds2s_core/src/ds2s_switchpro_data.c` (descritor HID e blocos de calibração) e a lógica de
`ds2s_switchpro.c` / `firmware/src/usb_switch_pro.cpp` (handshake, subcomandos, sequência de inicialização USB)
são derivados de **churunfa/SwitchProControllerEsp32S3** (https://github.com/churunfa/SwitchProControllerEsp32S3),
licença MIT, lida em 2026-12-20. Esse código, por sua vez, indica as origens:

- SPDX-License-Identifier: MIT, Copyright (c) 2026 crf (repositório churunfa)
- SPDX-License-Identifier: MIT, Copyright (c) 2024 OpenStickCommunity (gp2040-ce.info) em `SwitchProDriver.h`
- SPDX-License-Identifier: MIT, Copyright (c) 2021 Jason Skuby (mytechtoybox.com) em `SwitchProDescriptors.h`

Texto da licença MIT (aplica-se aos três avisos acima):

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Dependências (não incluídas no repositório)

- Adafruit TinyUSB Library 3.7.3 (MIT), baixada pelo PlatformIO.
- Plataforma pioarduino / Arduino-ESP32 (licenças próprias), baixada pelo PlatformIO.
- Python: evdev, PySide6 (LGPL), pytest (MIT), instalados via pip.

## Referências consultadas (nenhum código copiado)

- MegaCadeDev/OGX-Mini-2026: apenas README (RP2040; licença não verificada).
- TaoXieSZ/sticks3-switch-bridge: apenas README (projeto com a mesma ideia de ponte Wi-Fi).

## Uso responsável

O firmware se identifica com o VID/PID do Pro Controller da Nintendo (0x057E/0x2009) para funcionar com o
console. Use apenas com console próprio; não distribua produto que se passe por hardware Nintendo.
Projeto sem afiliação com a Nintendo.
