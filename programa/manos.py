"""Pasada de manos (desde la 0.10.3): rehace la mano que sujeta el material, mirando una mano bien dibujada.

El 17/11/2026 se vio que FLUX.2 klein 4B dibuja mal las manos con mancuernas a tamaño de imagen entera (la
mano es un trozo de unos 40 px): agarra el disco en vez del mango, la mancuerna sale con tres cabezas o la
mano desaparece dentro de la pesa. Pedírselo con más texto no lo arregla. Lo que sí funciona:

1. DWPose (el mismo paso que pinta el músculo) da el codo, la muñeca y los puntos de la mano.
2. Se recorta un cuadrado alrededor de cada mano (2,4 veces el antebrazo) y se agranda a 768 px.
3. La «mano de la biblioteca» del canal (biblioteca-poses/<canal>/manos/<material>.png: un primer plano
   aprobado, con el antebrazo entrando recto desde abajo) se gira, se escala y se mueve para que su
   antebrazo caiga encima del de la imagen, y se le pone el azul del personaje. Es la «image 2».
4. El collage («image 1»): el recorte con la mancuerna vieja tapada (con lo que hay a sus lados) y la mano y
   la mancuerna de la biblioteca encima (de la muñeca hacia fuera; el antebrazo es el del personaje).
5. FLUX lo redibuja limpio, y se vuelve a pegar solo donde ha cambiado algo, con el borde suave.

Probado con bg02 y bg04 (17/11/2026): sin la mano de la biblioteca (solo texto, o rehaciendo a medias) la mano
seguía agarrando el disco; con la de la biblioteca sin alinear, FLUX copiaba también su brazo; con el recorte
tal cual y la referencia alineada, si la mancuerna vieja era grande quedaban las dos; con la referencia
primero, FLUX tiraba los shorts. Con el collage, las 8 manos salieron bien.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from . import pintar

CARPETA = "manos"           # dentro de biblioteca-poses/<canal>/
FACTOR_CAJA = 2.4           # lado del recorte, en largos de antebrazo (con 1.7-2.0 las pesas viejas
                            # grandes se salían del cuadrado y quedaba su sombra en el borde)
LADO_MIN = 96               # px: con menos, la mano no se ve
LADO_PX = 768               # a qué tamaño se rehace el recorte (con 1024 tarda 24 s por mano; con 768, 16)
UMBRAL_CAMBIO = 14          # diferencia de color (0-255) para pegar un píxel rehecho (con 24-40 quedaba el
                            # halo claro de la mancuerna vieja: 17/11/2026)
CONFIANZA_MIN = 0.3

# «d» = mano derecha del personaje (en una vista frontal sale a la izquierda de la imagen)
LADOS = {"d": ("codo_d", "muneca_d", "hand_right_keypoints_2d"),
         "i": ("codo_i", "muneca_i", "hand_left_keypoints_2d")}

# «image 1» es el collage (la mancuerna vieja tapada y la de la biblioteca encima): solo hay que dejarlo limpio.
# Probado el 17/11/2026 en bg02 y bg04 (4 imágenes, 8 manos): las 8 con el puño en el mango y una pesa a cada lado.
PROMPT_POR_DEFECTO = (
    "Image 1 is a close-up of a cartoon arm holding {objeto}. Redraw image 1 cleanly, keeping everything exactly "
    "where it is and at the same size: the arm, the hand, {objeto}, the clothes and the plain background. The hand "
    "and {objeto} must look like in image 2: {agarre} The outlines of the hand and {objeto} are as thick as the "
    "outlines of the arm. Keep the flat 2D vector style of image 1: {estilo} {solo} No text.")

# Lo que se dice de cada material (la clave es el «equipment» de Free Exercise DB)
MATERIALES = {
    "dumbbell": {
        "objeto": "the dumbbell",
        "agarre": ("the fist closed around the short metal handle, the handle passing straight through the fist, "
                   "and one identical black hexagonal weight on each end of the handle, one on each side of the fist."),
        "solo": "Only one hand and one dumbbell.",
    },
}


def nombre_material(equipo: str) -> str:
    """«Dumbbell» → «dumbbell»: el nombre del archivo de la mano en la biblioteca."""
    return "-".join(str(equipo or "").strip().lower().split())


# --------------------------------------------------------------------------
# Dónde están las manos
# --------------------------------------------------------------------------
def manos_de(openpose, ancho: int, alto: int) -> dict[str, list[tuple[float, float]]]:
    """Los puntos fiables de cada mano (21 por mano en DWPose), en píxeles de una imagen de ancho×alto."""
    d = json.loads(openpose) if isinstance(openpose, str) else openpose
    if isinstance(d, list):
        d = d[0] if d else {}
    gente = d.get("people") or []
    if not gente:
        return {}
    lw, lh = d.get("canvas_width") or ancho, d.get("canvas_height") or alto
    res = {}
    for lado, (_, _, clave) in LADOS.items():
        kp = gente[0].get(clave) or []
        coords = kp[0::3] + kp[1::3]
        normalizado = bool(coords) and all(0 <= v <= 1.0 for v in coords if v)
        sx, sy = (ancho, alto) if normalizado else (ancho / lw, alto / lh)
        pts = [(kp[i] * sx, kp[i + 1] * sy) for i in range(0, len(kp) - 2, 3)
               if kp[i + 2] >= CONFIANZA_MIN and (kp[i] or kp[i + 1])]
        if pts:
            res[lado] = pts
    return res


@dataclass
class Mano:
    lado: str
    codo: tuple[float, float]
    muneca: tuple[float, float]
    centro: tuple[float, float]
    caja: tuple[int, int, int]  # x, y, lado del cuadrado
    ancho_antebrazo: float | None = None


def cajas(pts: dict, manos: dict, ancho: int, alto: int, factor: float = FACTOR_CAJA) -> list[Mano]:
    """Un cuadrado por mano, centrado en la mano. Sin codo o sin muñeca, esa mano no se toca."""
    res = []
    for lado, (codo_k, muneca_k, _) in LADOS.items():
        if codo_k not in pts or muneca_k not in pts:
            continue
        e, w = pts[codo_k], pts[muneca_k]
        largo = math.dist(e, w)
        if largo < 8:
            continue
        centro = (w[0] + 0.3 * (w[0] - e[0]), w[1] + 0.3 * (w[1] - e[1]))  # si DWPose no ve la mano
        mp = manos.get(lado) or []
        if len(mp) >= 10:
            c = (sum(p[0] for p in mp) / len(mp), sum(p[1] for p in mp) / len(mp))
            if math.dist(c, w) <= 0.9 * largo:  # puntos de la mano que no tienen sentido: se ignoran
                centro = c
        s = int(round(max(LADO_MIN, factor * largo)))
        s = min(s, ancho, alto)
        x = int(round(min(max(0, centro[0] - s / 2), ancho - s)))
        y = int(round(min(max(0, centro[1] - s / 2), alto - s)))
        res.append(Mano(lado, e, w, centro, (x, y, s)))
    return res


def ancho_antebrazo(im: Image.Image, codo, muneca, t: float = 0.35) -> float | None:
    """Cuánto mide de ancho el antebrazo (la piel azul) a un `t` del camino muñeca→codo."""
    px = im.convert("RGB").load()
    w, h = im.size
    ex, ey = codo
    wx, wy = muneca
    largo = math.hypot(ex - wx, ey - wy) or 1.0
    cx, cy = wx + t * (ex - wx), wy + t * (ey - wy)
    nx, ny = -(ey - wy) / largo, (ex - wx) / largo
    paso = 0.5
    n = int(largo / paso)

    def azul(k):
        x, y = int(round(cx + k * paso * nx)), int(round(cy + k * paso * ny))
        return 0 <= x < w and 0 <= y < h and pintar._es_azul(*px[x, y][:3])

    if not azul(0):
        return None
    i = 0
    while i > -n and azul(i - 1):
        i -= 1
    j = 0
    while j < n and azul(j + 1):
        j += 1
    return (j - i + 1) * paso


# --------------------------------------------------------------------------
# La mano de la biblioteca
# --------------------------------------------------------------------------
@dataclass
class ManoBiblioteca:
    imagen: Image.Image
    muneca: tuple[float, float]
    ancho: float
    ruta: Path | None = None


def medir_mano_biblioteca(im: Image.Image) -> tuple[tuple[float, float], float]:
    """En un primer plano con el antebrazo entrando recto desde abajo: dónde está la muñeca y cuánto mide de
    ancho el antebrazo. Se sube desde el borde de abajo mientras el ancho de piel azul no cambie mucho; donde
    se ensancha de golpe empieza el puño."""
    rgb = im.convert("RGB")
    px = rgb.load()
    w, h = rgb.size
    cx = w / 2

    def tramo(y, centro, ancho_prev):
        """De dónde a dónde hay piel azul en la fila y, cerca del centro (las rayas de dentro no cortan)."""
        r = 1.6 * ancho_prev
        xs = [x for x in range(max(0, int(centro - r)), min(w, int(centro + r) + 1)) if pintar._es_azul(*px[x, y][:3])]
        return (xs[0], xs[-1]) if xs else None

    def bajo(v):
        """Un ancho «de los estrechos» (el percentil 20): aguanta alguna fila rara."""
        v = sorted(v)
        return v[len(v) // 5]

    anchos = []
    y = h - 2
    if not tramo(y, cx, w / 2):
        raise ValueError("la mano de la biblioteca no tiene el antebrazo entrando desde abajo")
    muneca = None
    while y > 0:
        t = tramo(y, cx, anchos[-1] if anchos else w / 2)
        if not t:
            break
        ancho = t[1] - t[0] + 1
        cx = (t[0] + t[1]) / 2
        if len(anchos) > 20 and ancho > 1.35 * bajo(anchos[-40:]):
            muneca = (cx, y + 1)
            break
        anchos.append(ancho)
        y -= 2
    if muneca is None or not anchos:
        raise ValueError("no encuentro dónde empieza el puño en la mano de la biblioteca")
    ancho_muneca = bajo(anchos[-40:])
    return (round(muneca[0], 1), float(muneca[1])), float(ancho_muneca)


def cargar_mano_biblioteca(ruta: Path) -> ManoBiblioteca | None:
    """La mano de la biblioteca y sus medidas (se guardan en un .json al lado la primera vez)."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return None
    im = Image.open(ruta).convert("RGB")
    meta = ruta.with_suffix(".json")
    datos = {}
    if meta.is_file():
        try:
            datos = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            datos = {}
    if datos.get("tamano") != list(im.size) or "muneca" not in datos:
        girada = False
        try:
            muneca, ancho = medir_mano_biblioteca(im)
        except ValueError:
            # el antebrazo entra desde arriba (una mano colgando): se usa girada 180°
            muneca, ancho = medir_mano_biblioteca(im.rotate(180))
            girada = True
        datos = {"tamano": list(im.size), "muneca": list(muneca), "ancho_antebrazo": ancho, "girada": girada,
                 "nota": "medido por el programa: muñeca y ancho del antebrazo (que entra desde abajo; "
                         "si «girada», la imagen se usa girada 180°)"}
        try:
            meta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
    if datos.get("girada"):
        im = im.rotate(180)
    return ManoBiblioteca(im, tuple(datos["muneca"]), float(datos["ancho_antebrazo"]), ruta)


