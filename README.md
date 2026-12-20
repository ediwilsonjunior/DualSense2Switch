# DualSense2Switch

Controle de um Nintendo Switch 2 (dock) usando um DualSense conectado por USB a um PC Linux Mint.

```
DualSense (USB) -> App Python (evdev) -> UDP/Wi-Fi :4210 -> ESP32-S3 -> USB HID "Switch Pro" -> Dock do Switch 2
```

> **Status:** software testado no PC (42 testes Python + 129 verificações em C). O firmware **não foi compilado** e
> **nada foi testado em hardware**: a compatibilidade com o Switch 2 **não está validada**. Veja `PROJECT_STATE.md`.

## Uso rápido (sem ESP32-S3)
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[gui,test]"
sudo usermod -aG input $USER        # reinicie a sessão
python -m dualsense2switch simulate # receptor simulado
python -m dualsense2switch send --host 127.0.0.1
python -m dualsense2switch          # interface gráfica
python -m pytest                    # testes
```
Hardware, gravação e testes físicos: `docs/PHYSICAL_TESTS.md`.

## Estrutura
| Pasta | Conteúdo |
|---|---|
| `desktop/` | App Python: captura, normalização, mapeamento, UDP, simulador, GUI PySide6, configuração |
| `firmware/` | ESP32-S3: núcleo C (`lib/ds2s_core`) + camada Arduino/TinyUSB (`src`) |
| `shared/` | Protocolo UDP (`PROTOCOL.md`) e vetores de teste comuns |
| `docs/` | Arquitetura, análise das referências, guia de testes físicos |
| `tests/` | pytest + testes C no host |

## Aviso
O firmware usa VID/PID do Pro Controller da Nintendo (0x057E/0x2009) apenas para uso pessoal com console próprio.
Não distribua produto que se passe por hardware Nintendo. Sem afiliação com a Nintendo.

## Licença
MIT (`LICENSE`). Partes derivadas de churunfa/SwitchProControllerEsp32S3 (MIT): `THIRD_PARTY_NOTICES.md`.
