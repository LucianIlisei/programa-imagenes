"""Precios en euros.

Google publica los precios de la API en dólares. El programa los guarda así
(coste_estimado_usd en cada .json) y la web los enseña en euros con el tipo de
cambio de referencia del Banco Central Europeo, que se consulta una vez al día
(gratis, sin clave). Si no hay conexión, se usa el último guardado en cambio.json.

Ajuste con el saldo: Google no cobra exactamente al cambio del BCE (con un saldo en euros
descuenta casi la misma cifra que la tarifa en dólares), y además cobra lo que el programa
no ve (peticiones fallidas, impuestos). Si el creador escribe en Ajustes lo que Google dice
que lleva gastado, se guarda la proporción en ajuste-gasto.json y se usa en todos los precios.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from .config import Config

URL_BCE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
# Último valor comprobado a mano (BCE, 22/10/2026): 1 € = 1,1205 US$.
POR_DEFECTO = {"usd_por_eur": 1.1205, "fecha": "2026-10-22", "fuente": "BCE (valor de partida)"}
SIMBOLOS = {"EUR": "€", "USD": "US$"}

_RE_FECHA = re.compile(r"""time\s*=\s*['"](\d{4}-\d{2}-\d{2})['"]""")
_RE_USD = re.compile(r"""currency\s*=\s*['"]USD['"]\s+rate\s*=\s*['"]([0-9.]+)['"]""")
_cerrojo = threading.Lock()
_actualizando = False
_fallo: dict[str, float] = {}  # carpeta -> hora del último intento fallido (sin conexión)
ESPERA_TRAS_FALLO_S = 3600


@dataclass
class Cambio:
    usd_por_eur: float
    fecha: str
    fuente: str


def ruta_cambio(cfg: Config) -> Path:
    return cfg.raiz / "cambio.json"


def cargar(cfg: Config) -> Cambio:
    try:
        d = json.loads(ruta_cambio(cfg).read_text(encoding="utf-8"))
        valor = float(d["usd_por_eur"])
        if 0.5 < valor < 2.5:
            return Cambio(valor, str(d.get("fecha", "")), str(d.get("fuente", "BCE")))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return Cambio(**POR_DEFECTO)


def leer_xml_bce(texto: str) -> Cambio:
    fecha = _RE_FECHA.search(texto)
    usd = _RE_USD.search(texto)
    if not fecha or not usd:
        raise ValueError("El archivo del BCE no trae el cambio del dólar.")
    valor = float(usd.group(1))
    if not 0.5 < valor < 2.5:
        raise ValueError(f"Cambio raro del BCE: {valor}")
    return Cambio(valor, fecha.group(1), "BCE")


