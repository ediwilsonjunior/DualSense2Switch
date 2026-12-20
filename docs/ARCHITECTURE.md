# Arquitetura

## Fluxo

```
DualSense (USB, evdev)
  -> desktop/capture   (eventos brutos)
  -> desktop/normalize (estado padronizado ControllerState)
  -> desktop/mapping   (botões lógicos)
  -> desktop/net       (pacotes UDP, 250 Hz, seq)
  ==== Wi-Fi 2.4 GHz, UDP :4210 ====
  -> firmware/net      (Wi-Fi + UDP)
  -> firmware/protocol (parser + validação)
  -> firmware/state    (estado + timeout)
  -> firmware/mapping  (estado -> relatório Switch Pro)
  -> firmware/usb      (emulação HID Switch Pro, handshake)
  -> Dock do Switch 2
```

A GUI (PySide6) apenas observa/controla o núcleo; não contém lógica de protocolo.

## Módulos desktop (`desktop/`)

| Módulo | Responsabilidade |
|---|---|
| `capture/` | Detectar DualSense, ler evdev |
| `normalize/` | Analógicos (-1..1 ou 0..255), gatilhos, `ControllerState` |
| `mapping/` | Botão DualSense -> botão lógico |
| `net/` | Serializar pacote, enviar UDP, taxa e timeout |
| `gui/` | Interface escura PySide6 |
| `config/` | Configurações persistentes (IP, porta, taxa, timeout) |
| `simulator/` | Receptor UDP simulado (Etapa 6) |

## Módulos firmware (`firmware/`)

Núcleo C (`firmware/lib/ds2s_core`, testável no host): `ds2s_protocol` (parser), `ds2s_rx` (estado/ordem/timeout), `ds2s_nintendo_map`, `ds2s_switchpro` (handshake), `ds2s_switchpro_data` (descritor/calibração). Camada Arduino (`firmware/src`): `wifi_manager`, `udp_receiver`, `usb_switch_pro` (isolado da rede), `diagnostics`, `main`.

## Protocolo UDP (`shared/`)

Binário v1, 26 bytes, CRC-16/CCITT-FALSE, `seq` u32. Especificação em `shared/PROTOCOL.md`; vetores comuns Python/C em `shared/test_vectors.txt`. Porta 4210, alvo 250 Hz.

## Decisões (provisórias)

| # | Decisão | Justificativa | Status |
|---|---|---|---|
| D1 | ESP32-S3 com porta USB nativa | Única referência de emulação USB no ESP32-S3 (churunfa) | Planejada |
| D2 | Base de firmware: PlatformIO + Arduino/ESP-IDF + Adafruit TinyUSB 3.7.3 (como churunfa) | Permite portar descritor/handshake sem reescrever | Confirmada pelo `platformio.ini` da referência (não compilada por nós) |
| D3 | USB isolado de UDP por interface (`usb_switch_pro` recebe só um relatório pronto) | Trocar a base USB sem tocar na rede | Planejada |
| D4 | Descritores/handshake copiados das referências, nunca inventados | Requisito do projeto | Regra |

## Riscos

- Switch 2 só em dock; compatibilidade só vale após teste físico.
- Atualização de firmware do Switch pode quebrar o handshake.
- Latência Wi-Fi/UDP: 250 Hz não está garantido, medir no hardware.
- ESP32-S3 precisa de 2 portas USB-C (uma nativa para o dock) para depuração, conforme referência.
