import socket
import sys
import time
from pathlib import Path

import pytest

from dualsense2switch.net import NetError, UdpSender
from dualsense2switch.protocol import (
    PACKET_SIZE,
    ProtocolError,
    crc16_ccitt,
    decode,
    encode,
    seq_diff,
)
from dualsense2switch.receiver import PacketReceiver
from dualsense2switch.simulator import Simulator, format_state
from dualsense2switch.state import Button, ControllerState

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import gen_vectors  # noqa: E402

PKT = encode(10, ControllerState(buttons=int(Button.A), lx=3000))


def test_crc_check_value():
    assert crc16_ccitt(b"123456789") == 0x29B1


def test_roundtrip_and_size():
    st = ControllerState(buttons=int(Button.A | Button.ZR), lx=1, ly=4095, rx=2048, ry=77, l2=3, r2=255)
    data = encode(42, st)
    assert len(data) == PACKET_SIZE
    pkt = decode(data)
    assert pkt.seq == 42 and pkt.state == st


def test_encode_rejects_out_of_range_state():
    with pytest.raises(ValueError):
        encode(0, ControllerState(lx=5000))


def test_seq_wraps_on_encode():
    assert decode(encode(2**32 + 5, ControllerState())).seq == 5


def test_seq_diff_wraparound():
    assert seq_diff(1, 0) == 1
    assert seq_diff(0, 0xFFFFFFFF) == 1
    assert seq_diff(0xFFFFFFFF, 0) == -1
    assert seq_diff(5, 5) == 0


def test_vectors_file_in_sync_with_generator():
    assert (ROOT / "shared" / "test_vectors.txt").read_text(encoding="utf-8") == gen_vectors.render()


def _vector_lines():
    for line in (ROOT / "shared" / "test_vectors.txt").read_text(encoding="utf-8").splitlines():
        yield line.split()


def test_vectors_decode_and_reject():
    seen_valid = seen_invalid = 0
    for parts in _vector_lines():
        data = b"" if parts[1] == "-" else bytes.fromhex(parts[1])
        if parts[0] == "valid":
            seq, buttons, lx, ly, rx, ry, l2, r2 = map(int, parts[2:])
            pkt = decode(data)
            assert pkt.seq == seq
            assert pkt.state == ControllerState(buttons, lx, ly, rx, ry, l2, r2)
            assert encode(seq, pkt.state) == data
            seen_valid += 1
        else:
            with pytest.raises(ProtocolError) as exc:
                decode(data)
            assert exc.value.reason == parts[2], parts
            seen_invalid += 1
    assert seen_valid >= 4 and seen_invalid >= 8


@pytest.mark.parametrize("data,reason", [(b"", "length"), (PKT[:-1], "length"), (PKT + b"x", "length")])
def test_invalid_lengths(data, reason):
    with pytest.raises(ProtocolError) as exc:
        decode(data)
    assert exc.value.reason == reason


def test_corrupted_byte_detected_by_crc():
    bad = bytearray(PKT)
    bad[15] ^= 0x01
    with pytest.raises(ProtocolError) as exc:
        decode(bytes(bad))
    assert exc.value.reason == "crc"


# ---------- receptor: timeout, ordem, reconexão ----------
def test_receiver_accepts_and_updates_state():
    rx = PacketReceiver(0.25)
    assert rx.feed(encode(1, ControllerState(buttons=int(Button.A))), 0.0)
    assert rx.connected and rx.state(0.01).pressed(Button.A)


def test_receiver_timeout_releases_everything():
    rx = PacketReceiver(0.25)
    rx.feed(encode(1, ControllerState(buttons=int(Button.A), lx=4000)), 0.0)
    assert rx.state(0.2).pressed(Button.A)
    st = rx.state(0.3)
    assert st == ControllerState() and not rx.connected
    assert rx.stats.timeouts == 1


def test_receiver_reconnect_accepts_restarted_sequence():
    rx = PacketReceiver(0.25)
    rx.feed(encode(5000, ControllerState()), 0.0)
    assert not rx.feed(encode(1, ControllerState()), 0.05)  # fora de ordem enquanto conectado
    assert rx.feed(encode(1, ControllerState(buttons=int(Button.B))), 1.0)  # após timeout
    assert rx.connected and rx.stats.reconnects == 1
    assert rx.state(1.01).pressed(Button.B)


def test_receiver_counts_loss_duplicates_and_invalid():
    rx = PacketReceiver(1.0)
    rx.feed(encode(10, ControllerState()), 0.0)
    rx.feed(encode(14, ControllerState()), 0.01)  # perdeu 11,12,13
    assert not rx.feed(encode(14, ControllerState()), 0.02)  # duplicado
    assert not rx.feed(b"lixo", 0.03)
    assert not rx.feed(PKT[:-2] + b"\x00\x00", 0.04)
    s = rx.stats
    assert (s.received, s.lost, s.out_of_order) == (2, 3, 1)
    assert s.invalid == {"length": 1, "crc": 1}


def test_receiver_sequence_wraparound_is_not_loss():
    rx = PacketReceiver(1.0)
    rx.feed(encode(0xFFFFFFFE, ControllerState()), 0.0)
    assert rx.feed(encode(0, ControllerState()), 0.01)  # seq 0 após 0xFFFFFFFE: diff = 2, aceito
    assert rx.stats.received == 2 and rx.stats.lost == 1


def test_receiver_invalid_packet_does_not_refresh_timeout():
    rx = PacketReceiver(0.25)
    rx.feed(encode(1, ControllerState(buttons=int(Button.A))), 0.0)
    rx.feed(b"lixo", 0.2)
    assert rx.state(0.3) == ControllerState()


# ---------- UDP real em loopback ----------
def test_sender_to_simulator_loopback():
    sim = Simulator(port=0, timeout_ms=300, host="127.0.0.1")
    sim.start()
    state = ControllerState(buttons=int(Button.X | Button.DPAD_UP), lx=3500, l2=200)
    sender = UdpSender("127.0.0.1", sim.port, lambda: state, rate_hz=250)
    sender.start()
    try:
        deadline = time.time() + 3
        while time.time() < deadline and sim.snapshot()[2]["received"] < 50:
            time.sleep(0.02)
        st, connected, info = sim.snapshot()
        assert connected and st == state
        assert info["received"] >= 50 and not info["invalid"]
        assert "CONECTADO" in format_state(st, connected, info)
    finally:
        sender.stop()
        sender.join(2)
    time.sleep(0.5)  # timeout do receptor
    st, connected, info = sim.snapshot()
    assert not connected and st == ControllerState() and info["timeouts"] >= 1
    sim.stop()
    sim.join(2)


def test_simulator_survives_garbage_datagrams():
    sim = Simulator(port=0, timeout_ms=300, host="127.0.0.1")
    sim.start()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for junk in (b"", b"\x00" * 3, b"DS2S" + b"\xff" * 22, b"A" * 1500):
        s.sendto(junk, ("127.0.0.1", sim.port))
    s.sendto(PKT, ("127.0.0.1", sim.port))
    time.sleep(0.2)
    _, connected, info = sim.snapshot()
    assert connected and info["received"] == 1 and sum(info["invalid"].values()) == 4
    sim.stop()
    sim.join(2)
    s.close()


def test_sender_invalid_host():
    with pytest.raises(NetError):
        UdpSender("host.invalido.local.", 4210, lambda: ControllerState())
