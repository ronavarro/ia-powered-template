"""Traza de ejecución: un archivo JSONL por ejecución, más el estado para reanudar.

Cada evento queda con fecha UTC. La traza permite reconstruir qué versión, contexto, modelo,
datos y aprobaciones produjeron cada resultado. Los documentos privados no se copian: se
registran referencias y valores de entrada declarados.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path


def ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def nuevo_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


class Traza:
    def __init__(self, directorio: Path):
        self.dir = directorio
        self.dir.mkdir(parents=True, exist_ok=True)
        self.archivo = self.dir / "traza.jsonl"

    def evento(self, nombre: str, /, **datos):
        with self.archivo.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": ahora(), "evento": nombre, **datos}, ensure_ascii=False, default=str) + "\n")

    def guardar_estado(self, estado: dict):
        tmp = self.dir / "estado.json.tmp"
        tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        tmp.replace(self.dir / "estado.json")

    @staticmethod
    def leer_estado(directorio: Path) -> dict:
        return json.loads((directorio / "estado.json").read_text(encoding="utf-8"))

    @staticmethod
    def leer_eventos(directorio: Path) -> list[dict]:
        f = directorio / "traza.jsonl"
        if not f.exists():
            return []
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
