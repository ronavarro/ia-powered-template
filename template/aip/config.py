"""Lectura de aip.config (formato KEY="valor" compatible con shell) y rutas del proyecto."""
from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

_LINE = re.compile(r"^\s*([A-Z][A-Z0-9_]*)=(.*)$")


def parse_shell_config(text: str) -> dict:
    """Parsea asignaciones simples KEY=valor (con comillas simples o dobles). Ignora comentarios."""
    out = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2).strip()
        try:
            parts = shlex.split(value, comments=True, posix=True)
            out[key] = parts[0] if parts else ""
        except ValueError:
            out[key] = value.strip("'\"")
    return out


@dataclass
class Proyecto:
    raiz: Path
    cfg: dict = field(default_factory=dict)

    @classmethod
    def cargar(cls, raiz: str | Path | None = None) -> "Proyecto":
        root = Path(raiz or os.environ.get("AIP_RAIZ") or _buscar_raiz(Path.cwd())).resolve()
        cfg_path = root / "aip.config"
        cfg = parse_shell_config(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
        # Variables de entorno AIP_* pisan el archivo (útil en el host de ejecución y en CI).
        for k, v in os.environ.items():
            if k.startswith("AIP_"):
                cfg[k] = v
        return cls(root, cfg)

    def get(self, key: str, default: str = "") -> str:
        return self.cfg.get(key, default)

    def ruta(self, *partes: str) -> Path:
        return self.raiz.joinpath(*partes)

    @property
    def dir_ejecuciones(self) -> Path:
        return self.ruta(self.get("AIP_DIR_EJECUCIONES", "ejecuciones"))

    @property
    def archivo_pausa(self) -> Path:
        return self.ruta(self.get("AIP_ARCHIVO_PAUSA", "operacion/PAUSADO"))


def _buscar_raiz(desde: Path) -> Path:
    for d in [desde, *desde.parents]:
        if (d / "aip.config").exists() or (d / "workflow" / "workflow.yaml").exists():
            return d
    return desde
