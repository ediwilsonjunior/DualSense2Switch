"""Caminhos de configuração (XDG) e escrita atômica. Nada é gravado dentro do repositório."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def config_dir() -> Path:
    """`$XDG_CONFIG_HOME/dualsense2switch` (padrão `~/.config/dualsense2switch`)."""
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".config"
    return root / "dualsense2switch"


def atomic_write_text(path: Path, text: str) -> None:
    """Escreve em arquivo temporário no mesmo diretório e troca com os.replace (sem arquivo pela metade)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
