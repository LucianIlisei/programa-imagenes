"""Diagnóstico: comprueba que el programa carga y que la clave funciona.

Lo lanza diagnostico.bat y escribe el resultado en diagnostico.txt.
La comprobación de la clave es gratuita (solo pregunta si el modelo existe)
y la clave no se escribe en ningún sitio.
"""

import importlib
import platform
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
salida = []


def apuntar(*partes):
    salida.append(" ".join(str(p) for p in partes))


apuntar("Python:", sys.version)
apuntar("Ejecutable:", sys.executable)
apuntar("Sistema:", platform.platform())
apuntar("")
for modulo in ("PIL", "PIL.Image", "programa.galeria", "programa.gemini"):
    try:
        m = importlib.import_module(modulo)
        apuntar("OK     ", modulo, getattr(m, "__version__", ""))
    except BaseException:  # noqa: BLE001
        apuntar("FALLA  ", modulo)
        apuntar(traceback.format_exc())
apuntar("")
try:
    from programa.config import cargar_config, cargar_env, clave_actual
    from programa.gemini import crear_cliente

    cargar_env()
    cfg = cargar_config()
    if not clave_actual():
        apuntar("Clave: no hay ninguna guardada (ponla en Ajustes).")
    else:
        datos = crear_cliente(30).modelo(cfg.modelo)
        apuntar("Clave y conexión: OK · modelo:", datos.get("displayName") or datos.get("name"))
except BaseException as exc:  # noqa: BLE001
    apuntar("FALLA la comprobación de la clave:", f"{type(exc).__name__}: {exc}")

texto = "\n".join(salida)
(RAIZ / "diagnostico.txt").write_text(texto, encoding="utf-8")
print(texto)
