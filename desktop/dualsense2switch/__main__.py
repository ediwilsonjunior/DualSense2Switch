"""CLI: gui (padrão) | simulate | monitor | send."""
from __future__ import annotations

import argparse
import sys
import time

from .config import Config, ConfigError


def _cmd_simulate(args: argparse.Namespace) -> int:
    from .simulator import run_cli

    run_cli(args.port, args.timeout_ms)
    return 0


def _run_bridge(cfg: Config, stream: bool) -> int:
    from .app import Bridge
    from .simulator import format_state  # noqa: F401  (mantém formato único de saída)

    bridge = Bridge(cfg)
    bridge.start_capture()
    try:
        if stream:
            bridge.start_stream()
        print("Ctrl+C para sair.")
        while True:
            s = bridge.snapshot()
            names = ",".join(s.state.pressed_names()) or "-"
            dev = s.device_name or "DualSense NÃO encontrado"
            print(
                f"{dev} | L=({s.state.lx},{s.state.ly}) R=({s.state.rx},{s.state.ry}) "
                f"L2={s.state.l2} R2={s.state.r2} | {names}"
                + (f" | UDP {s.measured_hz:.0f} Hz enviados={s.sent} erros={s.errors}" if stream else "")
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
    sub.add_parser("monitor", help="mostra o DualSense no terminal, sem enviar")
    t = sub.add_parser("send", help="envia ao ESP32-S3 (ou ao simulador) sem GUI")
    t.add_argument("--host", required=True)
    t.add_argument("--port", type=int, default=4210)
    t.add_argument("--rate", type=int, default=250)
    args = p.parse_args(argv)

    try:
        if args.cmd == "simulate":
            return _cmd_simulate(args)
        if args.cmd == "monitor":
            return _run_bridge(Config.load(), stream=False)
        if args.cmd == "send":
            cfg = Config.load()
            cfg.esp_host, cfg.udp_port, cfg.rate_hz = args.host, args.port, args.rate
            return _run_bridge(cfg, stream=True)
        return _cmd_gui(args)
    except ConfigError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
