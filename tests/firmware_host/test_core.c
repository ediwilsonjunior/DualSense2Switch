/* Testes no host (gcc) do núcleo C do firmware. Uso: test_core <caminho shared/test_vectors.txt> */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ds2s_nintendo_map.h"
#include "ds2s_protocol.h"
#include "ds2s_rx.h"
#include "ds2s_switchpro.h"
#include "ds2s_switchpro_data.h"

static int failures, checks;
#define CHECK(cond)                                                                   \
    do {                                                                              \
        checks++;                                                                     \
        if (!(cond)) {                                                                \
            failures++;                                                               \
            fprintf(stderr, "FALHOU %s:%d: %s\n", __FILE__, __LINE__, #cond);         \
        }                                                                             \
    } while (0)

static size_t unhex(const char *s, uint8_t *out, size_t max) {
    if (strcmp(s, "-") == 0) return 0;
    size_t n = strlen(s) / 2;
    if (n > max) n = max;
    for (size_t i = 0; i < n; i++) {
        unsigned v;
        sscanf(s + 2 * i, "%2x", &v);
        out[i] = (uint8_t)v;
    }
    return n;
}

static void put16(uint8_t *p, uint16_t v) { p[0] = v & 0xFF; p[1] = v >> 8; }
static void put32(uint8_t *p, uint32_t v) { put16(p, v & 0xFFFF); put16(p + 2, v >> 16); }

static void make_packet(uint8_t pkt[DS2S_PACKET_SIZE], uint32_t seq, uint32_t buttons, uint16_t lx) {
    memcpy(pkt, "DS2S", 4);
    pkt[4] = 1; pkt[5] = 1;
    put32(pkt + 6, seq);
    put32(pkt + 10, buttons);
    put16(pkt + 14, lx); put16(pkt + 16, 2048); put16(pkt + 18, 2048); put16(pkt + 20, 2048);
    pkt[22] = 0; pkt[23] = 0;
    put16(pkt + 24, ds2s_crc16(pkt, 24));
}

static void test_vectors(const char *path) {
    FILE *f = fopen(path, "r");
    CHECK(f != NULL);
    if (!f) return;
    char kind[16], hex[128], rest[128];
    int valid = 0, invalid = 0;
    while (fscanf(f, "%15s %127s", kind, hex) == 2) {
        uint8_t buf[64];
        size_t n = unhex(hex, buf, sizeof(buf));
        uint32_t seq = 0;
        ds2s_controller_t c;
        if (strcmp(kind, "valid") == 0) {
            unsigned long s, b; unsigned lx, ly, rx, ry, l2, r2;
            CHECK(fscanf(f, "%lu %lu %u %u %u %u %u %u", &s, &b, &lx, &ly, &rx, &ry, &l2, &r2) == 8);
            CHECK(ds2s_parse(buf, n, &seq, &c) == DS2S_OK);
            CHECK(seq == s && c.buttons == b && c.lx == lx && c.ly == ly && c.rx == rx && c.ry == ry &&
                  c.l2 == l2 && c.r2 == r2);
            valid++;
        } else {
            CHECK(fscanf(f, "%127s", rest) == 1);
            ds2s_status_t st = ds2s_parse(buf, n, &seq, &c);
            CHECK(strcmp(ds2s_status_name(st), rest) == 0);
            invalid++;
        }
    }
    fclose(f);
    CHECK(valid >= 4 && invalid >= 8);
}

static void test_protocol_basics(void) {
    CHECK(ds2s_crc16((const uint8_t *)"123456789", 9) == 0x29B1);
    CHECK(ds2s_seq_diff(1, 0) == 1);
    CHECK(ds2s_seq_diff(0, 0xFFFFFFFFu) == 1);
    CHECK(ds2s_seq_diff(0xFFFFFFFFu, 0) == -1);
    CHECK(strcmp(ds2s_status_name(DS2S_ERR_CRC), "crc") == 0);
}

static void test_rx(void) {
    ds2s_rx_t rx;
    uint8_t p[DS2S_PACKET_SIZE];
    ds2s_rx_init(&rx, 250);

    make_packet(p, 100, DS2S_BTN_A, 3000);
    CHECK(ds2s_rx_feed(&rx, p, sizeof p, 0));
    CHECK(rx.connected && (ds2s_rx_state(&rx, 10).buttons & DS2S_BTN_A));

    make_packet(p, 104, 0, 2048); /* perdeu 101..103 */
    CHECK(ds2s_rx_feed(&rx, p, sizeof p, 20));
    CHECK(rx.stats.lost == 3);
    CHECK(!ds2s_rx_feed(&rx, p, sizeof p, 21)); /* duplicado */
    CHECK(rx.stats.out_of_order == 1);

    CHECK(!ds2s_rx_feed(&rx, (const uint8_t *)"lixo", 4, 22));
    CHECK(rx.stats.invalid[DS2S_ERR_LENGTH] == 1);
    p[12] ^= 0xFF;
    CHECK(!ds2s_rx_feed(&rx, p, sizeof p, 23));
    CHECK(rx.stats.invalid[DS2S_ERR_CRC] == 1);

    /* timeout solta tudo */
    make_packet(p, 105, DS2S_BTN_B | DS2S_BTN_ZR, 4000);
    CHECK(ds2s_rx_feed(&rx, p, sizeof p, 30));
    ds2s_controller_t st = ds2s_rx_state(&rx, 200);
    CHECK(st.buttons == DS2S_BTN_B + DS2S_BTN_ZR);
    st = ds2s_rx_state(&rx, 400);
    CHECK(st.buttons == 0 && st.lx == 2048 && !rx.connected && rx.stats.timeouts == 1);

    /* reconexão com seq reiniciada */
    make_packet(p, 1, DS2S_BTN_X, 2048);
    CHECK(ds2s_rx_feed(&rx, p, sizeof p, 500));
    CHECK(rx.connected && rx.stats.reconnects == 1);

    /* inválido não renova o timeout */
    ds2s_rx_feed(&rx, (const uint8_t *)"x", 1, 700);
    CHECK(ds2s_rx_state(&rx, 800).buttons == 0);

    /* wraparound do seq e do relógio (millis) */
    ds2s_rx_init(&rx, 250);
    make_packet(p, 0xFFFFFFFEu, 0, 2048);
    CHECK(ds2s_rx_feed(&rx, p, sizeof p, 0xFFFFFFF0u));
    make_packet(p, 0, 0, 2048);
    CHECK(ds2s_rx_feed(&rx, p, sizeof p, 0x00000005u));
    CHECK(rx.stats.received == 2 && rx.stats.lost == 1 && rx.connected);
}

static void test_mapping(void) {
    ds2s_controller_t c;
    ds2s_ns_input_t ns;
    ds2s_controller_neutral(&c);
    ds2s_map_to_nintendo(&c, &ns);
    CHECK(ns.buttons[0] == 0x00 && ns.buttons[1] == 0x80 && ns.buttons[2] == 0x00);
    CHECK(ns.left_stick[0] == 0x00 && ns.left_stick[1] == 0x08 && ns.left_stick[2] == 0x80); /* = referência */
    CHECK(ns.right_stick[0] == 0x00 && ns.right_stick[1] == 0x08 && ns.right_stick[2] == 0x80);

    c.buttons = DS2S_BTN_A | DS2S_BTN_B | DS2S_BTN_X | DS2S_BTN_Y | DS2S_BTN_R | DS2S_BTN_ZR;
    ds2s_map_to_nintendo(&c, &ns);
    CHECK(ns.buttons[0] == (0x08 | 0x04 | 0x02 | 0x01 | 0x40 | 0x80));

    c.buttons = DS2S_BTN_MINUS | DS2S_BTN_PLUS | DS2S_BTN_LSTICK | DS2S_BTN_RSTICK | DS2S_BTN_HOME | DS2S_BTN_CAPTURE;
    ds2s_map_to_nintendo(&c, &ns);
    CHECK(ns.buttons[1] == (0x01 | 0x02 | 0x08 | 0x04 | 0x10 | 0x20 | 0x80));

    c.buttons = DS2S_BTN_DPAD_UP | DS2S_BTN_DPAD_DOWN | DS2S_BTN_DPAD_LEFT | DS2S_BTN_DPAD_RIGHT | DS2S_BTN_L | DS2S_BTN_ZL;
    ds2s_map_to_nintendo(&c, &ns);
    CHECK(ns.buttons[2] == (0x02 | 0x01 | 0x08 | 0x04 | 0x40 | 0x80));

    /* analógicos: ida e volta para todos os valores de 12 bits nos eixos */
    int ok = 1;
    for (uint16_t v = 0; v <= 4095; v++) {
        uint8_t d[3];
        ds2s_pack_stick(v, (uint16_t)(4095 - v), d);
        if (ds2s_stick_x(d) != v || ds2s_stick_y(d) != 4095 - v) ok = 0;
    }
    CHECK(ok);
    uint8_t d[3];
    ds2s_pack_stick(4095, 0, d);
    CHECK(d[0] == 0xFF && d[1] == 0x0F && d[2] == 0x00);
    ds2s_pack_stick(0, 4095, d);
    CHECK(d[0] == 0x00 && d[1] == 0xF0 && d[2] == 0xFF);
}

/* ---------- motor Switch Pro ---------- */
typedef struct {
    int sent;
    int fail;
    uint8_t last_id;
    uint8_t last[DS2S_SP_REPORT_SIZE];
} tx_t;

static bool fake_tx(uint8_t id, const uint8_t *data, void *ctx) {
    tx_t *t = ctx;
    if (t->fail) return false;
    t->sent++;
    t->last_id = id;
    memcpy(t->last, data, DS2S_SP_REPORT_SIZE);
    return true;
}

static void host_feature(ds2s_sp_t *sp, uint8_t cmd, const uint8_t *args, size_t nargs) {
    uint8_t b[64] = {0};
    b[0] = 0x01;
    b[10] = cmd;
    if (nargs > 0) memcpy(&b[11], args, nargs);
    ds2s_sp_set_report(sp, 0, b, sizeof b);
}

static void host_config(ds2s_sp_t *sp, uint8_t sub) {
    uint8_t b[64] = {0x80, sub};
    ds2s_sp_set_report(sp, 0, b, sizeof b);
}

static void test_switchpro(void) {
    const uint8_t mac_tail[3] = {0x11, 0x22, 0x33};
    ds2s_sp_t sp;
    tx_t tx = {0};
    uint32_t now = 100;
    ds2s_sp_init(&sp, mac_tail, now);

    CHECK(ds2s_sp_report_descriptor_size == 203);
    CHECK(ds2s_sp_report_descriptor[0] == 0x05 && ds2s_sp_report_descriptor[202] == 0xC0);

    /* 1) identificação espontânea: 0x81 0x01, tipo Pro, MAC invertido */
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    CHECK(tx.last_id == 0 && tx.last[0] == 0x81 && tx.last[1] == 0x01 && tx.last[3] == 0x03);
    CHECK(tx.last[4] == 0x33 && tx.last[5] == 0x22 && tx.last[6] == 0x11 && tx.last[7] == 0x8a &&
          tx.last[8] == 0xbb && tx.last[9] == 0x7c);

    /* 2) intervalo mínimo de 5 ms entre envios */
    host_config(&sp, 0x02); /* handshake */
    now += 2;
    CHECK(!ds2s_sp_poll(&sp, now, fake_tx, &tx));
    now += 3;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    CHECK(tx.last[0] == 0x81 && tx.last[1] == 0x02);

    /* 3) ainda sem "ready": nada além de respostas */
    now += 5;
    CHECK(!ds2s_sp_poll(&sp, now, fake_tx, &tx));
    host_config(&sp, 0x03); /* baud */
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[0] == 0x81 && tx.last[1] == 0x03);

    /* 4) desabilitar timeout USB => pronto; resposta 0x30 <sub> */
    host_config(&sp, 0x04);
    CHECK(sp.is_ready);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[0] == 0x30 && tx.last[1] == 0x04);

    /* 5) informações do dispositivo */
    host_feature(&sp, 0x02, NULL, 0);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    CHECK(tx.last[0] == 0x21 && tx.last[2] == 0x8E && tx.last[13] == 0x82 && tx.last[14] == 0x02);
    CHECK(tx.last[15] == 0x03 && tx.last[16] == 0x49 && tx.last[17] == 0x03 && tx.last[18] == 0x02);
    CHECK(memcmp(&tx.last[19], sp.mac, 6) == 0 && tx.last[25] == 0x01 && tx.last[26] == 0x02);

    /* 6) leitura SPI: 0x6020, 0x10 bytes = factory[0x20..0x2F]; eco do endereço */
    const uint8_t spi[] = {0x20, 0x60, 0x00, 0x00, 0x10};
    host_feature(&sp, 0x10, spi, sizeof spi);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    CHECK(tx.last[13] == 0x90 && tx.last[14] == 0x10 && tx.last[15] == 0x20 && tx.last[16] == 0x60 &&
          tx.last[19] == 0x10);
    CHECK(memcmp(&tx.last[20], &ds2s_sp_factory_config_data[0x20], 0x10) == 0);

    /* 7) leitura SPI fora dos bancos => 0xFF; e leitura que passa do fim do banco 0x8000 não estoura */
    const uint8_t spi_bad[] = {0x00, 0x70, 0x00, 0x00, 0x08};
    host_feature(&sp, 0x10, spi_bad, sizeof spi_bad);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    for (int i = 0; i < 8; i++) CHECK(tx.last[20 + i] == 0xFF);
    const uint8_t spi_edge[] = {0x30, 0x80, 0x00, 0x00, 0x20}; /* 0x8030 + 0x20 passa de 0x3F */
    host_feature(&sp, 0x10, spi_edge, sizeof spi_edge);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    CHECK(memcmp(&tx.last[20], &ds2s_sp_user_calibration_data[0x30], 0x0F) == 0);
    for (int i = 0x0F; i < 0x20; i++) CHECK(tx.last[20 + i] == 0xFF);
    const uint8_t spi_huge[] = {0x00, 0x60, 0x00, 0x00, 0xFF}; /* tamanho > espaço no relatório */
    host_feature(&sp, 0x10, spi_huge, sizeof spi_huge);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));

    /* 8) set mode, luzes, IMU, vibração */
    const uint8_t mode = 0x30;
    host_feature(&sp, 0x03, &mode, 1);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[13] == 0x80 && tx.last[14] == 0x03 && tx.last[15] == 0x30);
    const uint8_t pl = 0x01;
    host_feature(&sp, 0x30, &pl, 1);
    CHECK(sp.player_id == 1);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[13] == 0x80 && tx.last[15] == 0x03);
    host_feature(&sp, 0x40, &pl, 1);
    CHECK(sp.imu_enabled);
    host_feature(&sp, 0x48, &pl, 1);
    CHECK(sp.vibration_enabled);
    host_feature(&sp, 0x7E, NULL, 0); /* desconhecido: responde 0x80 cmd 0x03 */
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[13] == 0x80 && tx.last[14] == 0x7E && tx.last[15] == 0x03);

    /* 9) relatório de entrada 0x30 periódico, com contador e botões */
    ds2s_controller_t c;
    ds2s_ns_input_t ns;
    ds2s_controller_neutral(&c);
    c.buttons = DS2S_BTN_A | DS2S_BTN_DPAD_UP;
    c.lx = 4095;
    ds2s_map_to_nintendo(&c, &ns);
    ds2s_sp_set_input(&sp, &ns);
    ds2s_sp_poll(&sp, now + 0, fake_tx, &tx); /* dentro da janela de 5 ms: nada */
    now += 5;
    uint8_t before = sp.last_report_counter;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx));
    CHECK(tx.last_id == 0 && tx.last[0] == 0x30 && tx.last[1] == before);
    CHECK(tx.last[3] == 0x08 && (tx.last[4] & 0x80) && tx.last[5] == 0x02);
    CHECK(ds2s_stick_x(&tx.last[6]) == 4095 && ds2s_stick_y(&tx.last[6]) == 2048);
    CHECK(tx.last[2] == 0x8E && tx.last[12] == 0x09);
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[1] == (uint8_t)(before + 1));

    /* 10) falha de envio mantém a resposta na fila */
    host_config(&sp, 0x05);
    tx.fail = 1;
    now += 5;
    CHECK(!ds2s_sp_poll(&sp, now, fake_tx, &tx) && sp.report_queued);
    tx.fail = 0;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && tx.last[0] == 0x30 && tx.last[1] == 0x05 && !sp.report_queued);

    /* 11) relatórios malformados são ignorados sem travar */
    uint8_t shortb[3] = {0x01, 0, 0};
    ds2s_sp_set_report(&sp, 0, shortb, sizeof shortb);
    ds2s_sp_set_report(&sp, 0, NULL, 0);
    uint8_t one[1] = {0x80};
    ds2s_sp_set_report(&sp, 0, one, 1);
    uint8_t rumble[10] = {0x10};
    ds2s_sp_set_report(&sp, 0, rumble, sizeof rumble);
    CHECK(!sp.report_queued);

    /* 12) contador dá a volta 255 -> 0 */
    sp.last_report_counter = 255;
    now += 5;
    CHECK(ds2s_sp_poll(&sp, now, fake_tx, &tx) && sp.last_report_counter == 0);
}

int main(int argc, char **argv) {
    test_protocol_basics();
    if (argc > 1) test_vectors(argv[1]);
    else CHECK(!"informe o caminho de test_vectors.txt");
    test_rx();
    test_mapping();
    test_switchpro();
    printf("%d verificacoes, %d falhas\n", checks, failures);
    return failures ? 1 : 0;
}
