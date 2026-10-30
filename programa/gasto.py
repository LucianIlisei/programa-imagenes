"""Lo gastado en la API de Gemini, sumando lo que costó cada imagen guardada.

Cada imagen que genera el programa (episodios, Laboratorio y Estudio) se guarda con su
.json, que trae los tokens que devolvió Google: con ellos y la tarifa de precios.py sale
lo que costó. Es una estimación muy cercana a la factura, pero la factura de verdad es la
de Google (AI Studio → Uso y facturación), que va en dólares y llega con retraso.
No cuenta las peticiones que fallaron sin devolver imagen.
"""

from __future__ import annotations

import threading
from datetime import date, datetime
from pathlib import Path

from .archivos import EXTENSIONES_IMAGEN, leer_json
from .config import Config
from .episodios import CARPETA_PAPELERA
from .precios import DESCUENTO_LOTES, coste_de

_cache: dict[Path, tuple[float, dict]] = {}
_cerrojo = threading.Lock()


def _registros(cfg: Config):
    """(grupo, ruta del .json) de cada imagen generada. Lo del Laboratorio de un episodio
    cuenta en ese episodio; «laboratorio» es el de antes de la 0.7, común a toda la web."""
    raiz = cfg.carpeta_episodios
    if raiz.exists():
        for carpeta in sorted(p for p in raiz.iterdir() if p.is_dir()):
            for sub in ("imagenes", "laboratorio"):
                if (carpeta / sub).is_dir():
                    for j in (carpeta / sub).glob("*.json"):
                        yield carpeta.name, j
        # Lo que costó un episodio borrado sigue gastado: cuenta aparte, en «borrados».
        papelera = raiz / CARPETA_PAPELERA
        if papelera.is_dir():
            for carpeta in sorted(p for p in papelera.iterdir() if p.is_dir()):
                for sub in ("imagenes", "laboratorio"):
                    if (carpeta / sub).is_dir():
                        for j in (carpeta / sub).glob("*.json"):
                            yield "borrados", j
    for grupo, carpeta in (("laboratorio", cfg.carpeta_pruebas), ("estudio", cfg.carpeta_estudio)):
        if carpeta.is_dir():
            for j in carpeta.glob("*.json"):
                yield grupo, j


def _dato(grupo: str, ruta: Path) -> dict | None:
    try:
        mtime = ruta.stat().st_mtime
    except OSError:
        return None
    with _cerrojo:
        guardado = _cache.get(ruta)
        if guardado and guardado[0] == mtime:
            return guardado[1]
    meta = leer_json(ruta)
    if not meta or not any(ruta.with_suffix(ext).exists() for ext in EXTENSIONES_IMAGEN):
        return None
    if meta.get("origen", "").startswith("laboratorio:"):
        return None  # copia de una prueba del Laboratorio: ya se contó allí
    if meta.get("tipo") == "subida":
        return None  # imagen que subiste tú: no ha pasado por Gemini
    fecha = str(meta.get("fecha") or "")[:10] or datetime.fromtimestamp(mtime).date().isoformat()
    dato = {"grupo": grupo, "usd": coste_de(meta), "fecha": fecha,
            "tamano": (meta.get("formato_respuesta") or {}).get("image_size", ""), "por_lotes": bool(meta.get("por_lotes"))}
    with _cerrojo:
        _cache[ruta] = (mtime, dato)
    return dato


def resumen(cfg: Config) -> dict:
    hoy = date.today().isoformat()
    mes = hoy[:7]
    total = dia = este_mes = 0.0
    imagenes = 0
    por_grupo: dict[str, dict] = {}
    por_mes: dict[str, float] = {}
    por_tamano: dict[str, list[float]] = {}
    for grupo, ruta in _registros(cfg):
        d = _dato(grupo, ruta)
        if d is None:
            continue
        imagenes += 1
        total += d["usd"]
        if d["fecha"] == hoy:
            dia += d["usd"]
        if d["fecha"][:7] == mes:
            este_mes += d["usd"]
        g = por_grupo.setdefault(grupo, {"usd": 0.0, "imagenes": 0})
        g["usd"] += d["usd"]
        g["imagenes"] += 1
        por_mes[d["fecha"][:7]] = por_mes.get(d["fecha"][:7], 0.0) + d["usd"]
        if d["tamano"]:
            por_tamano.setdefault(d["tamano"], []).append(d["usd"])
    return {
        "total_usd": round(total, 4), "hoy_usd": round(dia, 4), "mes_usd": round(este_mes, 4), "imagenes": imagenes,
        "por_grupo": {k: {"usd": round(v["usd"], 4), "imagenes": v["imagenes"]} for k, v in sorted(por_grupo.items())},
        "por_mes": {k: round(v, 4) for k, v in sorted(por_mes.items(), reverse=True)},
        "media_por_tamano": {k: round(sum(v) / len(v), 4) for k, v in por_tamano.items()},
    }


def de_episodio(cfg: Config, nombre: str) -> float:
    """Lo gastado en un episodio: sus imágenes y su Laboratorio."""
    carpeta = cfg.carpeta_episodios / nombre
    total = 0.0
    for sub in ("imagenes", "laboratorio"):
        if (carpeta / sub).is_dir():
            total += sum(d["usd"] for j in (carpeta / sub).glob("*.json") if (d := _dato(nombre, j)))
    return round(total, 4)


def hay_por_lotes(cfg: Config) -> bool:
    """Si ya ha llegado alguna imagen por lotes (en cualquier episodio)."""
    return any((d := _dato(g, r)) and d["por_lotes"] for g, r in _registros(cfg))


def media_por_imagen(cfg: Config, tamano: str, minimo: int = 3) -> float | None:
    """Lo que ha costado de verdad, de media, una imagen de ese tamaño (si hay bastantes), a precio
    normal: las que se hicieron por lotes cuentan como si no llevaran el descuento."""
    costes = [d["usd"] / (DESCUENTO_LOTES if d["por_lotes"] else 1)
              for g, r in _registros(cfg) if (d := _dato(g, r)) and d["tamano"] == tamano]
    return sum(costes) / len(costes) if len(costes) >= minimo else None
