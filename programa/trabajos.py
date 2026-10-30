"""Cola de trabajos en segundo plano: la web encarga imágenes y sigue respondiendo.

Cada trabajo es una imagen (generar, regenerar, corregir o prueba). Un «lote» es
la tanda de un episodio que apruebas en la página de prompts: lleva la cuenta
de hechas y fallos, y se puede parar.
"""

from __future__ import annotations

import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .archivos import ahora
from .gemini import ErrorFatal

MAX_FALLOS_SEGUIDOS = 5


@dataclass
class Lote:
    total: int = 0
    hechas: int = 0
    fallos: int = 0
    seguidos: int = 0
    inicio: float = field(default_factory=time.monotonic)
    fecha: str = field(default_factory=ahora)
    parado: bool = False
    parada: str | None = None
    terminado: bool = False

    def como_dict(self) -> dict:
        transcurrido = time.monotonic() - self.inicio
        ritmo = transcurrido / self.hechas if self.hechas else None
        faltan = max(0, self.total - self.hechas - self.fallos)
        return {
            "total": self.total, "hechas": self.hechas, "fallos": self.fallos, "faltan": faltan,
            "parado": self.parado, "parada": self.parada, "terminado": self.terminado, "fecha": self.fecha,
            "segundos": round(transcurrido), "restante_s": round(ritmo * faltan) if ritmo and faltan else None,
        }


class Gestor:
    def __init__(self, paralelo: int = 2, aviso=print, registrar=None):
        self.aviso = aviso
        self.registrar = registrar  # registrar(grupo, id, error): anota el fallo en el log del episodio
        self._cerrojo = threading.RLock()
        self._paralelo = 0
        self._ejecutor: ThreadPoolExecutor | None = None
        self.trabajos: dict[tuple[str, str], dict] = {}
        self.errores: dict[tuple[str, str], dict] = {}
        self.lotes: dict[str, Lote] = {}
        self.ajustar(paralelo)

    def ajustar(self, paralelo: int) -> None:
        with self._cerrojo:
            if paralelo != self._paralelo:
                viejo = self._ejecutor
                self._ejecutor = ThreadPoolExecutor(max_workers=max(1, paralelo), thread_name_prefix="imagen")
                self._paralelo = paralelo
                if viejo is not None:
                    viejo.shutdown(wait=False)

    # -- consulta -----------------------------------------------------------
    def de(self, grupo: str) -> dict:
        with self._cerrojo:
            trabajos = {k[1]: dict(v) for k, v in self.trabajos.items() if k[0] == grupo}
            errores = {k[1]: dict(v) for k, v in self.errores.items() if k[0] == grupo}
            lote = self.lotes.get(grupo)
            return {"trabajos": trabajos, "errores": errores, "lote": lote.como_dict() if lote else None}

    def ocupado(self, grupo: str, id_: str) -> bool:
        with self._cerrojo:
            return (grupo, id_) in self.trabajos

    def activos(self) -> dict[str, int]:
        with self._cerrojo:
            cuenta: dict[str, int] = {}
            for grupo, _ in self.trabajos:
                cuenta[grupo] = cuenta.get(grupo, 0) + 1
            return cuenta

    # -- encargar -----------------------------------------------------------
    def encargar(self, grupo: str, id_: str, accion: str, funcion, *, lote: bool = False) -> bool:
        """Encola funcion() para (grupo, id_). Devuelve False si ya estaba en marcha."""
        clave = (grupo, id_)
        with self._cerrojo:
            if clave in self.trabajos:
                return False
            self.trabajos[clave] = {"accion": accion, "estado": "cola", "desde": ahora(), "lote": lote}
            self.errores.pop(clave, None)
            self._ejecutor.submit(self._correr, clave, funcion, lote)
        return True

    def lanzar_lote(self, grupo: str, encargos: list[tuple[str, str, object]]) -> int:
        """encargos = [(id, accion, funcion)]. Devuelve cuántos se han encolado."""
        with self._cerrojo:
            anterior = self.lotes.get(grupo)
            if anterior and not anterior.terminado and not anterior.parado:
                lote = anterior
            else:
                lote = Lote()
                self.lotes[grupo] = lote
            n = 0
            for id_, accion, funcion in encargos:
                if self.encargar(grupo, id_, accion, funcion, lote=True):
                    n += 1
            lote.total += n
            if n == 0 and lote.total == 0:
                lote.terminado = True
            return n

    def parar(self, grupo: str) -> int:
        """Quita de la cola lo que no ha empezado. Lo que está en marcha termina."""
        with self._cerrojo:
            lote = self.lotes.get(grupo)
            if lote:
                lote.parado = True
            quitados = 0
            for clave in [k for k, v in self.trabajos.items() if k[0] == grupo and v["estado"] == "cola" and v["lote"]]:
                self.trabajos.pop(clave)
                quitados += 1
            self._revisar_fin(grupo)
            return quitados

    def olvidar_error(self, grupo: str, id_: str) -> None:
        with self._cerrojo:
            self.errores.pop((grupo, id_), None)

    def olvidar_grupo(self, grupo: str) -> None:
        """Un episodio borrado: fuera sus errores y su lote, por si otro vuelve a usar el nombre."""
        with self._cerrojo:
            self.lotes.pop(grupo, None)
            for clave in [k for k in self.errores if k[0] == grupo]:
                self.errores.pop(clave)

    # -- ejecución ----------------------------------------------------------
    def _revisar_fin(self, grupo: str) -> None:
        lote = self.lotes.get(grupo)
        if lote and not lote.terminado:
            pendientes = any(k[0] == grupo and v["lote"] for k, v in self.trabajos.items())
            if not pendientes:
                lote.terminado = True

    def _correr(self, clave, funcion, de_lote: bool):
        grupo, id_ = clave
        with self._cerrojo:
            trabajo = self.trabajos.get(clave)
            if trabajo is None:  # parado antes de empezar
                return
            trabajo["estado"] = "generando"
            trabajo["empezo"] = ahora()
        error = None
        fatal = False
        try:
            funcion()
        except ErrorFatal as exc:
            error, fatal = str(exc), True
        except Exception as exc:  # noqa: BLE001
            error = str(exc) or type(exc).__name__
            if not isinstance(exc, (ValueError, KeyError, FileNotFoundError)):
                traceback.print_exc()
        with self._cerrojo:
            self.trabajos.pop(clave, None)
            lote = self.lotes.get(grupo) if de_lote else None
            if error is None:
                if lote:
                    lote.hechas += 1
                    lote.seguidos = 0
                self.aviso(f"{grupo} {id_}: hecha")
            else:
                self.errores[clave] = {"error": error, "fecha": ahora(), "fatal": fatal}
                self.aviso(f"{grupo} {id_}: FALLA: {error[:200]}")
                if self.registrar:
                    try:
                        self.registrar(grupo, id_, error)
                    except Exception:  # noqa: BLE001
                        pass
                if lote:
                    lote.fallos += 1
                    lote.seguidos += 1
                if fatal or (lote and lote.seguidos >= MAX_FALLOS_SEGUIDOS):
                    motivo = error if fatal else f"{lote.seguidos} fallos seguidos: paro para no seguir gastando intentos."
                    if lote:
                        lote.parada = motivo
                    for k in [k for k, v in self.trabajos.items() if k[0] == grupo and v["estado"] == "cola"]:
                        self.trabajos.pop(k)
                    if lote:
                        lote.parado = True
            self._revisar_fin(grupo)
