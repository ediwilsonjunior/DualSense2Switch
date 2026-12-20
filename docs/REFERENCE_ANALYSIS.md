# Análise das referências (Etapa 1)

Método: páginas web (README/overview) lidas via busca e fetch. **O código-fonte não foi lido.**
Tudo que depende de código está marcado como PENDENTE.

## 1. OGX-Mini-2026 (MegaCadeDev)

Fonte: https://github.com/MegaCadeDev/OGX-Mini-2026

- Fork do OGX-Mini (wiredopposite). Firmware C++ para **RP2040/RP2350**, build com CMake + Pico SDK 2.1.0.
- Modo "Switch Pro" por USB: README cita como referência o repo DavidPagels/retro-pico-switch (layout de bytes dos botões).
- README afirma suporte "Switch 1 & 2 (docked)". O autor disse no Reddit (r/SwitchHacks, mar/2026) que confirmou no próprio Switch 2. **Relato do autor, não verificado por nós.**
- Boards ESP32 (`ESP32_BLUEPAD32_I2C`, `ESP32_BLUERETRO_I2C`) existem, mas são para Bluetooth (ponte I2C), não emulam USB. Sem ESP32-S3 como saída USB.
- Switch 2 Pro/Joy-Con 2 nativos usam BLE GATT próprio (não relevante: nosso alvo é USB com dock).
- Licença: **PENDENTE** (arquivo `LICENSE` na raiz, tipo não lido). Dependências têm licenças próprias em `Firmware/external`.
- Arquivos do driver Switch: **PENDENTE** (candidatos: `Firmware/RP2040/docs/Firmware_Architecture.md`, `Controller_Mappings.md`; código do driver não localizado).

Uso no projeto: referência de comportamento/layout de botões. Não reutilizável direto (RP2040 + Pico SDK).

## 2. SwitchProControllerEsp32S3 (churunfa)

Fonte: https://deepwiki.com/churunfa/SwitchProControllerEsp32S3 (resumo; o GitHub direto não foi aberto)

- Arduino sobre ESP-IDF 5.5.1, PlatformIO, placa `esp32-s3-devkitc-1`, C++ GNU++23, LittleFS.
- USB via **Adafruit TinyUSB 3.7.3**; apresenta-se como HID VID `0x057E` / PID `0x2009`.
- Arquivos citados: `src/main.cpp`, `src/switch/driver/SwitchProDriver.h`, `src/read/ReadStrategyProcess.h`, `src/config/SimpleConfig.h`, `platformio.ini`.
- Entrada de comandos: UART a 3 Mbps (pacote `0xAA 0x55`) ou BLE GATT. **Não recebe Wi-Fi/UDP.**
- Hardware: ESP32-S3 com duas USB-C, 16 MB flash. Requer "Pro Controller Wired Communication" ativado no Switch.
- Licença: **PENDENTE** (não aparece na página). O README de terceiros abaixo a cita como MIT.
- Descritores e handshake: **PENDENTE** (páginas 4.3/5.2 do wiki e fontes não lidas).

## 3. Achado adicional: sticks3-switch-bridge (TaoXieSZ)

Fonte: https://github.com/TaoXieSZ/sticks3-switch-bridge

- Ponte Wi-Fi (TCP 8765) para ESP32-S3 (M5StickS3) que vira Pro Controller com fio no dock do Switch 2.
- Reutiliza descritores/handshake do repo churunfa. Declara MIT e atribui churunfa como MIT (**indireto**, confirmar no repo original).
- README diz testado em Switch 2 (firmware antigo do console). Limitações: sem rumble, IMU fixo, só 2.4 GHz, atualização do firmware do Switch pode quebrar o handshake.
- Stack: PlatformIO + pioarduino + Adafruit TinyUSB. Doc de protocolo: `docs/PROTOCOL.md` (não lido).
- Prova de conceito próxima da nossa arquitetura (Wi-Fi -> ESP32-S3 -> USB). Evidência de terceiros, não nossa.

## Conclusões

1. Base de firmware: stack do churunfa (ESP32-S3, Adafruit TinyUSB, driver Switch Pro) é a única referência com a emulação USB no ESP32-S3.
2. OGX-Mini serve de referência de mapeamento, não de código.
3. Nenhuma referência usa UDP; a camada UDP é nossa e fica separada da emulação USB.

## Pendências para a próxima etapa (arquivos necessários)

- `LICENSE` de churunfa/SwitchProControllerEsp32S3 e de MegaCadeDev/OGX-Mini-2026.
- `src/switch/driver/SwitchProDriver.h` e fontes associadas (descritor HID, handshake) de churunfa.
- `platformio.ini` de churunfa (versões exatas da toolchain).
- Se o acesso ao GitHub não permitir, o usuário pode colar esses arquivos na conversa.
