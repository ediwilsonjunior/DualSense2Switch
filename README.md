# DualSense2Switch

Controle de um Nintendo Switch 2 (dock) usando um DualSense conectado por USB a um PC Linux Mint.

```
DualSense (USB) -> App Python (Linux) -> UDP/Wi-Fi (porta 4210) -> ESP32-S3 -> USB HID "Switch Pro" -> Dock do Switch 2
```

> **Status: fase inicial (estrutura + análise).** Nada foi compilado nem testado em hardware.
> A compatibilidade com o Switch 2 **não está validada** por este projeto. Veja `PROJECT_STATE.md`.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `desktop/` | App Python (captura evdev, normalização, mapeamento, GUI PySide6, cliente UDP, configurações) |
| `firmware/` | Firmware ESP32-S3 (Wi-Fi, UDP, parser, estado, mapeamento Nintendo, emulação USB, diagnósticos) |
| `shared/` | Especificação do protocolo UDP, compartilhada por desktop e firmware |
| `docs/` | Arquitetura e análise das referências |
| `tests/` | Testes automatizados (desktop e simulador) |

## Documentos

- `PROJECT_STATE.md`: estado atual e próxima tarefa (ponto de retomada).
- `docs/ARCHITECTURE.md`: arquitetura e decisões.
- `docs/REFERENCE_ANALYSIS.md`: análise dos projetos de referência.

## Aviso

A emulação usa VID/PID da Nintendo (0x057E/0x2009) apenas para uso pessoal com console próprio. Não distribua produto que se passe por hardware Nintendo. Projeto não afiliado à Nintendo.

## Licença

A definir (pendente: verificar licenças das referências, ver `docs/REFERENCE_ANALYSIS.md`).