def actualizar(cfg: Config, abrir=None, tiempo_max_s: int = 8) -> Cambio:
    """Descarga el cambio del día del BCE y lo guarda en cambio.json."""
    abrir = abrir or (lambda url: urllib.request.urlopen(url, timeout=tiempo_max_s).read().decode("utf-8", "replace"))
    cambio = leer_xml_bce(abrir(URL_BCE))
    datos = asdict(cambio)
    # El BCE publica el cambio del día laborable anterior (y nada en fin de semana): lo que
    # dice si ya se ha consultado hoy es el día de la consulta, no la fecha del cambio.
    datos["consultado"] = date.today().isoformat()
    tmp = ruta_cambio(cfg).with_name("cambio.json.tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(ruta_cambio(cfg))
    return cambio


def actualizar_si_toca(cfg: Config, aviso=print, abrir=None) -> None:
    """En segundo plano y una sola vez al día: si hoy aún no se ha consultado, lo renueva.
    Sin conexión no se insiste: se vuelve a probar al cabo de una hora."""
    global _actualizando
    hoy = date.today().isoformat()
    if ya_consultado(cfg, hoy):
        return
    clave = str(cfg.raiz)
    with _cerrojo:
        if _actualizando or time.time() - _fallo.get(clave, 0) < ESPERA_TRAS_FALLO_S:
            return
        _actualizando = True

    def hacer():
        global _actualizando
        try:
            c = actualizar(cfg, abrir=abrir)
            _fallo.pop(clave, None)
            aviso(f"  cambio del BCE del {c.fecha}: 1 € = {c.usd_por_eur} US$")
        except Exception as exc:  # noqa: BLE001 — sin conexión se usa el último guardado
            _fallo[clave] = time.time()
            aviso(f"  no he podido consultar el cambio del BCE ({exc}); uso el último guardado y lo intento dentro de una hora")
        finally:
            with _cerrojo:
                _actualizando = False

    threading.Thread(target=hacer, daemon=True).start()


def ya_consultado(cfg: Config, hoy: str) -> bool:
    try:
        d = json.loads(ruta_cambio(cfg).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return d.get("consultado") == hoy or d.get("fecha") == hoy


def ruta_ajuste(cfg: Config) -> Path:
    return cfg.raiz / "ajuste-gasto.json"


def cargar_ajuste(cfg: Config) -> dict | None:
    """El ajuste con el saldo de Google, si hay uno válido."""
    try:
        d = json.loads(ruta_ajuste(cfg).read_text(encoding="utf-8"))
        factor = float(d["factor"])
        if d.get("moneda") in SIMBOLOS and 0.3 < factor < 3:
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def ajustar_con_saldo(cfg: Config, gastado: float, calculado_usd: float, moneda: str) -> dict:
    """Guarda la proporción entre lo que dice Google y lo que ha contado el programa."""
    if moneda not in SIMBOLOS:
        raise ValueError("Moneda desconocida.")
    if calculado_usd <= 0:
        raise ValueError("Aún no hay imágenes contadas con las que comparar.")
    if gastado <= 0:
        raise ValueError("Escribe lo que Google dice que llevas gastado (por ejemplo 16,98).")
    factor = gastado / calculado_usd
    if not 0.3 < factor < 3:
        raise ValueError(f"Sale una proporción muy rara ({factor:.2f}). Revisa la cifra: el programa ha contado "
                         f"{calculado_usd:.2f} US$ de tarifa.")
    datos = {"moneda": moneda, "factor": round(factor, 6), "gastado": round(gastado, 2),
             "calculado_usd": round(calculado_usd, 4), "fecha": date.today().isoformat()}
    ruta_ajuste(cfg).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return datos


def quitar_ajuste(cfg: Config) -> None:
    try:
        ruta_ajuste(cfg).unlink()
    except FileNotFoundError:
        pass


def _fecha_es(iso: str) -> str:
    try:
        return date.fromisoformat(iso).strftime("%d/%m/%Y")
    except ValueError:
        return iso


def para_la_web(cfg: Config) -> dict:
    """Lo que necesita la web para enseñar los precios."""
    c = cargar(cfg)
    codigo = cfg.moneda if cfg.moneda in SIMBOLOS else "EUR"
    fecha = _fecha_es(c.fecha)
    texto = f"1 € = {str(c.usd_por_eur).replace('.', ',')} US$ ({c.fuente}, {fecha})"
    por_usd = round(1 / c.usd_por_eur, 6) if codigo == "EUR" else 1.0
    ajuste = cargar_ajuste(cfg)
    if ajuste and ajuste["moneda"] == codigo:
        por_usd = float(ajuste["factor"])
        texto = (f"ajustado con tu saldo de Google del {_fecha_es(ajuste.get('fecha', ''))}: "
                 f"1 US$ de tarifa = {por_usd:.3f}".replace(".", ",") + f" {SIMBOLOS[codigo]} en tu factura")
    return {
        "codigo": codigo,
        "simbolo": SIMBOLOS[codigo],
        "por_usd": por_usd,
        "usd_por_eur": c.usd_por_eur,
        "texto": texto,
        "ajuste": ajuste if ajuste and ajuste["moneda"] == codigo else None,
    }


def en_euros(usd: float | None, cfg: Config) -> float | None:
    if usd is None:
        return None
    return usd / cargar(cfg).usd_por_eur
