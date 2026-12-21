"""CLI: gui (padrão) | simulate | monitor | send."""
from __future__ import annotations

import argparse
import sys
import time

from .config import Config, ConfigError
from .mapping import ProfileError


def _cmd_simulate(args: argparse.Namespace) -> int:
    from .simulator import run_cli

    run_cli(args.port, args.timeout_ms)
    return 0


def _load_profile(name: str | None):
    """Perfil pedido por --profile, ou o ativo salvo (o mesmo da interface gráfica)."""
    from .mapping import ProfileManager

    manager = ProfileManager(autosave=False)
    for warning in manager.load_warnings:
        print(f"Aviso: {warning}", file=sys.stderr)
    if name:
        manager.set_active(name)
    print(f"Perfil: {manager.active_name}")
    return manager.active


def _run_bridge(cfg: Config, stream: bool, profile_name: str | None = None) -> int:
    from .app import Bridge

    bridge = Bridge(cfg, profile=_load_profile(profile_name))
    bridge.start_capture()
    try:
        if stream:
            bridge.start_stream()
        print("Ctrl+C para sair.")
        while True:
            s = bridge.snapshot()
            names = ",".join(s.state.pressed_names()) or "-"
            dev = s.device_name or (s.device_status or "DualSense NÃO encontrado")
            print(
                f"{dev} | L=({s.state.lx},{s.state.ly}) R=({s.state.rx},{s.state.ry}) "
                f"L2={s.state.l2} R2={s.state.r2} | {names}"
                + (f" | UDP {s.stream_status} {s.measured_hz:.0f} Hz enviados={s.sent} erros={s.errors}"
                   f"{' ' + s.stream_error if s.stream_error else ''}" if stream else "")
            )
            time.sleep(0.2)
    except KeyboardInterrupt:
        return 0
    finally:
        bridge.stop()


def _cmd_gui(args: argparse.Namespace) -> int:
    try:
        from .gui import run

        return run()
    except ModuleNotFoundError as exc:
        print(f"Dependência ausente ({exc}). Instale: pip install PySide6 evdev", file=sys.stderr)
        return 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dualsense2switch")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="interface gráfica (padrão)")
    s = sub.add_parser("simulate", help="receptor UDP simulado (sem ESP32-S3)")
    s.add_argument("--port", type=int, default=4210)
    s.add_argument("--timeout-ms", type=int, default=250)
    m = sub.add_parser("monitor", help="mostra o DualSense (já remapeado) no terminal, sem enviar")
    m.add_argument("--profile", help="nome do perfil (padrão: o ativo salvo)")
    t = sub.add_parser("send", help="envia ao ESP32-S3 (ou ao simulador) sem GUI")
    t.add_argument("--profile", help="nome do perfil (padrão: o ativo salvo)")
    t.add_argument("--host", required=True)
    t.add_argument("--port", type=int, default=4210)
    t.add_argument("--rate", type=int, default=250)
    args = p.parse_args(argv)

    try:
        if args.cmd == "simulate":
            return _cmd_simulate(args)
        if args.cmd == "monitor":
            return _run_bridge(Config.load(), stream=False, profile_name=args.profile)
        if args.cmd == "send":
            cfg = Config.load()
            cfg.esp_host, cfg.udp_port, cfg.rate_hz = args.host, args.port, args.rate
            return _run_bridge(cfg, stream=True, profile_name=args.profile)
        return _cmd_gui(args)
    except ConfigError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 2
    except ProfileError as exc:
        print(f"Erro de perfil: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