def referencia_alineada(bib: ManoBiblioteca, mano: Mano, ancho_t: float, lado_px: int = LADO_PX,
                        fondo: tuple | None = None) -> Image.Image:
    """La mano de la biblioteca girada, escalada y movida para que su muñeca y su antebrazo caigan sobre los de
    `mano`, vista en el mismo recuadro que el recorte (y al mismo tamaño que el recorte agrandado).
    La de la biblioteca es una mano derecha: para la izquierda se usa en espejo."""
    im = bib.imagen
    mc = bib.muneca
    if mano.lado == "i":
        im = ImageOps.mirror(im)
        mc = (im.width - 1 - mc[0], mc[1])
    fondo = fondo or im.getpixel((4, 4))
    ang_t = math.atan2(mano.muneca[1] - mano.codo[1], mano.muneca[0] - mano.codo[0])
    th = ang_t - (-math.pi / 2)  # la de la biblioteca: el codo abajo, la muñeca arriba
    s = max(ancho_t, 1.0) / bib.ancho
    x0, y0, lado = mano.caja
    k = lado / lado_px
    cos, sin = math.cos(-th), math.sin(-th)
    # píxel de salida (u, v) → imagen p = (x0 + u·k, y0 + v·k) → biblioteca q = mc + R(−th)·(p − muñeca)/s
    a, b = cos * k / s, -sin * k / s
    d, e = sin * k / s, cos * k / s
    dx, dy = x0 - mano.muneca[0], y0 - mano.muneca[1]
    c = mc[0] + (cos * dx - sin * dy) / s
    f = mc[1] + (sin * dx + cos * dy) / s
    return im.transform((lado_px, lado_px), Image.AFFINE, (a, b, c, d, e, f), resample=Image.BICUBIC,
                        fillcolor=fondo)


