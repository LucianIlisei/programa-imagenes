"""Lectura del CSV de escenas (contrato con el chat de Guiones).

Formato: id,seccion,modo,fondo_hex,seg,escena_en,en_edicion[,entorno[,elementos]]

Las columnas «entorno» y «elementos» son opcionales. Las filas de modo «entorno»
describen un lugar que se repite en el episodio y las de modo «elemento», un objeto,
una ropa de Gus o un personaje secundario que se repite. Se generan primero y las
escenas que los citan (en «entorno», o en «elementos» separados por «|») se hacen con
su imagen aprobada adjunta.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

COLUMNAS = ["id", "seccion", "modo", "fondo_hex", "seg", "escena_en", "en_edicion"]
COLUMNA_ENTORNO = "entorno"
COLUMNA_ELEMENTOS = "elementos"
MODO_ENTORNO = "entorno"
MODO_ELEMENTO = "elemento"
# Plano de escala de un entorno: no va en el CSV, lo añade el programa (ver episodios.py).
MODO_PLANO_ESCALA = "plano_escala"
MODOS_REFERENCIA = {MODO_ENTORNO, MODO_ELEMENTO, MODO_PLANO_ESCALA}  # se generan primero y no se exportan
MODOS_EJERCICIOS = {"ejercicio", "personaje"}  # canales de ejercicios con ComfyUI (0.10)
MODOS_GENERABLES = {"escena", "primer_plano", "objeto", "fondo", MODO_ENTORNO, MODO_ELEMENTO} | MODOS_EJERCICIOS
MODOS_CON_ENTORNO = {"escena", "fondo", "objeto"}  # en el resto, la columna «entorno» no se usa
MODOS_BIBLIOTECA = {"hoja_expresiones", "hoja_fernando"}
MODOS_SIN_GENERAR = {"solo_texto"}

_RE_ID = re.compile(r"\b[A-Z]{1,4}\d{0,3}-\d{3}\b")
_RE_HEX = re.compile(r"^#?[0-9A-Fa-f]{6}$")
_RE_SEPARA = re.compile(r"[|,;\s]+")
# Cabeceras válidas: las 7 columnas del contrato y, detrás, las opcionales en este orden.
CABECERAS = [
    COLUMNAS,
    COLUMNAS + [COLUMNA_ENTORNO],
    COLUMNAS + [COLUMNA_ENTORNO, COLUMNA_ELEMENTOS],
    COLUMNAS + [COLUMNA_ELEMENTOS],
]
# Canales de ejercicios (0.10): columnas opcionales más, detrás de las anteriores y en cualquier orden.
COLUMNAS_EJERCICIOS = ["vista", "ejercicio", "fase", "zona_roja", "posicion", "fondo"]


def cabecera_valida(cabecera: list[str]) -> bool:
    for base in CABECERAS:
        if cabecera[: len(base)] == base:
            resto = cabecera[len(base):]
            if all(c in COLUMNAS_EJERCICIOS for c in resto) and len(set(resto)) == len(resto):
                return True
    return False


class ErrorCSV(Exception):
    pass


@dataclass
class Fila:
    id: str
    seccion: str
    modo: str
    fondo_hex: str
    seg: str
    escena_en: str
    en_edicion: str
    entorno: str = ""
    linea: int = 0
    elementos: list[str] = field(default_factory=list)
    plano_escala: str = ""  # el plano de escala de su entorno, si esta escena lo lleva adjunto
    # canales de ejercicios (0.10): vista del personaje, ejercicio de Free Exercise DB y su fase, músculo en rojo
    vista: str = ""
    ejercicio: str = ""
    fase: str = ""
    zona_roja: str = ""
    posicion: str = ""
    fondo: str = ""  # 0.14.0: el fondo de la escena (vacío = el del estilo; «crema»; o un sitio escrito en inglés)

    @property
    def es_entorno(self) -> bool:
        return self.modo == MODO_ENTORNO

    @property
    def es_plano_escala(self) -> bool:
        return self.modo == MODO_PLANO_ESCALA

    @property
    def es_elemento(self) -> bool:
        return self.modo == MODO_ELEMENTO

    @property
    def es_referencia(self) -> bool:
        """Entornos y elementos del episodio: se generan primero y no se exportan."""
        return self.modo in MODOS_REFERENCIA

    @property
    def es_generable(self) -> bool:
        return self.modo in MODOS_GENERABLES or self.modo in MODOS_BIBLIOTECA or self.es_plano_escala

    @property
    def repite(self) -> str | None:
        if self.modo.startswith("repetir:"):
            return self.modo.split(":", 1)[1].strip()
        return None

    @property
    def depende_de(self) -> str | None:
        """Escena que es una corrección de otra (p. ej. «same shot as E01-060»)."""
        if not self.es_generable:
            return None
        m = _RE_ID.search(self.escena_en)
        if m and m.group(0) != self.id:
            return m.group(0)
        return None


def _leer_texto(ruta: Path) -> str:
    datos = ruta.read_bytes()
    for codificacion in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise ErrorCSV(f"No puedo leer {ruta.name}: codificación desconocida.")


def _delimitador(primera_linea: str) -> str:
    # Excel en español guarda los CSV con «;».
    return ";" if primera_linea.count(";") > primera_linea.count(",") else ","


def leer_escenas(ruta: Path, modos_extra: set[str] | None = None) -> tuple[list[Fila], list[str]]:
    """Devuelve (filas, avisos). Lanza ErrorCSV si el archivo no cumple el contrato."""
    if not ruta.exists():
        raise ErrorCSV(f"No encuentro el archivo de escenas: {ruta}")
    texto = _leer_texto(ruta)
    primera = texto.splitlines()[0] if texto.strip() else ""
    lector = csv.reader(io.StringIO(texto), delimiter=_delimitador(primera))
    filas_crudas = list(lector)
    if not filas_crudas:
        raise ErrorCSV(f"{ruta.name} está vacío.")
    cabecera = [c.strip().lower() for c in filas_crudas[0]]
    while cabecera and not cabecera[-1]:  # Excel a veces añade columnas vacías
        cabecera.pop()
    if not cabecera_valida(cabecera):
        raise ErrorCSV(
            f"La cabecera de {ruta.name} no es la del contrato.\n"
            f"  Esperada: {','.join(COLUMNAS)} (y, si se usan, ,{COLUMNA_ENTORNO},{COLUMNA_ELEMENTOS}; en los canales de "
            f"ejercicios, además, {','.join(COLUMNAS_EJERCICIOS)})\n"
            f"  Encontrada: {','.join(cabecera)}"
        )
    columnas = cabecera
    modos_validos = MODOS_GENERABLES | MODOS_SIN_GENERAR | (modos_extra or set())
    filas: list[Fila] = []
    errores: list[str] = []
    avisos: list[str] = []
    vistos: set[str] = set()
    for n, cruda in enumerate(filas_crudas[1:], start=2):
        if not any(c.strip() for c in cruda):
            continue
        cruda = (cruda + [""] * len(columnas))[: len(columnas)]
        valores = dict(zip(columnas, (c.strip() for c in cruda)))
        citados = [x.upper() for x in _RE_SEPARA.split(valores.pop(COLUMNA_ELEMENTOS, "")) if x]
        valores["entorno"] = valores.get("entorno", "")
        fila = Fila(linea=n, **valores)
        fila.elementos = list(dict.fromkeys(citados))  # sin repetidos, en su orden
        if not fila.id:
            errores.append(f"línea {n}: falta el id")
            continue
        if fila.id in vistos:
            errores.append(f"línea {n}: el id {fila.id} está repetido")
        vistos.add(fila.id)
        if fila.fondo_hex and _RE_HEX.match(fila.fondo_hex):
            fila.fondo_hex = "#" + fila.fondo_hex.lstrip("#").upper()
        elif fila.modo != "solo_texto" or fila.fondo_hex:
            errores.append(f"{fila.id}: fondo_hex «{fila.fondo_hex}» no es un color #RRGGBB")
        if fila.es_plano_escala:
            errores.append(f"{fila.id}: el modo {MODO_PLANO_ESCALA} no va en el CSV: lo añade el programa")
        if fila.repite is None and fila.modo not in modos_validos:
            avisos.append(f"{fila.id}: modo «{fila.modo}» desconocido; no se genera")
        if fila.es_generable and fila.modo not in MODOS_BIBLIOTECA and not fila.escena_en:
            errores.append(f"{fila.id}: falta escena_en")
        if fila.entorno and (fila.es_entorno or fila.modo not in MODOS_CON_ENTORNO):
            avisos.append(f"{fila.id}: la columna entorno solo se usa en escenas, objetos y fondos; aquí se ignora")
            fila.entorno = ""
        if fila.elementos and (fila.es_referencia or not fila.es_generable or fila.modo in MODOS_BIBLIOTECA):
            avisos.append(f"{fila.id}: la columna elementos solo se usa en las filas que se generan "
                          "(no en entornos, elementos, solo_texto ni repetir); aquí se ignora")
            fila.elementos = []
        filas.append(fila)
    ids = {f.id for f in filas}
    entornos = {f.id for f in filas if f.es_entorno}
    elementos = {f.id for f in filas if f.es_elemento}
    citados: set[str] = set()
    for fila in filas:
        if fila.entorno and fila.entorno in ids and fila.entorno not in entornos:
            errores.append(f"{fila.id}: el entorno {fila.entorno} no es una fila de modo entorno")
        for el in fila.elementos:
            citados.add(el)
            if el not in ids:
                errores.append(f"{fila.id}: el elemento {el} no está en el CSV (falta su fila de modo elemento)")
            elif el not in elementos:
                errores.append(f"{fila.id}: {el} no es una fila de modo elemento")
    for el in sorted(elementos - citados):
        avisos.append(f"{el}: ninguna escena lo cita en la columna elementos")
    for fila in filas:
        if fila.repite and fila.repite not in ids:
            errores.append(f"{fila.id}: repite {fila.repite}, que no está en la lista")
        dep = fila.depende_de
        if dep and dep not in ids:
            avisos.append(f"{fila.id}: menciona {dep}, que no está en la lista; se genera como escena normal")
    if errores:
        raise ErrorCSV(f"{ruta.name} tiene errores:\n  - " + "\n  - ".join(errores))
    return filas, avisos


def filtrar(filas: list[Fila], solo: str | None) -> list[Fila]:
    """--solo E01-002,E01-010:E01-015"""
    if not solo:
        return filas
    orden = [f.id for f in filas]
    elegidos: set[str] = set()
    for trozo in solo.split(","):
        trozo = trozo.strip().upper()
        if not trozo:
            continue
        if ":" in trozo:
            a, b = (x.strip() for x in trozo.split(":", 1))
            if a not in orden or b not in orden:
                raise ErrorCSV(f"El rango {trozo} tiene ids que no están en la lista")
            i, j = sorted((orden.index(a), orden.index(b)))
            elegidos.update(orden[i : j + 1])
        else:
            if trozo not in orden:
                raise ErrorCSV(f"El id {trozo} no está en la lista")
            elegidos.add(trozo)
    return [f for f in filas if f.id in elegidos]
