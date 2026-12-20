"""Gera shared/test_vectors.txt (usado por testes Python e C).

Formato:
  valid   <hex> <seq> <buttons> <lx> <ly> <rx> <ry> <l2> <r2>
  invalid <hex> <motivo>
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "desktop"))

from dualsense2switch.protocol import crc16_ccitt, encode  # noqa: E402
from dualsense2switch.state import ControllerState  # noqa: E402

VALID = [
    (0, ControllerState()),
    (1, ControllerState(buttons=0b11, lx=0, ly=4095, rx=1, ry=4094, l2=255, r2=1)),
    (0xFFFFFFFF, ControllerState(buttons=(1 << 18) - 1, lx=4095, ly=2048, rx=2048, ry=0, l2=0, r2=255)),
    (123456, ControllerState(buttons=1 << 14 | 1 << 1, lx=1234, ly=3210, rx=2000, ry=2100, l2=17, r2=99)),
]


def refix(pkt: bytearray) -> bytes:
    pkt[24:26] = struct.pack("<H", crc16_ccitt(bytes(pkt[:24])))
    return bytes(pkt)


def lines() -> list[str]:
    out = []
    for seq, st in VALID:
        out.append(
            f"valid {encode(seq, st).hex()} {seq} {st.buttons} {st.lx} {st.ly} {st.rx} {st.ry} {st.l2} {st.r2}"
        )
    good = bytearray(encode(7, ControllerState()))
    out.append(f"invalid {bytes(good[:25]).hex()} length")
    longer = bytes(good) + b"\x00"
    out.append(f"invalid {longer.hex()} length")
    out.append("invalid - length")  # datagrama vazio
    bad = bytearray(good); bad[0] = ord("X")
    out.append(f"invalid {bytes(bad).hex()} magic")
    bad = bytearray(good); bad[12] ^= 0xFF
    out.append(f"invalid {bytes(bad).hex()} crc")
    bad = bytearray(good); bad[4] = 2
    out.append(f"invalid {refix(bad).hex()} version")
    bad = bytearray(good); bad[5] = 9
    out.append(f"invalid {refix(bad).hex()} type")
    bad = bytearray(good); bad[14:16] = struct.pack("<H", 4096)
    out.append(f"invalid {refix(bad).hex()} range")
    bad = bytearray(good); bad[10:14] = struct.pack("<I", 1 << 20)
    out.append(f"invalid {refix(bad).hex()} range")
    return out


def render() -> str:
    return "\n".join(lines()) + "\n"


if __name__ == "__main__":
    (ROOT / "shared" / "test_vectors.txt").write_text(render(), encoding="utf-8")
    print("shared/test_vectors.txt atualizado")
