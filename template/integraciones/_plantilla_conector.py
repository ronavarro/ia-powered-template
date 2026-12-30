"""Plantilla para un conector nuevo (Jira, SharePoint, DocuSign, Google Drive, una API interna...).

Copiar como integraciones/<nombre>.py. Agregar o ampliar un conector es un cambio de NIVEL 3:
revisión técnica del mantenedor y autorización del dueño del sistema o de los datos.

Reglas:
- Credenciales SOLO desde variables de entorno del host de ejecución. Nunca en el repo.
- Declarar el riesgo de cada acción con honestidad:
    lectura   no cambia nada en el sistema de destino
    escritura crea o modifica (en modo prueba se simula)
    sensible  efecto difícil de revertir o sobre terceros: dinero, firmas, envíos externos,
              datos personales. Exige una aprobación humana previa en la misma ejecución.
- Devolver siempre un dict serializable (queda en la traza). No devolver secretos.
- Errores esperables: levantar ConectorError con un mensaje que entienda el referente.
- Timeouts explícitos en toda llamada de red.
- Escribir pruebas con el sistema simulado (sin red) en tests/.
"""
from __future__ import annotations

import os

from aip.conectores import Accion, Conector, ConectorError


def _credenciales():
    url, token = os.environ.get("MISISTEMA_URL"), os.environ.get("MISISTEMA_TOKEN")
    if not url or not token:
        raise ConectorError("Faltan MISISTEMA_URL / MISISTEMA_TOKEN en el entorno de ejecución")
    return url, token


def consultar(identificador: str, _proyecto=None, _unidad=None) -> dict:
    url, token = _credenciales()
    raise ConectorError("Implementar la consulta")  # p. ej. urllib.request con timeout=30


def registrar(identificador: str, texto: str, _proyecto=None, _unidad=None) -> dict:
    url, token = _credenciales()
    raise ConectorError("Implementar el registro")


CONECTOR = Conector(
    "misistema",
    descripcion="Describir el sistema y para qué lo usa el workflow",
    acciones={
        "consultar": Accion(consultar, riesgo="lectura"),
        "registrar": Accion(registrar, riesgo="escritura"),
    },
)
