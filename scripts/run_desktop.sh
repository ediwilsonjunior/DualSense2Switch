#!/usr/bin/env bash
# Inicia o app desktop do DualSense2Switch no Linux (testado em Mint/Ubuntu/Debian).
# Uso: ./scripts/run_desktop.sh [gui|simulate|monitor|send ...]   (sem argumentos abre a interface gráfica)
# Variáveis: PYTHON (padrão python3), DS2S_VENV (padrão .venv), DS2S_SKIP_INSTALL=1 (não instala dependências).
# Não usa sudo: quando algo do sistema falta, o script só mostra o comando que você deve executar.
set -euo pipefail

cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
VENV="${DS2S_VENV:-.venv}"

say() { printf '[run_desktop] %s\n' "$*"; }
die() { printf '[run_desktop] ERRO: %s\n' "$*" >&2; exit 1; }

# 1. Python >= 3.10
command -v "$PYTHON" >/dev/null 2>&1 || die "Python não encontrado. Instale com: sudo apt install python3 python3-venv"
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
  || die "É necessário Python 3.10 ou superior (encontrado: $("$PYTHON" -V 2>&1))."

# 2. Ambiente virtual
if [ ! -x "$VENV/bin/python" ]; then
  say "Criando ambiente virtual em $VENV ..."
  "$PYTHON" -m venv "$VENV" 2>/dev/null \
    || die "Falha ao criar o ambiente virtual. No Mint/Ubuntu: sudo apt install python3-venv"
fi
VPY="$VENV/bin/python"

# 3. Dependências (só reinstala quando pyproject.toml mudou)
STAMP="$VENV/.ds2s-installed"
if [ "${DS2S_SKIP_INSTALL:-0}" != "1" ] && { [ ! -f "$STAMP" ] || [ pyproject.toml -nt "$STAMP" ]; }; then
  say "Instalando dependências (PySide6, evdev) ..."
  "$VPY" -m pip install --quiet --upgrade pip || say "aviso: não foi possível atualizar o pip (seguindo)."
  "$VPY" -m pip install --quiet -e ".[gui]" \
    || die "Falha ao instalar as dependências. Verifique a internet; se o erro for ao compilar o evdev: sudo apt install build-essential python3-dev"
  touch "$STAMP"
fi

# 4. PySide6 e evdev disponíveis? (só para a interface gráfica e captura)
CMD="${1:-gui}"
if [ "$CMD" = "gui" ] || [ "$CMD" = "monitor" ] || [ "$CMD" = "send" ]; then
  "$VPY" -c 'import evdev' 2>/dev/null \
    || die "Pacote 'evdev' indisponível no ambiente virtual. Rode sem DS2S_SKIP_INSTALL ou: $VPY -m pip install evdev"
fi
if [ "$CMD" = "gui" ]; then
  "$VPY" -c 'import PySide6.QtWidgets' 2>/tmp/ds2s_qt_err.$$ \
    || { cat /tmp/ds2s_qt_err.$$ >&2; rm -f /tmp/ds2s_qt_err.$$
         die "PySide6 não carregou. Se o erro citar 'xcb' ou 'libxcb-cursor': sudo apt install libxcb-cursor0 libxkbcommon-x11-0"; }
  rm -f /tmp/ds2s_qt_err.$$
fi

# 5. Permissão para ler /dev/input (grupo 'input'); só avisa, não altera o sistema
if [ "$CMD" != "simulate" ] && ! id -nG | tr ' ' '\n' | grep -qx input; then
  say "AVISO: seu usuário não está no grupo 'input'; o DualSense pode não ser lido."
  say "       Rode: sudo usermod -aG input \$USER   e reinicie a sessão (veja README)."
fi

# 6. Iniciar
say "Iniciando ..."
exec "$VPY" -m dualsense2switch "$@"
