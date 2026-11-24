"""Quitar el fondo plano de una imagen (para piezas de biblioteca y motion).

Gemini no da transparencia. Como el estilo del canal usa un fondo de un solo
color y un contorno negro grueso, basta con «rellenar» el fondo desde los
bordes y volverlo transparente: lo que queda dentro del contorno no se toca.
Si alguna pieza sale mal, rembg es la alternativa (ver LEEME).
"""

from __future__ import annotations

import io
from collections import Counter
from pathlib import Path

from .archivos import escribir_seguro

MARCA = (1, 254, 3)


def _cerca(a, b, tolerancia):
    return max(abs(x - y) for x, y in zip(a, b)) <= tolerancia


def _rellenar_huecos(rgb, fondo, tolerancia: int, area_minima: int) -> None:
    """Pinta de MARCA los trozos del color del fondo que no tocan el borde, si miden al menos area_minima píxeles."""
    from PIL import Image, ImageChops, ImageDraw

    ancho, alto = rgb.size
    prueba_color = (2, 253, 4)
    for y in range(2, alto - 2, 6):
        for x in range(2, ancho - 2, 6):
            color = rgb.getpixel((x, y))
            if color == MARCA or not _cerca(color, fondo, tolerancia):
                continue
            copia = rgb.copy()
            ImageDraw.floodfill(copia, (x, y), prueba_color, thresh=tolerancia)
            dif = ImageChops.difference(copia, Image.new("RGB", copia.size, prueba_color)).convert("L")
            area = dif.point(lambda v: 255 if v == 0 else 0).histogram()[255]
            if area >= area_minima:
                ImageDraw.floodfill(rgb, (x, y), MARCA, thresh=tolerancia)


def quitar_fondo(origen: Path, destino: Path | None = None, tolerancia: int = 40, huecos: bool = False) -> Path:
    """Con huecos=True (0.16.1), también los trozos de fondo encerrados (entre el brazo y el cuerpo, entre las piernas)
    si son más grandes que un ojo: quedaban de color crema en el recorte."""
    from PIL import Image, ImageChops, ImageDraw

    destino = destino or origen.with_name(f"{origen.stem}_sinfondo.png")
    with Image.open(origen) as im:
        rgba = im.convert("RGBA")
    rgb = rgba.convert("RGB")
    ancho, alto = rgb.size
    paso = max(8, min(ancho, alto) // 40)
    borde = (
        [(x, 0) for x in range(0, ancho, paso)]
        + [(x, alto - 1) for x in range(0, ancho, paso)]
        + [(0, y) for y in range(0, alto, paso)]
        + [(ancho - 1, y) for y in range(0, alto, paso)]
    )
    fondo = Counter(rgb.getpixel(p) for p in borde).most_common(1)[0][0]
    for punto in borde:
        color = rgb.getpixel(punto)
        if color != MARCA and _cerca(color, fondo, tolerancia):
            ImageDraw.floodfill(rgb, punto, MARCA, thresh=tolerancia)
    if huecos:
        _rellenar_huecos(rgb, fondo, tolerancia, max(400, ancho * alto // 1500))
    r, g, b = ImageChops.difference(rgb, Image.new("RGB", rgb.size, MARCA)).split()
    diferencia = ImageChops.lighter(ImageChops.lighter(r, g), b)
    mascara = diferencia.point(lambda v: 0 if v == 0 else 255)
    alfa = ImageChops.multiply(rgba.getchannel("A"), mascara)
    rgba.putalpha(alfa)
    buffer = io.BytesIO()
    rgba.save(buffer, format="PNG")
    escribir_seguro(destino, buffer.getvalue())
    return destino
