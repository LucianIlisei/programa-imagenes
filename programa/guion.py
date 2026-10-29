"""Guion del episodio, plano a plano (opcional): guion-epNN.csv en la carpeta del episodio.

Formato: plano,id,tipo,imagen,audio,seg

Una fila por plano del guion, en su orden: las ilustraciones llevan su id del CSV de
escenas y el resto (motion, foto real, artículo) va sin id. Solo sirve para leer la
historia seguida al revisar: nunca va al prompt ni cambia lo que se genera.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

COLUMNAS_GUION = ["plano", "id", "tipo", "imagen", "audio", "seg"]
PREFIJO = "guion"


class ErrorGuion(Exception):
    pass


@dataclass
class Plano:
    plano: int
    id: str
    tipo: str
    imagen: str
    audio: str
    seg: str

    @property
    def es_ilustracion(self) -> bool:
        return bool(self.id)


def es_archivo_de_guion(ruta: Path) -> bool:
    return ruta.name.lower().startswith(PREFIJO) and ruta.suffix.lower() == ".csv"


def buscar_guion(carpeta: Path) -> Path | None:
    guiones = sorted(p for p in carpeta.glob("*.csv") if p.is_file() and es_archivo_de_guion(p))
    return guiones[-1] if guiones else None


def _texto(datos: bytes) -> str:
    for codificacion in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise ErrorGuion("No puedo leer el guion: codificación desconocida.")


def leer_guion_texto(texto: str, nombre: str = "guion") -> list[Plano]:
    primera = texto.splitlines()[0] if texto.strip() else ""
    separador = ";" if primera.count(";") > primera.count(",") else ","
    filas = list(csv.reader(io.StringIO(texto), delimiter=separador))
    if not filas:
        raise ErrorGuion(f"{nombre} está vacío.")
    cabecera = [c.strip().lower() for c in filas[0]]
    while cabecera and not cabecera[-1]:
        cabecera.pop()
    if cabecera != COLUMNAS_GUION:
        raise ErrorGuion(f"La cabecera de {nombre} tiene que ser: {','.join(COLUMNAS_GUION)} (encontrada: {','.join(cabecera)})")
    planos = []
    for n, cruda in enumerate(filas[1:], start=2):
        if not any(c.strip() for c in cruda):
            continue
        c = [x.strip() for x in (cruda + [""] * 6)[:6]]
        if not c[0].isdigit():
            raise ErrorGuion(f"{nombre}, línea {n}: el número de plano «{c[0]}» no es un número")
        ident = "" if c[1] in ("", "—", "-") else c[1].upper()
        planos.append(Plano(int(c[0]), ident, c[2], c[3], c[4], c[5]))
    return planos


def leer_guion(ruta: Path) -> list[Plano]:
    return leer_guion_texto(_texto(ruta.read_bytes()), ruta.name)


def avisos_del_guion(planos: list[Plano], ids_ilustraciones: list[str]) -> list[str]:
    """Compara el guion con el CSV de escenas: mismas ilustraciones y en el mismo orden."""
    avisos = []
    del_guion = [p.id for p in planos if p.es_ilustracion]
    sobran = [i for i in del_guion if i not in ids_ilustraciones]
    faltan = [i for i in ids_ilustraciones if i not in del_guion]
    if sobran:
        avisos.append(f"guion: {', '.join(sobran[:6])}{'…' if len(sobran) > 6 else ''} no están en el CSV de escenas")
    if faltan:
        avisos.append(f"guion: no trae {', '.join(faltan[:6])}{'…' if len(faltan) > 6 else ''}, que sí están en el CSV de escenas")
    if not sobran and not faltan and del_guion != ids_ilustraciones:
        avisos.append("guion: las ilustraciones van en otro orden que en el CSV de escenas")
    numeros = [p.plano for p in planos]
    if numeros != sorted(numeros) or len(set(numeros)) != len(numeros):
        avisos.append("guion: los números de plano no van en orden o se repiten")
    return avisos


_RE_QUIEN = re.compile(r"^\s*(NARRATOR|GUS)\s*:\s*", re.IGNORECASE)


def separar_audio(audio: str) -> tuple[str, str]:
    """«NARRATOR: The air is so dry» → («NARRATOR», «The air is so dry»)."""
    m = _RE_QUIEN.match(audio or "")
    if not m:
        return "", (audio or "").strip()
    return m.group(1).upper(), audio[m.end():].strip()
