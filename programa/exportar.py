"""Exportar las imágenes aprobadas para el montaje."""

from __future__ import annotations

import csv
import io
import shutil
from pathlib import Path

from .archivos import EXTENSIONES_IMAGEN, ahora, escribir_seguro, sin_fondo_de
from .episodios import Episodio

TAMANO_PLACA_POR_DEFECTO = (2752, 1536)


class FaltanAprobaciones(ValueError):
    def __init__(self, faltan: list[str]):
        self.faltan = faltan
        super().__init__(f"Faltan por aprobar {len(faltan)} imágenes: {', '.join(faltan[:12])}{'…' if len(faltan) > 12 else ''}")


def _tamano(ruta: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image

        with Image.open(ruta) as im:
            return im.size
    except Exception:
        return None


def placa_de_color(destino: Path, color_hex: str, tamano: tuple[int, int]) -> Path:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", tamano, color_hex).save(buffer, format="PNG")
    escribir_seguro(destino, buffer.getvalue())
    return destino


def faltan_por_aprobar(ep: Episodio) -> list[str]:
    estado = ep.leer_estado()
    return [f.id for f in ep.filas if f.es_generable and ep.aprobada(f.id, estado) is None]


def exportar(ep: Episodio) -> dict:
    """Solo exporta cuando todas las escenas que se generan están aprobadas."""
    faltan = faltan_por_aprobar(ep)
    if faltan:
        raise FaltanAprobaciones(faltan)
    estado = ep.leer_estado()
    carpeta = ep.exportadas
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.iterdir():  # la carpeta es solo de salida: se rehace entera
        if viejo.is_file() and (viejo.suffix.lower() in EXTENSIONES_IMAGEN or viejo.name == "lista-montaje.csv"):
            viejo.unlink()

    archivo_de: dict[str, str] = {}
    tamano = None
    sin_fondo = 0

    def copiar(id_destino: str, origen: Path) -> str:
        destino = carpeta / f"{id_destino}{origen.suffix.lower()}"
        shutil.copyfile(origen, destino)
        return destino.name

    recortar = False
    if getattr(ep, "es_ejercicios", False):  # 0.16.1: el estilo pide el PNG sin fondo de cada imagen
        try:
            from .canal_ejercicios import cargar_estilo
            recortar = cargar_estilo(ep.carpeta).recortar
        except Exception:  # noqa: BLE001 — sin estilo legible, se exporta como siempre
            recortar = False
    for fila in ep.filas:
        if not fila.es_generable or fila.es_referencia:  # entornos y elementos son referencias, no planos
            continue
        p = ep.aprobada(fila.id, estado)
        archivo_de[fila.id] = copiar(fila.id, p)
        tamano = tamano or _tamano(p)
        transparente = sin_fondo_de(p)
        if recortar:
            from .fondo import quitar_fondo
            quitar_fondo(p, carpeta / f"{fila.id}_sinfondo.png", huecos=True)
            sin_fondo += 1
        elif transparente.exists():
            shutil.copyfile(transparente, carpeta / f"{fila.id}_sinfondo.png")
            sin_fondo += 1

    placas = 0
    for fila in ep.filas:
        if fila.repite:
            p = ep.aprobada(fila.repite, estado)
            if p is not None:
                archivo_de[fila.id] = copiar(fila.id, p)
        elif fila.modo == "solo_texto":
            destino = placa_de_color(carpeta / f"{fila.id}.png", fila.fondo_hex, tamano or TAMANO_PLACA_POR_DEFECTO)
            archivo_de[fila.id] = destino.name
            placas += 1

    texto = io.StringIO()
    escritor = csv.writer(texto, delimiter=";", lineterminator="\r\n")
    audio = {pl.id: pl.audio for pl in ep.guion if pl.es_ilustracion}
    escritor.writerow(["orden", "id", "seccion", "modo", "seg", "archivo", "en_edicion", "audio"])
    for n, fila in enumerate((f for f in ep.filas if not f.es_referencia), start=1):
        escritor.writerow([n, fila.id, fila.seccion, fila.modo, fila.seg, archivo_de.get(fila.id, "—"), fila.en_edicion, audio.get(fila.id, "")])
    lista = carpeta / "lista-montaje.csv"
    escribir_seguro(lista, texto.getvalue().encode("utf-8-sig"))
    resumen = {
        "fecha": ahora(),
        "imagenes": len(archivo_de) - placas,
        "placas": placas,
        "sin_fondo": sin_fondo,
    }
    with ep.cambiar_estado() as e:
        e["exportado"] = resumen
    return {**resumen, "carpeta": str(carpeta), "lista": str(lista)}
