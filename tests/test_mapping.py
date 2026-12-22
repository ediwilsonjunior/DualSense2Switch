"""Remapeamento: do evento evdev até o pacote UDP decodificado (sem hardware)."""
import json
import random
import time

import pytest

from dualsense2switch import evdev_codes as ec
from dualsense2switch.app import Bridge
from dualsense2switch.builder import StateBuilder
from dualsense2switch.config import Config
from dualsense2switch.mapping import (
    DEFAULT_PROFILE_NAME, Mapper, ProfileError, ProfileManager, default_profile, validate_profile,
)
from dualsense2switch.mapping.profiles import Profile
from dualsense2switch.mapping.validation import validate_name
from dualsense2switch.physical import read_physical
from dualsense2switch.protocol import decode, encode
from dualsense2switch.rawinput import RESET_EVENT, RawInput
from dualsense2switch.simulator import Simulator
from dualsense2switch.sources import DESTINATIONS, Source
from dualsense2switch.state import Button, ControllerState

KEY = {
    "cross": ec.BTN_SOUTH, "circle": ec.BTN_EAST, "triangle": ec.BTN_NORTH, "square": ec.BTN_WEST,
    "l1": ec.BTN_TL, "r1": ec.BTN_TR, "l2": ec.BTN_TL2, "r2": ec.BTN_TR2, "l3": ec.BTN_THUMBL,
    "r3": ec.BTN_THUMBR, "options": ec.BTN_START, "create": ec.BTN_SELECT, "ps": ec.BTN_MODE,
}


def press(*names):
    return [(ec.EV_KEY, KEY[n], 1) for n in names]


def release(*names):
    return [(ec.EV_KEY, KEY[n], 0) for n in names]


class Rig:
    """Evento evdev -> estado físico -> perfil -> estado -> pacote UDP -> decodificação."""

    def __init__(self, profile=None):
        self.raw = RawInput()
        self.mapper = Mapper(profile or default_profile())

    def feed(self, events):
        self.raw.apply_all(events)
        return self.mapper.apply(read_physical(self.raw))

    def udp(self, events):
        state = self.feed(events)
        decoded = decode(encode(42, state)).state  # o que o ESP32-S3 receberia
        assert decoded == state
        return decoded


def profile_with(**dests):
    p = default_profile("Teste")
    for src, dest in dests.items():
        p.mapping[Source[src.upper()]] = dest
    return p


# ---------- botões ----------
def test_default_profile_cross_is_b_circle_is_a():
    st = Rig().udp(press("cross"))
    assert st.pressed(Button.B) and not st.pressed(Button.A)
    assert Rig().udp(press("circle")).pressed(Button.A)


def test_cross_to_a():
    st = Rig(profile_with(cross=Button.A, circle=Button.B)).udp(press("cross"))
    assert st.buttons == int(Button.A)


def test_cross_to_b():
    st = Rig(profile_with(cross=Button.B)).udp(press("cross"))
    assert st.buttons == int(Button.B)


def test_swap_buttons():
    rig = Rig(profile_with(cross=Button.A, circle=Button.B))
    assert rig.udp(press("cross")).buttons == int(Button.A)
    rig.feed(release("cross"))
    assert rig.udp(press("circle")).buttons == int(Button.B)


def test_all_default_buttons_reach_the_wire():
    expected = {
        "cross": Button.B, "circle": Button.A, "triangle": Button.X, "square": Button.Y, "l1": Button.L,
        "r1": Button.R, "l3": Button.LSTICK, "r3": Button.RSTICK, "options": Button.PLUS,
        "create": Button.MINUS, "ps": Button.HOME,
    }
    for name, button in expected.items():
        assert Rig().udp(press(name)).buttons == int(button), name


def test_l1_to_zl_and_r1_to_zr():
    rig = Rig(profile_with(l1=Button.ZL, r1=Button.ZR, l2=Button.L, r2=Button.R))
    st = rig.udp(press("l1", "r1"))
    assert st.pressed(Button.ZL) and st.pressed(Button.ZR) and st.l2 == 255 and st.r2 == 255


def test_two_sources_same_destination_or_rule():
    rig = Rig(profile_with(l1=Button.ZL))  # L1 e L2 -> ZL
    assert rig.udp(press("l1")).pressed(Button.ZL)
    st = rig.udp(press("l2"))
    assert st.pressed(Button.ZL)
    assert rig.udp(release("l1")).pressed(Button.ZL), "ainda há uma origem pressionada"
    assert not rig.udp(release("l2")).pressed(Button.ZL), "todas soltas => solta"


