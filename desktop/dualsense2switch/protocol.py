"""Protocolo UDP binário v1 (especificação: shared/PROTOCOL.md). Little-endian, 26 bytes."""
from __future__ import annotations

import binascii
import struct
from dataclasses import dataclass

from .state import ControllerState

MAGIC = b"DS2S"
VERSION = 1
TYPE_STATE = 1
PACKET_SIZE = 26
_BODY = struct.Struct("<4sBBIIHHHHBB")  # 24 bytes
_CRC = struct.Struct("<H")
assert _BODY.size + _CRC.size == PACKET_SIZE

SEQ_MOD = 1 << 32


class ProtocolError(ValueError):
    """`reason`: length | magic | crc | version | type | range."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


@dataclass(frozen=True)
class Packet:
    seq: int
    state: ControllerState


def crc16_ccitt(data: bytes, init: int = 0xFFFF) -> int:
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF). Check("123456789") = 0x29B1."""
    return binascii.crc_hqx(data, init)


def encode(seq: int, state: ControllerState) -> bytes:
    if not state.is_valid():
        raise ValueError("ControllerState fora dos limites")
    body = _BODY.pack(
        MAGIC, VERSION, TYPE_STATE, seq % SEQ_MOD, state.buttons,
        state.lx, state.ly, state.rx, state.ry, state.l2, state.r2,
    )
    return body + _CRC.pack(crc16_ccitt(body))


def decode(data: bytes) -> Packet:
    if len(data) != PACKET_SIZE:
        raise ProtocolError("length", f"{len(data)} bytes, esperado {PACKET_SIZE}")
    body, (crc,) = data[: _BODY.size], _CRC.unpack_from(data, _BODY.size)
    magic, version, ptype, seq, buttons, lx, ly, rx, ry, l2, r2 = _BODY.unpack(body)
    if magic != MAGIC:
        raise ProtocolError("magic")
    if crc != crc16_ccitt(body):
        raise ProtocolError("crc")
    if version != VERSION:
        raise ProtocolError("version", str(version))
    if ptype != TYPE_STATE:
        raise ProtocolError("type", str(ptype))
    state = ControllerState(buttons, lx, ly, rx, ry, l2, r2)
    if not state.is_valid():
        raise ProtocolError("range")
    return Packet(seq, state)


def seq_diff(new: int, last: int) -> int:
    """Diferença com sinal em aritmética módulo 2^32 (>0: novo é mais recente)."""
    return ((new - last + (1 << 31)) % SEQ_MOD) - (1 << 31)
