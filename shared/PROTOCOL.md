# Protocolo UDP v1

Transporte: UDP, porta padrão **4210**, um datagrama por estado completo, alvo 250 Hz.
Tamanho fixo: **26 bytes**, little-endian.

| Offset | Tipo | Campo |
|---|---|---|
| 0 | char[4] | magic `"DS2S"` |
| 4 | u8 | versão (=1) |
| 5 | u8 | tipo (=1, estado) |
| 6 | u32 | seq (incrementa a cada pacote, módulo 2^32) |
| 10 | u32 | botões (máscara abaixo) |
| 14 | u16 | lx (0..4095, centro 2048) |
| 16 | u16 | ly (0..4095, **cima = valor maior**) |
| 18 | u16 | rx |
| 20 | u16 | ry |
| 22 | u8 | l2 (0..255) |
| 23 | u8 | r2 (0..255) |
| 24 | u16 | CRC-16/CCITT-FALSE dos bytes 0..23 (poly 0x1021, init 0xFFFF; check "123456789" = 0x29B1) |

## Botões (bit)
0 B, 1 A, 2 Y, 3 X, 4 L, 5 R, 6 ZL, 7 ZR, 8 MINUS, 9 PLUS, 10 LSTICK, 11 RSTICK, 12 HOME, 13 CAPTURE,
14 DPAD_UP, 15 DPAD_DOWN, 16 DPAD_LEFT, 17 DPAD_RIGHT. Bits 18..31 devem ser 0.

## Validação (ordem fixa; o motivo da rejeição é o primeiro que falhar)
`length` -> `magic` -> `crc` -> `version` -> `type` -> `range` (sticks > 4095 ou bits reservados).

## Sequência, timeout e reconexão
- Recebido com `seq_diff(seq, last) <= 0` (aritmética com sinal mod 2^32) enquanto conectado: descartado (fora de ordem/duplicado).
- Perdidos = `diff - 1` quando `diff > 1`.
- Sem pacote válido por `timeout` (padrão 250 ms): receptor vai a **estado neutro** (solta tudo) e `conectado = falso`.
- Após timeout, o próximo pacote válido é aceito com qualquer `seq` (o remetente pode ter reiniciado).
- O emissor inicia `seq` a partir do relógio em ms.

Segurança: sem autenticação nem criptografia. Use apenas em rede local confiável.

Vetores de teste compartilhados (Python e C): `shared/test_vectors.txt`, gerado por `tests/gen_vectors.py`.