def test_simultaneous_presses_and_release():
    rig = Rig()
    st = rig.udp(press("cross", "circle", "l1", "options"))
    assert st.buttons == int(Button.B | Button.A | Button.L | Button.PLUS)
    st = rig.udp(release("circle"))
    assert st.buttons == int(Button.B | Button.L | Button.PLUS)
    assert rig.udp(release("cross", "l1", "options")).buttons == 0


def test_dpad_sources_and_remap():
    rig = Rig(profile_with(dpad_up=Button.A, dpad_left=Button.DPAD_RIGHT))
    st = rig.udp([(ec.EV_ABS, ec.ABS_HAT0Y, -1), (ec.EV_ABS, ec.ABS_HAT0X, -1)])
    assert st.pressed(Button.A) and st.pressed(Button.DPAD_RIGHT) and not st.pressed(Button.DPAD_UP)
    assert rig.udp([(ec.EV_ABS, ec.ABS_HAT0Y, 0), (ec.EV_ABS, ec.ABS_HAT0X, 0)]).buttons == 0


def test_source_without_destination_sends_nothing():
    st = Rig(profile_with(cross=None)).udp(press("cross"))
    assert st.buttons == 0


def test_every_destination_is_reachable():
    for dest in DESTINATIONS:
        st = Rig(profile_with(cross=dest)).udp(press("cross"))
        assert st.pressed(dest), dest


# ---------- gatilhos ----------
def test_trigger_analog_passthrough_in_default_profile():
    st = Rig().udp([(ec.EV_ABS, ec.ABS_Z, 60), (ec.EV_ABS, ec.ABS_RZ, 200)])
    assert (st.l2, st.r2) == (60, 200)
    assert not st.pressed(Button.ZL) and st.pressed(Button.ZR)  # limiar 128


def test_trigger_threshold_per_profile():
    p = default_profile("t")
    p.trigger_threshold = 30
    assert Rig(p).udp([(ec.EV_ABS, ec.ABS_Z, 40)]).pressed(Button.ZL)


def test_l2_remapped_does_not_leak_analog_to_zl():
    st = Rig(profile_with(l2=Button.A, l1=Button.ZL)).udp([(ec.EV_ABS, ec.ABS_Z, 255)])
    assert st.pressed(Button.A) and not st.pressed(Button.ZL) and st.l2 == 0


# ---------- analógicos ----------
def test_stick_invert_x_and_y():
    base = Rig().udp([(ec.EV_ABS, ec.ABS_X, 255), (ec.EV_ABS, ec.ABS_Y, 0)])
    assert base.lx == 4095 and base.ly == 4095  # Y: cima = maior
    p = default_profile("i")
    p.left.invert_x = p.left.invert_y = True
    inv = Rig(p).udp([(ec.EV_ABS, ec.ABS_X, 255), (ec.EV_ABS, ec.ABS_Y, 0)])
    assert inv.lx == 1 and inv.ly == 1


def test_individual_deadzone_per_stick():
    p = default_profile("dz")
    p.left.deadzone, p.right.deadzone = 0.30, 0.02
    ev = [(ec.EV_ABS, a, 128 + 25) for a in (ec.ABS_X, ec.ABS_RX)]  # ~0.2 de deflexão
    st = Rig(p).udp(ev)
    assert st.lx == 2048, "dentro da zona morta de 30%"
    assert st.rx > 2048 + 100, "fora da zona morta de 2%"


def test_swap_sticks():
    p = default_profile("sw")
    p.swap_sticks = True
    st = Rig(p).udp([(ec.EV_ABS, ec.ABS_X, 255), (ec.EV_ABS, ec.ABS_RX, 0)])
    assert st.rx == 4095 and st.lx == 1


def test_swap_keeps_settings_with_physical_stick():
    p = default_profile("swi")
    p.swap_sticks = True
    p.left.invert_x = True  # ajuste do analógico físico esquerdo
    st = Rig(p).udp([(ec.EV_ABS, ec.ABS_X, 255)])
    assert st.rx == 1 and st.lx == 2048


def test_reset_sticks_restores_defaults():
    p = default_profile("r")
    p.left.invert_x, p.right.deadzone, p.swap_sticks = True, 0.4, True
    p.reset_sticks()
    assert (p.left.invert_x, p.right.deadzone, p.swap_sticks) == (False, 0.08, False)


