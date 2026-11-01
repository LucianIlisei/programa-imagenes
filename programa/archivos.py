"""Nombres de archivo, escritura segura y registros JSON."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from pathlib import Path

EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg", ".webp")
_RE_VARIANTE = re.compile(r"^(?P<id>.+?)_v(?P<v>\d+)(?:_c(?P<c>\d+))?$")

cerrojo_log = threading.RLock()
_hilo = threading.local()


@contextmanager
def foto():
    """Mientras dura, este hilo mira cada archivo una sola vez: una página con 200 escenas
    preguntaría miles de veces por los mismos. Solo sirve para leer lo que se enseña en una
    petición; los demás hilos no se ven afectados y, si este hilo escribe algo, se olvida todo."""
    if getattr(_hilo, "foto", None) is not None:  # ya estaba dentro de otra
        yield
        return
    _hilo.foto = _foto_vacia()
    try:
        yield
    finally:
        _hilo.foto = None


def con_foto(funcion):
    """Decorador: toda la función trabaja dentro de una foto()."""
    @wraps(funcion)
    def envuelta(*args, **kwargs):
        with foto():
            return funcion(*args, **kwargs)
    return envuelta


def _foto_vacia() -> dict:
    return {"existe": {}, "json": {}, "carpetas": {}}


def existe(ruta: Path) -> bool:
    """Como ruta.exists(), pero dentro de una foto() solo lo pregunta una vez."""
    f = getattr(_hilo, "foto", None)
    if f is None:
        return ruta.exists()
    clave = str(ruta)
    if clave not in f["existe"]:
        f["existe"][clave] = ruta.exists()
    return f["existe"][clave]


def ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def escribir_seguro(ruta: Path, datos: bytes) -> None:
    """Escribe en .tmp y renombra: un corte a medias nunca deja un archivo «hecho»."""
    if getattr(_hilo, "foto", None) is not None:
        _hilo.foto = _foto_vacia()  # lo que se recordaba puede haber dejado de valer
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_bytes(datos)
    os.replace(tmp, ruta)


def escribir_json(ruta: Path, datos: dict) -> None:
    escribir_seguro(ruta, json.dumps(datos, ensure_ascii=False, indent=2).encode("utf-8"))


def leer_json(ruta: Path) -> dict:
    f = getattr(_hilo, "foto", None)
    if f is None:
        return _leer_json(ruta)
    clave = str(ruta)
    if clave not in f["json"]:
        f["json"][clave] = _leer_json(ruta)
    return f["json"][clave]


def _leer_json(ruta: Path) -> dict:
    # En Windows, leer un archivo justo cuando escribir_seguro lo sustituye da «acceso denegado»
    # durante un instante: se reintenta un poco antes de dar el error.
    for intento in range(8):
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
        except PermissionError:
            if intento == 7:
                raise
            time.sleep(0.02 * (intento + 1))
    return {}


def analizar_nombre(nombre: str) -> tuple[str, int, int] | None:
    """«E01-023_v1_c2.png» -> ("E01-023", 1, 2)"""
    m = _RE_VARIANTE.match(Path(nombre).stem)
    if not m:
        return None
    return m.group("id"), int(m.group("v")), int(m.group("c") or 0)


def imagen_existente(carpeta: Path, stem: str) -> Path | None:
    for ext in EXTENSIONES_IMAGEN:
        p = carpeta / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def _versiones_por_id(carpeta: Path, patron: str) -> dict[str, list[Path]]:
    """Las imágenes de la carpeta que cumplen el patrón, por escena y en orden de creación."""
    if not carpeta.exists():
        return {}
    por_id: dict[str, list[tuple]] = {}
    for p in carpeta.glob(patron):
        if p.suffix.lower() not in EXTENSIONES_IMAGEN or p.stem.endswith("_sinfondo"):
            continue
        info = analizar_nombre(p.name)
        if info:
            fecha = leer_json(registro_de(p)).get("fecha") or ""
            por_id.setdefault(info[0], []).append((fecha, info[1], info[2], p))
    return {id_: [p for *_, p in sorted(v, key=lambda t: (t[0] or "~", t[1], t[2]))] for id_, v in por_id.items()}


def versiones_de(carpeta: Path, id_: str) -> list[Path]:
    """Todas las imágenes de una escena (v1, v1_c1, v2…), en orden de creación."""
    f = getattr(_hilo, "foto", None)
    if f is None:
        return _versiones_por_id(carpeta, f"{id_}_v*").get(id_, [])
    clave = str(carpeta)
    if clave not in f["carpetas"]:  # dentro de una foto, la carpeta se recorre una sola vez
        f["carpetas"][clave] = _versiones_por_id(carpeta, "*_v*")
    return list(f["carpetas"][clave].get(id_, []))


def siguiente_variante(carpeta: Path, id_: str) -> int:
    nums = [analizar_nombre(p.name)[1] for p in versiones_de(carpeta, id_)]
    return max(nums, default=0) + 1


def siguiente_correccion(carpeta: Path, base: Path) -> str:
    id_, v, _ = analizar_nombre(base.name)
    cs = [analizar_nombre(p.name)[2] for p in versiones_de(carpeta, id_) if analizar_nombre(p.name)[1] == v]
    return f"{id_}_v{v}_c{max(cs, default=0) + 1}"


def registro_de(imagen: Path) -> Path:
    return imagen.with_suffix(".json")


def sin_fondo_de(imagen: Path) -> Path:
    return imagen.with_name(f"{imagen.stem}_sinfondo.png")


def registrar_error(carpeta: Path, texto: str) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    with cerrojo_log, open(carpeta / "errores.log", "a", encoding="utf-8") as f:
        f.write(f"{ahora()}  {texto}\n")
