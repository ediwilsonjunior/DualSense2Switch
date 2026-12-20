# PROJECT_STATE

Última atualização: 2026-12-20. Etapas 1 a 10 implementadas; testes de software passam; **firmware não compilado; nada validado em hardware**.

## 1. Objetivo
Controlar um Nintendo Switch 2 (dock) com DualSense USB no Linux Mint: app Python -> UDP/Wi-Fi (4210, alvo 250 Hz) -> ESP32-S3 -> emulação USB Switch Pro. Open-source (MIT, com partes derivadas: ver `THIRD_PARTY_NOTICES.md`).

## 2. Arquitetura atual
`docs/ARCHITECTURE.md`. Núcleo do firmware em C puro (`firmware/lib/ds2s_core`), testado no host; camada Arduino/TinyUSB fina em `firmware/src`.

## 3. Estrutura
```
desktop/dualsense2switch/  state evdev_codes rawinput normalize mapping builder capture config
                           protocol receiver net simulator app __main__  gui/(theme widgets main_window)
firmware/lib/ds2s_core/src ds2s_protocol ds2s_rx ds2s_nintendo_map ds2s_switchpro ds2s_switchpro_data (C)
firmware/src               main wifi_manager udp_receiver usb_switch_pro diagnostics   firmware/include config.h secrets.example.h
shared/                    PROTOCOL.md test_vectors.txt (gerado por tests/gen_vectors.py)
tests/                     test_core test_protocol_net test_bridge test_firmware_host.py gen_vectors.py firmware_host/(C)
docs/                      ARCHITECTURE REFERENCE_ANALYSIS PHYSICAL_TESTS
```

## 4/5. Funcionalidades (estados da Regra 9)
| Funcionalidade | Estado |
|---|---|
| Análise das referências (código lido: churunfa; OGX-Mini só README) | Implementada |
| Detecção DualSense + evdev + reconexão (lógica) | Testada por software (fonte falsa); **evdev real não testado** |
| Normalização, mapeamento, estado padronizado, config | Testada por software |
| Protocolo UDP v1 (26 B, CRC16, seq) Python e C | Testada por software (vetores compartilhados Python/C) |
| Emissor UDP + simulador + bridge (loopback real 127.0.0.1) | Testada por software |
| GUI PySide6 | Implementada; **não executada** (PySide6 não instalado aqui) |
| Núcleo C do firmware (parser, rx/timeout, mapa Nintendo, motor Switch Pro) | Testada por software (129 verificações, gcc + ASan/UBSan) |
| Glue Arduino (Wi-Fi, UDP, TinyUSB, diagnóstico) | Implementada; **não compilada** (sem PlatformIO/ESP32 toolchain) |
| Emulação USB Switch Pro no ESP32-S3 | Pendente de hardware |
| Reconhecimento pelo Switch 2 / dock | **Não validada fisicamente** |
| Taxa real de 250 Hz via Wi-Fi | Pendente de hardware |

## 6. Decisões técnicas
- D1 ESP32-S3 (USB nativa). D2 PlatformIO + Arduino + Adafruit TinyUSB 3.7.3 (mesma base da referência; **confirmada** pelo `platformio.ini` de churunfa, que usa pioarduino 55.03.37).
- D3 USB isolado da rede: `ds2s_switchpro.c` não conhece UDP; `usb_switch_pro.cpp` só faz transporte.
- D4 Descritor HID e calibração copiados **sem alteração** da referência (MIT, avisos em `THIRD_PARTY_NOTICES.md`); handshake portado de `SwitchProDriver.cpp`. Nada inventado.
- D5 Diferenças deliberadas do port: checagem de tamanho dos relatórios e de limites na "SPI flash"; sem threads (mutex externo). Valores de resposta preservados.
- D6 Mapa de botões posicional (Cruz=B, Círculo=A, Triângulo=X, Quadrado=Y). Y do estado: cima = maior; a GUI e o mapa Nintendo seguem isso.
- D7 Timeout 250 ms: receptor solta tudo e aceita qualquer `seq` ao voltar. Emissor envia alguns pacotes neutros ao parar.
- D8 Sem autenticação UDP (rede local confiável).

## 7. Dependências
Python >= 3.10; evdev, PySide6 (opcionais, extras `capture`/`gui`), pytest. Firmware: PlatformIO, pioarduino 55.03.37, Adafruit TinyUSB 3.7.3. Testes C: gcc + make.

## 8. Problemas conhecidos / riscos
- **Firmware nunca compilado**: espere erros na primeira compilação (API do TinyUSB/Arduino).
- Códigos evdev do DualSense (BTN_SOUTH etc., eixos Z/RZ para L2/R2, HAT0) baseados no driver `hid-playstation` padrão; **não verificado com o controle real**. Botão Capture sem origem padrão.
- Referência churunfa: `unknown` bytes da calibração copiados como estão; o README dela afirma suporte a Switch 1 e 2, sem evidência independente aqui. Projeto de terceiros (sticks3-switch-bridge) relata teste no Switch 2 (README).
- Licença do OGX-Mini-2026 não verificada (só README lido); nenhum código dele foi usado.
- Referência exige a opção de comunicação com fio do Pro Controller ativada no Switch.
- Atualização de firmware do Switch pode quebrar o handshake. Sem rumble real nem IMU (relatório fixo, como a referência).
- `timeout_ms` configurado no app não é enviado ao ESP32-S3 (vale `DS2S_TIMEOUT_MS` em `firmware/include/config.h`).
- Aviso de nome: o repositório foi movido/renomeado pelo GitHub (`DualSense2Switch`); o git imprime aviso de redirecionamento, mas o push funciona.

## 9. Testes realizados (executados nesta sessão)
- `python3 -m pytest`: 42 testes passando (inclui o `make` dos testes C).
- `make -C tests/firmware_host test`: 129 verificações, 0 falhas (gcc, `-Werror`, ASan/UBSan).
- Loopback UDP real (emissor -> simulador) com 250 Hz alvo: recebimento e timeout verificados em 127.0.0.1.
- Não testado: DualSense real, evdev real, GUI, compilação do firmware, qualquer hardware.

## 10. Próxima etapa
1. Instalar `PySide6` e `evdev` no Linux Mint e seguir `docs/PHYSICAL_TESTS.md` seção 1 (valida captura e GUI com o controle real).
2. Comprar o ESP32-S3 (2 USB-C); compilar com `pio run` (seção 2) e corrigir erros de compilação.
3. Testes de Wi-Fi/UDP e de dock (seções 3 e 4); registrar resultados aqui.
Melhorias opcionais depois: enviar timeout/config ao ESP32-S3, botão Capture, mapeamento editável na GUI, rumble.