# ---------- regressão: perfil padrão == comportamento original ----------
def test_default_profile_matches_legacy_builder_randomized():
    rng = random.Random(1234)
    legacy = StateBuilder()
    codes = list(KEY.values())
    for _ in range(400):
        raw = RawInput()
        for c in codes:
            raw.apply(ec.EV_KEY, c, rng.randint(0, 1))
        for a in (ec.ABS_X, ec.ABS_Y, ec.ABS_RX, ec.ABS_RY, ec.ABS_Z, ec.ABS_RZ):
            raw.apply(ec.EV_ABS, a, rng.choice([0, 127, 128, 129, 255, rng.randint(0, 255)]))
        raw.apply(ec.EV_ABS, ec.ABS_HAT0X, rng.randint(-1, 1))
        raw.apply(ec.EV_ABS, ec.ABS_HAT0Y, rng.randint(-1, 1))
        assert Mapper(default_profile()).apply(read_physical(raw)) == legacy.build(raw)


# ---------- troca de perfil durante o uso ----------
def test_profile_switch_does_not_leave_stuck_buttons():
    rig = Rig(profile_with(cross=Button.B))
    assert rig.udp(press("cross")).buttons == int(Button.B)
    rig.mapper.set_profile(profile_with(cross=Button.A))  # troca com Cross ainda pressionado
    st = rig.feed([])
    assert st.buttons == 0, "nem B (antigo) nem A (novo) até soltar e pressionar de novo"
    assert rig.feed(release("cross")).buttons == 0
    assert rig.feed(press("cross")).buttons == int(Button.A)


def test_profile_switch_latch_only_affects_held_sources():
    rig = Rig()
    rig.feed(press("cross"))
    rig.mapper.set_profile(profile_with(cross=Button.A))
    assert rig.feed(press("circle")).buttons == int(Button.A), "outros botões funcionam na hora"


def test_profile_switch_latches_held_trigger():
    rig = Rig()
    rig.feed([(ec.EV_ABS, ec.ABS_Z, 255)])
    rig.mapper.set_profile(profile_with(l2=Button.ZL))
    st = rig.feed([])
    assert not st.pressed(Button.ZL) and st.l2 == 0
    st = rig.feed([(ec.EV_ABS, ec.ABS_Z, 0)])
    st = rig.feed([(ec.EV_ABS, ec.ABS_Z, 255)])
    assert st.pressed(Button.ZL) and st.l2 == 255


def test_invalid_profile_switch_keeps_previous_mapping():
    rig = Rig(profile_with(cross=Button.A))
    bad = default_profile("bad")
    bad.trigger_threshold = 0
    with pytest.raises(ProfileError):
        rig.mapper.set_profile(bad)
    assert rig.udp(press("cross")).buttons == int(Button.A)


def test_syn_dropped_reset_event_clears_raw_state():
    raw = RawInput()
    raw.apply_all(press("cross") + [(ec.EV_ABS, ec.ABS_Z, 200)])
    raw.apply(*RESET_EVENT)
    assert Mapper(default_profile()).apply(read_physical(raw)) == ControllerState()


# ---------- validação ----------
def test_validation_errors():
    p = default_profile("x")
    p.left.deadzone = 0.9
    p.trigger_threshold = 300
    p.mapping[Source.CROSS] = "A"  # type: ignore[assignment]
    codes = {i.code for i in validate_profile(p) if i.level == "error"}
    assert {"deadzone", "threshold", "dest"} <= codes
    with pytest.raises(ProfileError):
        Mapper(p)


@pytest.mark.parametrize("name", ["", "   ", "x" * 41, "a\nb"])
def test_invalid_names(name):
    with pytest.raises(ProfileError):
        validate_name(name)


def test_duplicate_destination_is_a_warning_not_error():
    issues = validate_profile(profile_with(cross=Button.A))
    assert any(i.code == "duplicate" for i in issues if i.level == "warning")
    assert not [i for i in issues if i.level == "error"]


def test_default_profile_has_only_capture_warning():
    warns = [i for i in validate_profile(default_profile()) if i.level == "warning"]
    assert [i.code for i in warns] == ["no_source"] and "Capture" in warns[0].message


# ---------- JSON estrito ----------
def test_profile_json_roundtrip():
    p = default_profile("rt")
    p.mapping[Source.CROSS] = Button.A
    p.mapping[Source.PS] = None
    p.left.invert_y, p.right.deadzone, p.swap_sticks, p.trigger_threshold = True, 0.2, True, 77
    back = Profile.from_dict(json.loads(json.dumps(p.to_dict())))
    assert back == p


