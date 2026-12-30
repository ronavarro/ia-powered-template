"""aip — runtime liviano de workflows del Motor 2 - Dagma AI Powered.

El proceso se define en archivos versionados (workflow/workflow.yaml, reglas/, prompts/,
plantillas/, contexto/) y este paquete lo valida, lo ejecuta, lo evalúa y deja la traza de cada
ejecución. No depende de un orquestador: la misma definición puede trasladarse después a otra
herramienta.
"""

__version__ = "0.1.0"