# --------------------------------------------------------------------------
# El recorte que se le da a FLUX: la mancuerna vieja borrada y la mano de la biblioteca encima
# --------------------------------------------------------------------------
OSCURO_MAX = 70   # las pesas son casi negras (≈ 45); los shorts, gris oscuro (≈ 90-110): 17/11/2026


def mascara_material_viejo(recorte: Image.Image) -> Image.Image:
    """Las pesas viejas del recorte: lo casi negro y grueso (las líneas finas del contorno no cuentan), cerca del
    centro (la mano), un poco ampliado para llevarse su contorno y sus brillos. Blanco = borrar."""
    tam = recorte.size
    if max(tam) > 256:  # los filtros grandes de Pillow son lentos: se calcula en pequeño y se agranda
        peq = mascara_material_viejo(recorte.convert("RGB").resize((256, round(256 * tam[1] / tam[0])), Image.BILINEAR))
        return peq.resize(tam, Image.BILINEAR).point(lambda v: 255 if v >= 128 else 0)
    w, h = tam
    r, g, b = recorte.convert("RGB").split()
    oscuro = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v < OSCURO_MAX else 0)
    k = max(5, (w // 40) | 1)
    grueso = oscuro.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k))
    disco = Image.new("L", (w, h), 0)
    rad = 0.48 * min(w, h)
    ImageDraw.Draw(disco).ellipse([w / 2 - rad, h / 2 - rad, w / 2 + rad, h / 2 + rad], fill=255)
    m = ImageChops.multiply(grueso, disco)
    k2 = max(7, (w // 25) | 1)
    # cerrar huecos (el mango entre las pesas, los brillos) y llevarse el contorno
    m = m.filter(ImageFilter.MaxFilter(k2)).filter(ImageFilter.MaxFilter(k2)).filter(ImageFilter.MinFilter(k2))
    return m


def rellenar(im: Image.Image, mascara: Image.Image, salto: int = 4) -> Image.Image:
    """Tapa lo blanco de la máscara fila a fila con el color que hay a cada lado (la mitad izquierda con el de la
    izquierda y la derecha con el de la derecha). Así, si la pesa vieja tapaba un trozo de los shorts, el hueco
    queda gris por ese lado y no color fondo (17/11/2026: con el color del fondo, FLUX dejaba un mordisco en los
    shorts). El color se toma `salto` px más allá del borde (justo en el borde está el antialias del contorno, que
    dejaba rayas). La piel azul y lo negro no se estiran: en su lugar se usa el otro lado o el fondo."""
    out = im.convert("RGB").copy()
    px = out.load()
    mk = mascara.convert("L").point(lambda v: 255 if v >= 128 else 0)
    caja = mk.getbbox()
    if not caja:
        return out
    w, h = out.size
    fondo = _mediana_borde(out)

    def color(x, paso):
        """El color a `salto` px del borde, si es una zona lisa (tres muestras parecidas): una línea del contorno
        o su antialias dejaban rayas. Lo claro (el halo blanco de la pesa vieja) y lo parecido al fondo cuentan
        como fondo: si no, quedaba la silueta clara de la pesa vieja."""
        xs = [x + paso * (salto + k) for k in (0, 3, 6)]
        if not all(0 <= v < w for v in xs):
            return None
        cs = [px[v, y] for v in xs]
        if any(sum(c) >= sum(fondo) - 40 for c in cs):
            return fondo
        if max(max(abs(a[i] - b[i]) for i in range(3)) for a, b in zip(cs, cs[1:])) > 25:
            return None
        c = cs[0]
        if pintar._es_azul(*c) or max(c) < OSCURO_MAX:
            return None
        return c

    for y in range(caja[1], caja[3]):
        fila = mk.crop((0, y, w, y + 1)).tobytes()
        x = fila.find(b"\xff")
        while x >= 0:
            fin = fila.find(b"\x00", x)
            fin = w if fin < 0 else fin
            izq, der = color(x - 1, -1), color(fin, 1)
            izq, der = izq or der or fondo, der or izq or fondo
            medio = (x + fin) // 2
            for xx in range(x, fin):
                px[xx, y] = izq if xx < medio else der
            x = fila.find(b"\xff", fin)
    return out


def mascara_azul(im: Image.Image) -> Image.Image:
    """La piel azul del personaje (lo mismo que pintar._es_azul, pero con Pillow de golpe: mucho más rápido)."""
    h, s, v = im.convert("RGB").convert("HSV").split()
    m = ImageChops.multiply(h.point(lambda x: 255 if 128 <= x <= 178 else 0), s.point(lambda x: 255 if x > 76 else 0))
    return ImageChops.multiply(m, v.point(lambda x: 255 if x > 64 else 0))


def _mediana_hist(hist: list[int]) -> int | None:
    total = sum(hist)
    if not total:
        return None
    acum = 0
    for i, n in enumerate(hist):
        acum += n
        if acum * 2 >= total:
            return i
    return len(hist) - 1


def igualar_piel(ref: Image.Image, recorte: Image.Image, minimo: int = 200) -> Image.Image:
    """La piel de la mano de la biblioteca, del mismo azul que la del personaje del recorte (la mediana de cada una):
    si no, el antebrazo y la mano salían de otro tono (17/11/2026)."""
    ref, recorte = ref.convert("RGB"), recorte.convert("RGB")
    ma, mb = mascara_azul(recorte), mascara_azul(ref)
    if ma.histogram()[255] < minimo or mb.histogram()[255] < minimo:
        return ref
    delta = []
    for ca, cb in zip(recorte.split(), ref.split()):
        delta.append(_mediana_hist(ca.histogram(ma)) - _mediana_hist(cb.histogram(mb)))
    if all(d == 0 for d in delta):
        return ref
    movido = Image.merge("RGB", [c.point(lambda v, d=d: max(0, min(255, v + d))) for c, d in zip(ref.split(), delta)])
    out = ref.copy()
    out.paste(movido, (0, 0), mb)
    return out


def _semiplano(tam: tuple[int, int], muneca: tuple[float, float], direccion: tuple[float, float],
               margen: float = 0.0) -> Image.Image:
    """Blanco de la muñeca hacia la mano (y `margen` px hacia el codo), con el borde un poco suave."""
    w, h = tam
    ux, uy = direccion
    n = math.hypot(ux, uy) or 1.0
    ux, uy = ux / n, uy / n
    px_, py_ = -uy, ux  # perpendicular
    cx, cy = muneca[0] - margen * ux, muneca[1] - margen * uy
    lejos = 4 * max(w, h)
    m = Image.new("L", tam, 0)
    ImageDraw.Draw(m).polygon([
        (cx + lejos * px_, cy + lejos * py_), (cx - lejos * px_, cy - lejos * py_),
        (cx - lejos * px_ + lejos * ux, cy - lejos * py_ + lejos * uy),
        (cx + lejos * px_ + lejos * ux, cy + lejos * py_ + lejos * uy)], fill=255)
    return m.filter(ImageFilter.GaussianBlur(max(2, w // 100)))


def _primer_plano(ref: Image.Image, fondo_ref: tuple | None = None, muneca: tuple[float, float] | None = None,
                  direccion: tuple[float, float] | None = None, margen: float = 0.0) -> Image.Image:
    """Lo que no es fondo de la referencia (blanco), de la muñeca hacia la mano si se da la muñeca."""
    fr = fondo_ref or _mediana_borde(ref)
    d = ImageChops.difference(ref, Image.new("RGB", ref.size, fr))
    r, g, b = d.split()
    primer = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 30 else 0)
    if muneca and direccion:
        primer = ImageChops.multiply(primer, _semiplano(ref.size, muneca, direccion, margen))
    return primer


def collage(recorte: Image.Image, referencia: Image.Image, fondo_ref: tuple | None = None,
            muneca: tuple[float, float] | None = None, direccion: tuple[float, float] | None = None,
            margen: float = 0.0) -> Image.Image:
    """El recorte (ya agrandado, del tamaño de la referencia) con la mancuerna vieja tapada (con lo que hay a sus
    lados: fondo o ropa) y, encima, lo que no es fondo de la referencia alineada: la mano y la mancuerna nuevas.
    Con `muneca` (en píxeles del recorte) y `direccion` (del codo a la muñeca), solo se pone lo que queda de la
    muñeca hacia la mano (y `margen` px más hacia el codo): el antebrazo se queda el del personaje.
    Es la «image 1» de FLUX: así ya no tiene una mancuerna vieja que copiar."""
    rec = recorte.convert("RGB")
    ref = referencia.convert("RGB").resize(rec.size, Image.LANCZOS)
    out = rellenar(rec, mascara_material_viejo(rec))
    primer = _primer_plano(ref, fondo_ref, muneca, direccion, margen)
    primer = primer.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1))
    out.paste(ref, (0, 0), primer)
    return out


def zona_de_cambio(recorte: Image.Image, referencia: Image.Image, muneca=None, direccion=None,
                   margen: float = 0.0) -> Image.Image:
    """Dónde puede cambiar algo al volver a pegar: la mancuerna y la mano viejas y las nuevas, con un margen. Lo demás
    (los shorts, el resto del brazo) se queda como estaba aunque FLUX lo haya redibujado un poco distinto
    (17/11/2026: quedaba una mancha más oscura en los shorts)."""
    rec = recorte.convert("RGB")
    ref = referencia.convert("RGB").resize(rec.size, Image.LANCZOS)
    z = ImageChops.lighter(mascara_material_viejo(rec), _primer_plano(ref, None, muneca, direccion, margen))
    if muneca and direccion:
        # la mano vieja (piel de la muñeca hacia fuera, cerca del centro): si no, quedaban dedos sueltos; sin el
        # disco entraban también las piernas, que FLUX redibuja de otro azul (17/11/2026)
        w, h = rec.size
        disco = Image.new("L", rec.size, 0)
        rad = 0.32 * min(w, h)
        ImageDraw.Draw(disco).ellipse([w / 2 - rad, h / 2 - rad, w / 2 + rad, h / 2 + rad], fill=255)
        vieja = ImageChops.multiply(ImageChops.multiply(mascara_azul(rec), disco),
                                    _semiplano(rec.size, muneca, direccion, margen))
        z = ImageChops.lighter(z, vieja)
    peq = z.resize((256, 256), Image.BILINEAR).filter(ImageFilter.MaxFilter(9))  # ≈ 3,5 % del lado
    return peq.resize(rec.size, Image.BILINEAR)


def preparar(im: Image.Image, mano: Mano, bib: ManoBiblioteca,
             lado_px: int = LADO_PX) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Lo que se le da a FLUX para una mano: (collage = «image 1», referencia alineada = «image 2») y la zona
    donde se podrá pegar lo rehecho."""
    largo = math.dist(mano.codo, mano.muneca)
    if mano.ancho_antebrazo is None:
        mano.ancho_antebrazo = ancho_antebrazo(im, mano.codo, mano.muneca) or round(0.3 * largo, 1)
    ref = referencia_alineada(bib, mano, mano.ancho_antebrazo, lado_px=lado_px, fondo=im.getpixel((4, 4)))
    x, y, lado = mano.caja
    recorte = im.crop((x, y, x + lado, y + lado)).resize(ref.size, Image.LANCZOS)
    ref = igualar_piel(ref, recorte)
    k = ref.width / lado
    muneca = ((mano.muneca[0] - x) * k, (mano.muneca[1] - y) * k)
    direccion = (mano.muneca[0] - mano.codo[0], mano.muneca[1] - mano.codo[1])
    # el antebrazo de la biblioteca entra un poco (0,8 anchos) para tapar el hueco de la muñeca vieja
    margen = 0.8 * mano.ancho_antebrazo * k
    col = collage(recorte, ref, muneca=muneca, direccion=direccion, margen=margen)
    return col, ref, zona_de_cambio(recorte, ref, muneca=muneca, direccion=direccion, margen=margen)


# --------------------------------------------------------------------------
# Volver a pegar
# --------------------------------------------------------------------------
def _mediana_borde(im: Image.Image) -> tuple[int, int, int]:
    """El color mediano del borde del cuadrado (casi siempre es el fondo)."""
    w, h = im.size
    g = max(2, w // 16)
    px = im.load()
    pts = [px[i, j] for j in list(range(g)) + list(range(h - g, h)) for i in range(0, w, 2)]
    pts += [px[i, j] for i in list(range(g)) + list(range(w - g, w)) for j in range(g, h - g, 2)]
    return tuple(sorted(p[c] for p in pts)[len(pts) // 2] for c in range(3))


def igualar_fondo(nuevo: Image.Image, viejo: Image.Image, maximo: int = 40) -> Image.Image:
    """FLUX a veces devuelve el fondo un poco más claro o más gris: se corrige el tono de todo el recorte para que
    el fondo coincida con el de la imagen (si la diferencia es pequeña; si es grande, el borde no es fondo)."""
    mv, mn = _mediana_borde(viejo), _mediana_borde(nuevo)
    delta = [a - b for a, b in zip(mv, mn)]
    if all(d == 0 for d in delta) or any(abs(d) > maximo for d in delta):
        return nuevo
    canales = [c.point(lambda v, d=d: max(0, min(255, v + d))) for c, d in zip(nuevo.split(), delta)]
    return Image.merge("RGB", canales)


def pegar(im: Image.Image, rehecho: Image.Image, caja: tuple[int, int, int], umbral: int = UMBRAL_CAMBIO,
          zona: Image.Image | None = None) -> tuple[Image.Image, int]:
    """Pega el recorte rehecho donde estaba, pero solo los píxeles que han cambiado de verdad (un poco
    ampliados y con borde suave), dentro de `zona` si se da (zona_de_cambio), y con el borde del cuadrado
    difuminado. Devuelve la imagen y cuántos píxeles han cambiado."""
    x, y, lado = caja
    base = im.convert("RGB")
    viejo = base.crop((x, y, x + lado, y + lado))
    nuevo = igualar_fondo(rehecho.convert("RGB").resize((lado, lado), Image.LANCZOS), viejo)
    nuevo = igualar_piel(nuevo, viejo)  # a veces FLUX aclara la mano (BG04-002 de espaldas, 17/11/2026)
    dif = ImageChops.difference(viejo, nuevo)
    r, g, b = dif.split()
    dif = ImageChops.lighter(ImageChops.lighter(r, g), b)
    cambio = dif.point(lambda v: 255 if v > umbral else 0)
    n = cambio.histogram()[255]
    # se amplía lo que cambia y luego se suaviza poco: con más suavizado que ampliación, en el borde de lo
    # que cambia (el contorno de la pesa vieja) quedaba un 20 % de lo viejo y se veía su silueta
    crece = max(3, lado // 40)
    cambio = cambio.filter(ImageFilter.MaxFilter(2 * crece + 1)).filter(ImageFilter.GaussianBlur(crece / 3))
    # borde suave, salvo en los lados que tocan el borde de la imagen (ahí no hay nada con lo que fundirse)
    m = max(2, lado // 16)
    ext = 3 * m
    izq, arr = (ext if x == 0 else 0), (ext if y == 0 else 0)
    der, aba = (ext if x + lado >= base.width else 0), (ext if y + lado >= base.height else 0)
    borde = Image.new("L", (lado + izq + der, lado + arr + aba), 0)
    ImageDraw.Draw(borde).rectangle([m, m, borde.width - 1 - m, borde.height - 1 - m], fill=255)
    borde = borde.filter(ImageFilter.GaussianBlur(m / 2)).crop((izq, arr, izq + lado, arr + lado))
    mascara = ImageChops.multiply(cambio, borde)
    if zona is not None:
        mascara = ImageChops.multiply(mascara, zona.convert("L").resize((lado, lado), Image.BILINEAR))
    out = base.copy()
    out.paste(nuevo, (x, y), mascara)
    return out, n


def prompt_mano(equipo: str, estilo: str, plantilla: str = "") -> str:
    m = MATERIALES.get(nombre_material(equipo), {"objeto": f"the {equipo}", "agarre": "the fist closed around it.",
                                                 "solo": "Only one hand."})
    texto = (plantilla or PROMPT_POR_DEFECTO).format(objeto=m["objeto"], agarre=m["agarre"], solo=m["solo"],
                                                     estilo=estilo.rstrip(".") + ".")
    return " ".join(texto.split())
