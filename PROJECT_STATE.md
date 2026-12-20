# PROJECT_STATE

Última atualização: 2026-12-20 (Etapa 1 concluída, Etapa 2 parcial)

## 1. Objetivo
Controlar um Nintendo Switch 2 (dock) com DualSense USB num Linux Mint, via app Python -> UDP/Wi-Fi -> ESP32-S3 -> emulação USB Switch Pro. Open-source.

## 2. Arquitetura atual
Ver `docs/ARCHITECTURE.md`. Pipeline: capture -> normalize -> mapping -> UDP (porta 4210, 250 Hz alvo) -> ESP32-S3 -> USB HID Switch Pro.

## 3. Estrutura de diretórios
`desktop/ firmware/ shared/ docs/ tests/` (esqueletos com `.gitkeep`).

## 4. Arquivos implementados
- README.md, PROJECT_STATE.md
- docs/ARCHITECTURE.md, docs/REFERENCE_ANALYSIS.md
- Nenhum código ainda.

## 5. Funcionalidades (estados da Regra 9)
| Funcionalidade | Estado |
|---|---|
| Análise das referências | Implementada (parcial: código-fonte não lido) |
| Estrutura do repositório | Implementada |
| Núcleo Python, GUI, protocolo UDP, simulador | Planejada |
| Firmware, emulação USB | Planejada (Pendente de hardware) |
| Compatibilidade Switch 2 | Não validada |

## 6. Decisões técnicas
D1 a D4 em `docs/ARCHITECTURE.md` (D2 provisória).

## 7. Dependências (previstas)
Desktop: Python 3, evdev, PySide6, pytest. Firmware: PlatformIO, Adafruit TinyUSB (versões a confirmar no `platformio.ini` de churunfa).

## 8. Problemas conhecidos / pendências
- Licenças de OGX-Mini-2026 e churunfa não verificadas. Licença do nosso projeto indefinida.
- Código-fonte das referências não lido (descritor HID e handshake pendentes).
- GitHub: a integração lista 3 repositórios com permissão de push (`Tematv`, `MILCLE`, `Hidrosee`, todos de outros projetos). Não há ferramenta para **criar** repositório. Nada foi publicado.
- `desktop/` e `firmware/` ainda sem código.

## 9. Testes realizados
Nenhum. Nada foi executado nem compilado (sem execução de código e sem hardware).

## 10. Próxima etapa
Publicar a estrutura (o usuário cria o repositório vazio `DualSense2Switch` no GitHub ou envia os arquivos manualmente). Depois: Etapa 3 (núcleo Python: detecção, evdev, normalização, `ControllerState`). Em paralelo, obter o código-fonte das referências para a Etapa 8.
