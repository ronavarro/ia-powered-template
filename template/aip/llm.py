"""Proveedores de modelo.

- anthropic: Messages API por HTTPS, sin dependencias. Modelo y precios desde aip.config.
- simulado: devuelve respuestas fijas por paso. Lo usan las pruebas y las evaluaciones sin
  modelo real (rápidas, gratis y deterministas).
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass


class LLMError(RuntimeError):
    pass


@dataclass
class Respuesta:
    texto: str
    tokens_entrada: int = 0
    tokens_salida: int = 0
    modelo: str = ""


class Simulado:
    nombre = "simulado"

    def __init__(self, respuestas: dict | None = None):
        self.respuestas = respuestas or {}

    def completar(self, paso_id: str, sistema: str, usuario: str, max_tokens: int) -> Respuesta:
        if paso_id not in self.respuestas:
            raise LLMError(f"El modo simulado no tiene respuesta para el paso «{paso_id}». "
                           "Agregala en respuestas_ia del caso de evaluación.")
        r = self.respuestas[paso_id]
        texto = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
        return Respuesta(texto, len(sistema + usuario) // 4, len(texto) // 4, "simulado")


class Anthropic:
    nombre = "anthropic"
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, modelo: str, api_key: str | None = None, timeout: int = 120):
        if not modelo:
            raise LLMError("Falta AIP_MODELO en aip.config (o variable de entorno).")
        self.modelo = modelo
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise LLMError("Falta ANTHROPIC_API_KEY en el entorno. Nunca se guarda en el repositorio.")
        self.timeout = timeout

    def completar(self, paso_id: str, sistema: str, usuario: str, max_tokens: int) -> Respuesta:
        body = json.dumps({
            "model": self.modelo, "max_tokens": max_tokens, "system": sistema,
            "messages": [{"role": "user", "content": usuario}],
        }).encode()
        req = urllib.request.Request(self.URL, data=body, method="POST", headers={
            "content-type": "application/json", "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise LLMError(f"API {e.code}: {e.read().decode(errors='ignore')[:500]}") from None
        except urllib.error.URLError as e:
            raise LLMError(f"No se pudo conectar con la API: {e.reason}") from None
        texto = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        u = data.get("usage", {})
        return Respuesta(texto, u.get("input_tokens", 0), u.get("output_tokens", 0), data.get("model", self.modelo))


def extraer_json(texto: str):
    """Extrae el primer objeto JSON de la respuesta (tolera bloques ```json)."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", texto, re.S)
    candidato = m.group(1) if m else texto[texto.find("{"): texto.rfind("}") + 1]
    if not candidato:
        raise LLMError("La respuesta no contiene un objeto JSON")
    try:
        return json.loads(candidato)
    except json.JSONDecodeError as e:
        raise LLMError(f"JSON inválido en la respuesta: {e.msg}") from None


def crear(proveedor: str, cfg: dict, respuestas: dict | None = None):
    if proveedor == "simulado":
        return Simulado(respuestas)
    if proveedor == "anthropic":
        return Anthropic(cfg.get("AIP_MODELO", ""))
    raise LLMError(f"Proveedor desconocido: {proveedor}")


def costo_usd(cfg: dict, tokens_in: int, tokens_out: int, proveedor: str) -> float:
    if proveedor == "simulado":
        return 0.0
    try:
        pin = float(cfg.get("AIP_PRECIO_ENTRADA_USD_MTOK") or 0)
        pout = float(cfg.get("AIP_PRECIO_SALIDA_USD_MTOK") or 0)
    except ValueError:
        pin = pout = 0.0
    return round((tokens_in * pin + tokens_out * pout) / 1_000_000, 6)
