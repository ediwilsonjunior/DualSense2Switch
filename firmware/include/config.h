#pragma once
// Parâmetros do firmware (não contém credenciais; Wi-Fi fica em secrets.h, ignorado pelo git).

#define DS2S_UDP_PORT 4210            // deve coincidir com o app desktop
#define DS2S_TIMEOUT_MS 250           // sem pacote válido por este tempo => solta todos os botões
#define DS2S_WIFI_RETRY_MS 5000       // intervalo entre tentativas de reconexão
#define DS2S_LOG_BAUD 115200          // log em Serial0 (porta UART/COM da placa)
#define DS2S_DIAG_PERIOD_MS 1000      // período do relatório de diagnóstico
#define DS2S_UDP_MAX_PER_LOOP 32      // datagramas processados por iteração do loop
