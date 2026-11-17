"""Free Exercise DB (yuhonas, dominio público, Unlicense): de aquí sale la pose de cada escena.

La lista (unos 873 ejercicios) y cada foto que se usa se guardan en «ejercicios/», en la raíz del
programa: es la misma base para todos los canales. Cada ejercicio trae dos fotos: 0 = posición
inicial y 1 = posición final. Solo se baja de internet lo que falta.
"""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

from .archivos import escribir_seguro

URL_LISTA = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
URL_FOTOS = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"
_RE_ID = re.compile(r"^[A-Za-z0-9_\-().,']{1,120}$")


def _bajar(url: str, tiempo_s: float = 60) -> bytes:
    pet = urllib.request.Request(url, headers={"User-Agent": "imagenes-lucian"})
    with urllib.request.urlopen(pet, timeout=tiempo_s) as r:
        return r.read()


class ErrorEjercicios(Exception):
    pass


class BaseEjercicios:
    def __init__(self, carpeta: Path, bajar=_bajar):
        self.carpeta = Path(carpeta)
        self._bajar = bajar
        self._lista: list[dict] | None = None

    @property
    def ruta_lista(self) -> Path:
        return self.carpeta / "exercises.json"

    def lista(self) -> list[dict]:
        if self._lista is None:
            if not self.ruta_lista.is_file():
                try:
                    datos = self._bajar(URL_LISTA)
                    json.loads(datos.decode("utf-8"))  # que sea JSON antes de guardarlo
                except Exception as exc:  # noqa: BLE001
                    raise ErrorEjercicios(f"No puedo descargar la lista de Free Exercise DB ({exc}). ¿Hay internet?") from exc
                escribir_seguro(self.ruta_lista, datos)
            self._lista = json.loads(self.ruta_lista.read_text(encoding="utf-8"))
        return self._lista

    def hay_lista(self) -> bool:
        return self._lista is not None or self.ruta_lista.is_file()

    def ejercicio(self, id_: str) -> dict | None:
        id_ = (id_ or "").strip()
        for e in self.lista():
            if e.get("id") == id_:
                return e
        low = id_.lower()
        return next((e for e in self.lista() if str(e.get("id", "")).lower() == low), None)

    def buscar(self, texto: str, maximo: int = 30) -> list[dict]:
        """Por nombre o id (sin distinguir mayúsculas). Devuelve lo justo para elegir."""
        palabras = [p for p in re.split(r"\s+", (texto or "").lower()) if p]
        salida = []
        for e in self.lista():
            nombre = f"{e.get('name', '')} {e.get('id', '')}".lower()
            if all(p in nombre for p in palabras):
                salida.append({k: e.get(k) for k in ("id", "name", "equipment", "primaryMuscles", "secondaryMuscles", "category")})
                if len(salida) >= maximo:
                    break
        return salida

    def foto(self, id_: str, fase: int) -> Path:
        """La foto de la fase (0 inicio, 1 final), bajándola si no está guardada."""
        e = self.ejercicio(id_)
        if e is None:
            raise ErrorEjercicios(f"El ejercicio «{id_}» no está en Free Exercise DB (mira el id exacto).")
        imagenes = e.get("images") or []
        fase = int(fase)
        if not 0 <= fase < len(imagenes):
            raise ErrorEjercicios(f"{e['id']} no tiene foto de la fase {fase} (tiene {len(imagenes)}).")
        if not _RE_ID.match(e["id"]):
            raise ErrorEjercicios(f"Id de ejercicio raro: {e['id']}")
        ruta = self.carpeta / "fotos" / f"{e['id']}_{fase}.jpg"
        if not ruta.is_file():
            try:
                datos = self._bajar(URL_FOTOS + imagenes[fase])
            except Exception as exc:  # noqa: BLE001
                raise ErrorEjercicios(f"No puedo descargar la foto de {e['id']} ({exc}).") from exc
            escribir_seguro(ruta, datos)
        return ruta
