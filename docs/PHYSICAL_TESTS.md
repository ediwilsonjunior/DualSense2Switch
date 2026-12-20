# Guia de testes físicos (Etapa 10)

Nada deste guia foi executado ainda: o ESP32-S3 não foi comprado e o firmware **não foi compilado** (sem PlatformIO
no ambiente de desenvolvimento). Siga a ordem; cada fase isola um possível problema.

## 0. Hardware recomendado
- ESP32-S3 com **duas portas USB-C** (ex.: ESP32-S3-DevKitC-1): **UART/COM** (gravar e log) e **USB/OTG** (nativa, vai ao Switch).
  Segundo a referência, nunca ligue o Switch na porta UART/COM.
- Cabo USB-C de dados para as duas portas. Wi-Fi 2,4 GHz.

## 1. Testar o app sem ESP32-S3 (Linux Mint)
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[gui,test]"          # PySide6, evdev, pytest
sudo usermod -aG input $USER          # reinicie a sessão; sem isso não há acesso a /dev/input
python -m dualsense2switch monitor    # conecte o DualSense por USB: botões/analógicos devem aparecer
python -m dualsense2switch simulate   # terminal 1
python -m dualsense2switch send --host 127.0.0.1   # terminal 2: o simulador deve mostrar CONECTADO
python -m dualsense2switch            # interface gráfica
```
Verificar (marque no `PROJECT_STATE.md` só o que realmente observou):
- [ ] Cruz/Círculo/Quadrado/Triângulo aparecem como B/A/Y/X (se trocados, ajuste `key_overrides` em `~/.config/dualsense2switch/config.json`).
- [ ] Direcional, L1/R1, L2/R2 (barra analógica e ZL/ZR), L3/R3, Create (−), Options (+), PS (Home).
- [ ] Analógicos: cima no stick = barra para cima na GUI; zona morta sem "drift".
- [ ] Desconectar o DualSense: GUI mostra "não encontrado"; reconectar volta sozinho.
- [ ] `Capture` não tem origem padrão (o touchpad é outro dispositivo evdev). Mapeie manualmente se quiser.

## 2. Gravar o ESP32-S3
```bash
cp firmware/include/secrets.example.h firmware/include/secrets.h   # edite SSID e senha (2,4 GHz)
pip install platformio
cd firmware
pio run                      # compilar: PRIMEIRA vez que este código é compilado, espere ajustes
pio run -t upload            # com a placa ligada pela porta UART/COM
pio device monitor -b 115200 # log em Serial0
```
Se a placa não entrar em modo de gravação: segure BOOT, toque em RESET, solte BOOT. Ajuste `board_upload.flash_size`
em `platformio.ini` ao seu módulo.

## 3. Wi-Fi e UDP (sem console ainda)
1. No monitor, procure `[DS2S] UDP :4210 em <IP>`. Anote o IP.
2. No app: IP do ESP32-S3, porta 4210, **Iniciar transmissão**.
3. No log deve aparecer `sinal=ok` e `ok=` crescendo (~250/s). `perdidos`/`fora_ordem` baixos.
- [ ] Taxa real recebida em pacotes/s: ____ (o alvo de 250 Hz **não é garantido**; meça).
- [ ] Parar a transmissão: após ~250 ms `sinal=SEM` e `timeouts` incrementa.

## 4. Conectar ao dock do Switch 2
1. No console: Configurações → Controles e acessórios → ativar **comunicação com fio do Pro Controller**
   (nome exato varia com o idioma/versão do sistema).
2. Ligue a porta **USB/OTG** do ESP32-S3 a uma porta USB do **dock**. O console deve estar no dock.
3. No log: `usb=montado` e depois `usb=pronto` (o host terminou o handshake).
4. O console deve reconhecer um Pro Controller; teste no menu HOME com o DualSense.
- [ ] Reconhecido como controle: ____
- [ ] Todos os botões/analógicos corretos: ____
- [ ] Latência subjetiva aceitável: ____
- [ ] Versão do sistema do Switch 2 usada: ____ (atualizações podem quebrar o handshake)

## 5. Diagnóstico
| Sintoma | Verificar |
|---|---|
| Não compila | Versões do `platformio.ini`; envie o erro. É a primeira compilação do código. |
| `wifi=OFF` | SSID/senha em `secrets.h`; rede 2,4 GHz. |
| `ok=0` mas `udp>0` | `inv[...]`: `len` = versão do app diferente; `crc` = pacote corrompido; `magic` = tráfego não-DS2S na porta. |
| `udp=0` | IP/porta no app; firewall do roteador (isolamento de clientes/AP isolation); PC e ESP na mesma sub-rede. |
| `usb=desconectado` | Cabo na porta errada (use USB/OTG); cabo só de carga. |
| `usb=montado` e nunca `pronto` | Opção de comunicação com fio desativada; handshake recusado. Capture o log e reporte. |
| Botões trocados | `key_overrides` (app) ou tabela em `ds2s_nintendo_map.c`. |
| Analógico Y invertido | `invert_y` na configuração; se só o console inverte, corrigir em `ds2s_nintendo_map.c`. |
| Atraso/engasgos | Sinal Wi-Fi (`rssi`), `perdidos`, taxa real; reduza `rate_hz` para 125. |