@pytest.mark.parametrize("bad", [
    {"name": "n", "mapping": {"NOPE": "A"}},
    {"name": "n", "mapping": {"CROSS": "NOPE"}},
    {"name": "n", "mapping": {"CROSS": "A|B"}},
    {"name": "n", "sticks": {"left": {"deadzone": "x"}}},
    {"name": "n", "extra": 1},
    {"name": "n", "trigger_threshold": 1.5},
    {"mapping": {}},
    [],
])
def test_profile_from_dict_rejects(bad):
    with pytest.raises(ProfileError):
        Profile.from_dict(bad)


# ---------- gerenciador, persistência e XDG ----------
@pytest.fixture
def xdg(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def test_manager_uses_xdg_path_and_not_repo(xdg):
    m = ProfileManager()
    assert m.path == xdg / "dualsense2switch" / "profiles.json"
    m.create("A")
    assert m.path.exists()


def test_manager_default_profile_is_readonly_and_protected(xdg):
    m = ProfileManager()
    assert m.names() == [DEFAULT_PROFILE_NAME] and m.is_builtin()
    for op in (lambda: m.set_mapping(Source.CROSS, Button.A), lambda: m.rename(DEFAULT_PROFILE_NAME, "x"),
               lambda: m.delete(DEFAULT_PROFILE_NAME), lambda: m.reset_all(), lambda: m.create(DEFAULT_PROFILE_NAME)):
        with pytest.raises(ProfileError):
            op()


def test_manager_create_edit_save_load(xdg):
    m = ProfileManager()
    m.create("Jogo 1")
    m.set_mapping(Source.CROSS, Button.A)
    m.set_stick("left", deadzone=0.2, invert_y=True)
    m.set_swap(True)
    m.set_trigger_threshold(90)
    m.create("Jogo 2", copy_from="Jogo 1", activate=False)
    assert m.save_error == ""

    again = ProfileManager()  # carrega automaticamente
    assert again.names() == [DEFAULT_PROFILE_NAME, "Jogo 1", "Jogo 2"]
    assert again.active_name == "Jogo 1"
    p = again.active
    assert p.mapping[Source.CROSS] is Button.A and p.left.deadzone == 0.2 and p.left.invert_y
    assert p.swap_sticks and p.trigger_threshold == 90
    assert again.get("Jogo 2") == m.get("Jogo 2").copy("Jogo 2")


def test_manager_switch_rename_delete(xdg):
    m = ProfileManager()
    seen = []
    m.on_change(lambda prof: seen.append(prof.name))
    m.create("A")
    m.create("B")
    m.set_active("A")
    m.rename("A", "Alfa")
    assert m.active_name == "Alfa" and m.names() == [DEFAULT_PROFILE_NAME, "Alfa", "B"]
    m.delete("Alfa")
    assert m.active_name == DEFAULT_PROFILE_NAME and "Alfa" not in m.names()
    assert seen[-1] == DEFAULT_PROFILE_NAME
    with pytest.raises(ProfileError):
        m.create("B")
    with pytest.raises(ProfileError):
        m.rename("B", "  ")
    with pytest.raises(ProfileError):
        m.set_active("não existe")
    assert ProfileManager().names() == [DEFAULT_PROFILE_NAME, "B"]


def test_manager_rejects_invalid_edit_and_keeps_profile(xdg):
    m = ProfileManager()
    m.create("A")
    with pytest.raises(ProfileError):
        m.set_stick("left", deadzone=0.7)
    with pytest.raises(ProfileError):
        m.set_trigger_threshold(0)
    with pytest.raises(ProfileError):
        m.set_stick("middle", deadzone=0.1)
    assert m.active.left.deadzone == 0.08 and m.active.trigger_threshold == 128


def test_manager_restore_default(xdg):
    m = ProfileManager()
    m.create("A")
    m.set_mapping(Source.CROSS, Button.A)
    m.set_mapping(Source.CIRCLE, None)
    m.set_stick("right", invert_x=True)
    m.reset_mapping()
    assert m.active.mapping == default_profile().mapping and m.active.right.invert_x
    m.reset_sticks()
    assert not m.active.right.invert_x
    m.set_mapping(Source.CROSS, Button.A)
    m.reset_all()
    assert m.active == default_profile("A")


def test_manager_corrupt_file_is_quarantined(xdg):
    path = xdg / "dualsense2switch" / "profiles.json"
    path.parent.mkdir(parents=True)
    path.write_text("{isso não é json", encoding="utf-8")
    m = ProfileManager()
    assert m.names() == [DEFAULT_PROFILE_NAME] and m.load_warnings
    assert list(path.parent.glob("profiles.json.corrupt-*")), "cópia do arquivo ruim preservada"


def test_manager_skips_only_bad_profiles(xdg):
    path = xdg / "dualsense2switch" / "profiles.json"
    path.parent.mkdir(parents=True)
    good = default_profile("Bom").to_dict()
    path.write_text(json.dumps({
        "version": 1, "active": "Fantasma",
        "profiles": [good, {"name": "Ruim", "mapping": {"CROSS": "ZZ"}}, default_profile(DEFAULT_PROFILE_NAME).to_dict(),
                     good],
    }), encoding="utf-8")
    m = ProfileManager()
    assert m.names() == [DEFAULT_PROFILE_NAME, "Bom"]
    assert len(m.load_warnings) == 4  # ruim, nome reservado, duplicado, ativo inexistente
    assert m.active_name == DEFAULT_PROFILE_NAME


def test_manager_save_failure_is_reported_not_raised(xdg):
    m = ProfileManager(path=xdg / "arquivo" / "profiles.json")
    (xdg / "arquivo").write_text("sou um arquivo, não um diretório")
    m.create("A")
    assert "Não foi possível salvar" in m.save_error and m.names() == [DEFAULT_PROFILE_NAME, "A"]


# ---------- ponta a ponta: Bridge -> UDP real -> simulador ----------
class Handle:
    name = "Fake DualSense"

    def __init__(self):
        self.pending = []

    def initial_events(self):
        return []

    def push(self, events):
        self.pending.extend(events)  # acumula: nenhum evento é perdido se o leitor ainda não consumiu

    def read(self, timeout):
        if self.pending:
            ev, self.pending = self.pending, []
            return ev
        time.sleep(min(timeout, 0.01))
        return []

    def close(self):
        pass


class OneShot:
    def __init__(self, handle):
        self.handle, self.used = handle, False

    def open(self):
        from dualsense2switch.capture import DeviceNotFound

        if self.used:
            raise DeviceNotFound("já aberto")
        self.used = True
        return self.handle


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_bridge_remaps_and_switches_profile_over_real_udp():
    handle = Handle()
    sim = Simulator(port=0, timeout_ms=400, host="127.0.0.1")
    sim.start()
    cfg = Config(esp_host="127.0.0.1", udp_port=sim.port, rate_hz=250)
    bridge = Bridge(cfg, OneShot(handle), profile_with(cross=Button.A, circle=Button.B))
    bridge.start_capture()
    try:
        assert wait_for(lambda: bridge.snapshot().device_connected)
        bridge.start_stream()
        handle.push(press("cross"))
        assert wait_for(lambda: sim.snapshot()[0].buttons == int(Button.A)), "Cross -> A chegou pela rede"
        bridge.set_profile(profile_with(cross=Button.X))
        assert wait_for(lambda: sim.snapshot()[0].buttons == 0), "sem botão preso após trocar de perfil"
        handle.push(release("cross"))
        assert wait_for(lambda: not handle.pending)
        handle.push(press("cross"))
        assert wait_for(lambda: sim.snapshot()[0].buttons == int(Button.X))
        assert bridge.snapshot().profile_name == "Teste"
    finally:
        bridge.stop()
        sim.stop()
        sim.join(2)


# ---------- trava só quando o mapeamento de botões muda ----------
def test_bridge_latch_only_when_button_mapping_changes():
    handle = Handle()
    bridge = Bridge(Config(), OneShot(handle), default_profile("A"))
    bridge.start_capture()
    try:
        assert wait_for(lambda: bridge.snapshot().device_connected)
        handle.push(press("cross"))
        assert wait_for(lambda: bridge.snapshot().state.pressed(Button.B))
        sticks = default_profile("A")
        sticks.left.invert_x = True  # só analógico
        bridge.set_profile(sticks)
        assert bridge.snapshot().state.pressed(Button.B), "mudança de analógico não solta botões"
        renamed = default_profile("B")  # só o nome (e o analógico antigo)
        bridge.set_profile(renamed)
        assert bridge.snapshot().state.pressed(Button.B)
        bridge.set_profile(profile_with(cross=Button.A))  # mapeamento mudou: trava
        assert bridge.snapshot().state.buttons == 0
        assert bridge.snapshot().profile_name == "Teste"
    finally:
        bridge.stop()


def test_manager_notifies_only_when_active_profile_is_affected(xdg):
    m = ProfileManager()
    seen = []
    m.on_change(lambda p: seen.append(p.name))
    m.create("A")  # ativa: notifica
    m.create("B", activate=False)  # inativo: não notifica
    m.rename("B", "C")  # inativo: não notifica
    m.delete("C")  # inativo: não notifica
    assert seen == ["A"]
    m.rename("A", "Z")  # ativo: notifica (nome novo)
    assert seen == ["A", "Z"]
