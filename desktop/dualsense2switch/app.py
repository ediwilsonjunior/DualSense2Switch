"""Bridge: captura -> normalização -> perfil de remapeamento -> PadState -> emissor UDP.

Sem dependência de GUI (usável headless). Nenhuma operação potencialmente lenta (DNS, I/O de dispositivo,
envio UDP) roda na thread chamadora: o leitor e o emissor têm threads próprias e a resolução de nome é feita
em uma thread auxiliar.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from .capture import DeviceSource, DualSenseReader, EvdevSource, ReaderCallbacks
from .config import Config
from .mapping import Mapper, Profile, default_profile
from .net import NetError, UdpSender
from .physical import PhysicalState, read_physical
from .rawinput import Event, RawInput
from .state import NEUTRAL, ControllerState

STREAM_STOPPED = "parado"
STREAM_RESOLVING = "resolvendo"
STREAM_SENDING = "enviando"
STREAM_ERROR = "erro"


@dataclass(frozen=True)
class BridgeSnapshot:
    state: ControllerState  # estado remapeado (o que é enviado ao ESP32-S3)
    physical: PhysicalState  # estado físico do DualSense (antes do perfil)
    device_connected: bool
    device_name: str
    device_status: str  # motivo de o DualSense não estar conectado ("" quando conectado)
    streaming: bool
    stream_status: str
    stream_error: str
    sent: int
    errors: int
    measured_hz: float
    last_error: str
    profile_name: str


class Bridge:
    def __init__(self, config: Config, source: DeviceSource | None = None, profile: Profile | None = None) -> None:
        config.validate()
        self._lock = threading.Lock()
        self._stream_lock = threading.Lock()
        self._raw = RawInput()
        self._mapper = Mapper(profile or default_profile())
        self._config = config
        self._physical = PhysicalState()
        self._state = NEUTRAL
        self._device_connected = False
        self._device_name = ""
        self._device_status = ""
        self._reader = DualSenseReader(
            source or EvdevSource(),
            ReaderCallbacks(self._on_connected, self._on_lost, self._on_events, self._on_status),
        )
        self._sender: UdpSender | None = None
        self._starting = False
        self._stream_gen = 0
        self._stream_error = ""
        self._force_neutral = False

    # --- ciclo de vida ---
    def start_capture(self) -> None:
        if not self._reader.is_alive():
            self._reader.start()

    def stop(self) -> None:
        self.stop_stream()
        self._reader.stop()
        if self._reader.is_alive():
            self._reader.join(2)

    def apply_config(self, config: Config) -> None:
        """Atualiza parâmetros de rede; vale na próxima transmissão (o remapeamento vem do perfil)."""
        config.validate()
        self._config = config

    def set_profile(self, profile: Profile) -> None:
        """Aplica o perfil imediatamente.

        Se o mapeamento de botões (ou o limiar dos gatilhos) mudou, os botões já pressionados ficam travados
        até serem soltos. Mudanças só de nome ou de analógicos não travam nada.
        """
        with self._lock:
            cur = self._mapper.profile
            buttons_changed = profile.mapping != cur.mapping or profile.trigger_threshold != cur.trigger_threshold
            self._mapper.set_profile(profile, latch=buttons_changed)
            self._state = self._mapper.apply(self._physical)

    # --- transmissão ---
    def start_stream(self) -> None:
        """Valida e inicia em segundo plano; falhas (ex.: host inválido) aparecem em `snapshot().stream_error`."""
        cfg = self._config
        cfg.validate(require_host=True)
        with self._stream_lock:
            if self._starting or (self._sender is not None and self._sender.is_alive()):
                return
            self._starting = True
            self._stream_error = ""
            self._stream_gen += 1
            gen = self._stream_gen
        self._force_neutral = False
        threading.Thread(target=self._start_worker, args=(cfg, gen), name="stream-start", daemon=True).start()

    def _start_worker(self, cfg: Config, gen: int) -> None:
        try:
            sender = UdpSender(cfg.esp_host, cfg.udp_port, self._current_state, cfg.rate_hz)  # pode resolver DNS
        except NetError as exc:
            with self._stream_lock:
                if gen == self._stream_gen:
                    self._stream_error = str(exc)
                    self._starting = False
            return
        with self._stream_lock:
            if gen != self._stream_gen:  # foi parado enquanto resolvia
                sender.close()
                return
            sender.start()
            self._sender = sender
            self._starting = False

    def stop_stream(self) -> None:
        with self._stream_lock:
            self._stream_gen += 1  # invalida inicialização em andamento
            self._starting = False
            sender, self._sender = self._sender, None
        if sender is None:
            return
        # Alguns pacotes neutros antes de parar: o ESP solta os botões sem esperar o timeout.
        self._force_neutral = True
        time.sleep(3.0 / max(self._config.rate_hz, 1))
        sender.stop()
        sender.join(2)
        self._force_neutral = False

    # --- callbacks do leitor (thread do leitor) ---
    def _on_connected(self, name: str) -> None:
        with self._lock:
            self._raw.reset()
            self._mapper.reset()
            self._physical = PhysicalState()
            self._device_connected, self._device_name = True, name
            self._state = NEUTRAL

    def _on_lost(self) -> None:
        with self._lock:
            self._raw.reset()
            self._mapper.reset()
            self._physical = PhysicalState()
            self._device_connected, self._device_name = False, ""
            self._state = NEUTRAL

    def _on_status(self, message: str) -> None:
        with self._lock:
            self._device_status = message

    def _on_events(self, events: list[Event]) -> None:
        with self._lock:
            self._raw.apply_all(events)
            self._physical = read_physical(self._raw)
            self._state = self._mapper.apply(self._physical)

    # --- leitura ---
    def _current_state(self) -> ControllerState:
        if self._force_neutral:
            return NEUTRAL
        with self._lock:
            return self._state

    def snapshot(self) -> BridgeSnapshot:
        with self._stream_lock:
            sender, starting, error = self._sender, self._starting, self._stream_error
        alive = sender is not None and sender.is_alive()
        if alive:
            status = STREAM_SENDING
        elif starting:
            status = STREAM_RESOLVING
        elif error:
            status = STREAM_ERROR
        else:
            status = STREAM_STOPPED
        with self._lock:
            return BridgeSnapshot(
                state=self._state,
                physical=self._physical,
                device_connected=self._device_connected,
                device_name=self._device_name,
                device_status=self._device_status,
                streaming=alive,
                stream_status=status,
                stream_error=error,
                sent=sender.sent if sender else 0,
                errors=sender.errors if sender else 0,
                measured_hz=sender.measured_hz if sender else 0.0,
                last_error=sender.last_error if sender else "",
                profile_name=self._mapper.profile.name,
            )
