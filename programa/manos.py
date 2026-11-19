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


def tramo_antebrazo(im: Image.Image, codo, muneca, t: float = 0.35,
                    buscar: float = 0.0) -> tuple[tuple[float, float], float] | None:
    """El tramo de piel azul que cruza el antebrazo a un `t` del camino muñeca→codo: (su centro, su ancho).
    Si en la línea codo-muñeca no hay piel (DWPose a veces pone los puntos un poco fuera del brazo), con
    `buscar` > 0 se busca la piel más cercana de lado, hasta `buscar` veces el largo del antebrazo."""
    px = (im if im.mode == "RGB" else im.convert("RGB")).load()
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

    k0 = 0
    if not azul(0):
        tope = int(buscar * largo / paso)
        k0 = next((s * k for k in range(1, tope + 1) for s in (1, -1) if azul(s * k)), None)
        if k0 is None:
            return None
    i = k0
    while i > k0 - n and azul(i - 1):
        i -= 1
    j = k0
    while j < k0 + n and azul(j + 1):
        j += 1
    medio = (i + j) / 2 * paso
    return (cx + medio * nx, cy + medio * ny), (j - i + 1) * paso


def ancho_antebrazo(im: Image.Image, codo, muneca, t: float = 0.35) -> float | None:
    """Cuánto mide de ancho el antebrazo (la piel azul) a un `t` del camino muñeca→codo."""
    tr = tramo_antebrazo(im, codo, muneca, t)
    return tr[1] if tr else None


# Dónde se mide el antebrazo para ponerle la mano (en fracciones del largo, desde la muñeca hacia el codo).
# Más cerca de 0,1 el material viejo suele tapar la muñeca; más allá de 0,6 el brazo ya se ensancha hacia el codo.
EJE_TS = tuple(round(0.10 + 0.05 * i, 2) for i in range(11))   # 0,10 … 0,60
ANCHO_TS = (0.10, 0.15, 0.20, 0.25)                             # el ancho «de muñeca»


def eje_antebrazo(im: Image.Image, codo, muneca) -> tuple[tuple[float, float], tuple[float, float], float] | None:
    """El antebrazo tal como está dibujado: (muñeca sobre su eje, codo sobre su eje, ancho en la muñeca).

    DWPose da el codo y la muñeca aproximados (a veces unos px fuera del centro del brazo) y el antebrazo de los
    dibujos se estrecha hacia la muñeca: medido a 0,35 del largo salía un 25-40 % más ancho que en la muñeca, la
    mano de la biblioteca quedaba demasiado grande y su antebrazo más gordo y un poco de lado que el del personaje
    (se veía el escalón: «la mano se nota pegada», 17/11/2026). Aquí se mide el centro del brazo en varios
    puntos, se ajusta una recta y la muñeca se lleva a esa recta (sin moverla a lo largo del brazo); el ancho es
    el de cerca de la muñeca, el mismo sitio donde se mide el de la biblioteca. None si no se puede medir bien."""
    largo = math.dist(codo, muneca)
    if largo < 8:
        return None
    rgb = im.convert("RGB")
    medidas = []
    for t in EJE_TS:
        tr = tramo_antebrazo(rgb, codo, muneca, t, buscar=0.15)
        if tr and 3 <= tr[1] <= 0.8 * largo:
            medidas.append((t, tr[0], tr[1]))
    if len(medidas) < 4:
        return None

    def ajustar(ms):
        n = len(ms)
        mt = sum(m[0] for m in ms) / n
        var = sum((m[0] - mt) ** 2 for m in ms) or 1e-9
        res = []
        for c in (0, 1):
            mc = sum(m[1][c] for m in ms) / n
            b = sum((m[0] - mt) * (m[1][c] - mc) for m in ms) / var
            res.append((mc - b * mt, b))
        return res  # x(t) = a0 + b0·t, y(t) = a1 + b1·t

    rx, ry = ajustar(medidas)
    # fuera las medidas que se apartan mucho de la recta (un trozo de pesa vieja, la ropa) y se vuelve a ajustar
    tol = max(2.0, 0.25 * sorted(m[2] for m in medidas)[len(medidas) // 2])
    buenas = [m for m in medidas if math.dist(m[1], (rx[0] + rx[1] * m[0], ry[0] + ry[1] * m[0])) <= tol]
    if len(buenas) < 4:
        return None
    rx, ry = ajustar(buenas)
    nueva_muneca = (rx[0], ry[0])
    hacia_codo = (rx[1], ry[1])  # derivada respecto a t: de la muñeca al codo, un largo entero
    n = math.hypot(*hacia_codo)
    if n < 1e-6:
        return None
    nuevo_codo = (nueva_muneca[0] + hacia_codo[0] / n * largo, nueva_muneca[1] + hacia_codo[1] / n * largo)
    anchos = sorted(m[2] for m in buenas if m[0] <= max(ANCHO_TS) + 1e-9)
    if len(anchos) >= 2:
        ancho = anchos[len(anchos) // 2]
    else:
        ancho = sorted(m[2] for m in buenas)[0]
    # si la corrección es enorme, algo se ha medido mal: mejor los puntos de DWPose
    giro = abs(math.degrees(math.atan2(hacia_codo[1], hacia_codo[0]) -
                            math.atan2(codo[1] - muneca[1], codo[0] - muneca[0])))
    giro = min(giro, 360 - giro)
    if math.dist(nueva_muneca, muneca) > max(1.0 * ancho, 0.25 * largo) or giro > 25:
        return None
    return (round(nueva_muneca[0], 1), round(nueva_muneca[1], 1)), \
           (round(nuevo_codo[0], 1), round(nuevo_codo[1], 1)), float(ancho)


# --------------------------------------------------------------------------
# La mano de la biblioteca
# --------------------------------------------------------------------------
@dataclass
class ManoBiblioteca:
    imagen: Image.Image
    muneca: tuple[float, float]
    ancho: float
    ruta: Path | None = None
    agarre: str = ""  # cómo se agarra en esta mano, si no es como dice MATERIALES (la ficha .json, «agarre»)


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
        agarre = datos.get("agarre")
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
        if agarre:
            datos["agarre"] = agarre
        try:
            meta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
    if datos.get("girada"):
        im = im.rotate(180)
    return ManoBiblioteca(im, tuple(datos["muneca"]), float(datos["ancho_antebrazo"]), ruta,
                          str(datos.get("agarre") or ""))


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


def mascara_mano_vieja(recorte: Image.Image, muneca: tuple[float, float], direccion: tuple[float, float],
                       margen: float = 0.0) -> Image.Image:
    """La mano vieja: los trozos de piel azul de la muñeca hacia fuera (y `margen` px hacia el codo) que quedan
    enteros cerca del centro del recorte, un poco ampliados para llevarse su contorno. Un trozo que se sale de esa
    zona no es la mano (con el disco sin más, entraba también un trozo de pierna, 17/11/2026); y los dedos que
    asoman por encima del mango son un trozo aparte del puño, así que no basta con lo unido a la muñeca."""
    rec = recorte.convert("RGB")
    w, h = rec.size
    P = 256
    k = P / w
    disco = Image.new("L", (P, P), 0)
    rad = 0.32 * P
    ImageDraw.Draw(disco).ellipse([P / 2 - rad, P / 2 - rad, P / 2 + rad, P / 2 + rad], fill=255)
    azul = mascara_azul(rec.resize((P, P), Image.BILINEAR))
    semi = _semiplano((P, P), (muneca[0] * k, muneca[1] * k), direccion, margen * k)
    m = ImageChops.multiply(azul, semi.point(lambda v: 255 if v >= 128 else 0))
    sale = Image.new("L", (P, P), 0)
    for _ in range(200):  # cada vuelta, un trozo de piel
        datos = m.tobytes()
        i = datos.find(b"\xff")
        if i < 0:
            break
        semilla = (i % P, i // P)
        ImageDraw.floodfill(m, semilla, 100)
        trozo = m.point(lambda v: 255 if v == 100 else 0)
        area = trozo.histogram()[255]
        dentro = ImageChops.multiply(trozo, disco).histogram()[255]
        if area >= 6 and dentro >= 0.9 * area:
            sale = ImageChops.lighter(sale, trozo)
        ImageDraw.floodfill(m, semilla, 50)  # visto
    sale = sale.filter(ImageFilter.MaxFilter(max(3, (P // 64) | 1)))
    sale = ImageChops.multiply(sale, semi)
    return sale.resize(rec.size, Image.BILINEAR).point(lambda v: 255 if v >= 128 else 0)


def collage(recorte: Image.Image, referencia: Image.Image, fondo_ref: tuple | None = None,
            muneca: tuple[float, float] | None = None, direccion: tuple[float, float] | None = None,
            margen: float = 0.0) -> Image.Image:
    """El recorte (ya agrandado, del tamaño de la referencia) con la mancuerna vieja tapada (con lo que hay a sus
    lados: fondo o ropa) y, encima, lo que no es fondo de la referencia alineada: la mano y la mancuerna nuevas.
    Con `muneca` (en píxeles del recorte) y `direccion` (del codo a la muñeca), solo se pone lo que queda de la
    muñeca hacia la mano (y `margen` px más hacia el codo): el antebrazo se queda el del personaje; y se tapa
    también la mano vieja (17/11/2026: con la mano de la biblioteca a su tamaño de verdad, los dedos viejos que
    asomaban por encima del mango quedaban sueltos en el collage).
    Es la «image 1» de FLUX: así ya no tiene una mancuerna vieja que copiar."""
    rec = recorte.convert("RGB")
    ref = referencia.convert("RGB").resize(rec.size, Image.LANCZOS)
    tapar = mascara_material_viejo(rec)
    if muneca and direccion:
        tapar = ImageChops.lighter(tapar, mascara_mano_vieja(rec, muneca, direccion))
    out = rellenar(rec, tapar)
    primer = _primer_plano(ref, fondo_ref, muneca, direccion, margen)
    primer = primer.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1))
    out.paste(ref, (0, 0), primer)
    return out


def zona_de_cambio(recorte: Image.Image, referencia: Image.Image, muneca=None, direccion=None,
                   margen: float = 0.0, margen_pesa: float | None = None) -> Image.Image:
    """Dónde puede cambiar algo al volver a pegar: la mancuerna y la mano viejas y las nuevas, con un margen. Lo demás
    (los shorts, el resto del brazo) se queda como estaba aunque FLUX lo haya redibujado un poco distinto
    (17/11/2026: quedaba una mancha más oscura en los shorts).
    Con `margen_pesa` (px hacia el codo), lo nuevo que no es piel ni línea fina (la pesa) entra hasta ahí aunque la
    zona de la mano acabe antes: así el antebrazo se queda el del personaje y la costura cae en la muñeca, pero la
    pesa que pasa por detrás de la muñeca no se corta."""
    rec = recorte.convert("RGB")
    ref = referencia.convert("RGB").resize(rec.size, Image.LANCZOS)
    z = ImageChops.lighter(mascara_material_viejo(rec), _primer_plano(ref, None, muneca, direccion, margen))
    if muneca and direccion:
        # la mano vieja: si no, quedaban dedos sueltos
        z = ImageChops.lighter(z, mascara_mano_vieja(rec, muneca, direccion, margen))
        if margen_pesa and margen_pesa > margen:
            P = 256
            k = P / rec.width
            peq = ref.resize((P, P), Image.BILINEAR)
            pesa = _primer_plano(peq, None, (muneca[0] * k, muneca[1] * k), direccion, margen_pesa * k)
            pesa = pesa.point(lambda v: 255 if v >= 128 else 0)
            fuera = ImageChops.lighter(mascara_azul(peq).filter(ImageFilter.MaxFilter(5)), lineas_finas(peq))
            pesa = ImageChops.subtract(pesa, fuera).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
            z = ImageChops.lighter(z, pesa.resize(rec.size, Image.BILINEAR))
    peq = z.resize((256, 256), Image.BILINEAR).filter(ImageFilter.MaxFilter(9))  # ≈ 3,5 % del lado
    return peq.resize(rec.size, Image.BILINEAR)


def preparar(im: Image.Image, mano: Mano, bib: ManoBiblioteca,
             lado_px: int = LADO_PX) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Lo que se le da a FLUX para una mano: (collage = «image 1», referencia alineada = «image 2») y la zona
    donde se podrá pegar lo rehecho."""
    largo = math.dist(mano.codo, mano.muneca)
    if mano.ancho_antebrazo is None:
        eje = eje_antebrazo(im, mano.codo, mano.muneca)
        if eje:
            # la mano se pone sobre el antebrazo tal como está dibujado (centro y ancho de verdad)
            mano.muneca, mano.codo, mano.ancho_antebrazo = eje
        else:
            mano.ancho_antebrazo = ancho_antebrazo(im, mano.codo, mano.muneca, 0.15) or round(0.25 * largo, 1)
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
    # al pegar, la mano nueva solo desde la muñeca (la pesa, hasta el margen): con el margen entero, el antebrazo
    # de FLUX (un poco más estrecho o torcido) entraba y el contorno quedaba cortado (BG04-002, 17/11/2026)
    zona = zona_de_cambio(recorte, ref, muneca=muneca, direccion=direccion, margen=0.0, margen_pesa=margen)
    return col, ref, zona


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
    el fondo coincida con el de la imagen (si la diferencia es pequeña; si es grande, el borde no es fondo).
    Se multiplica cada canal (no se suma): sumando, el negro de las pesas se iba a azul marino (17/11/2026)."""
    mv, mn = _mediana_borde(viejo), _mediana_borde(nuevo)
    if mv == mn or any(abs(a - b) > maximo for a, b in zip(mv, mn)):
        return nuevo
    canales = [c.point(lambda v, f=(a / b if b else 1.0): max(0, min(255, round(v * f))))
               for c, a, b in zip(nuevo.split(), mv, mn)]
    return Image.merge("RGB", canales)


def _fuera_de_zona(zona: Image.Image | None, tam: tuple[int, int]) -> Image.Image:
    """Lo que queda fuera de la zona que se pega (blanco): ahí lo viejo y lo rehecho dibujan lo mismo."""
    if zona is None:
        return Image.new("L", tam, 255)
    return zona.convert("L").resize(tam, Image.BILINEAR).point(lambda v: 255 if v < 32 else 0)


def _curva_monotona(puntos: list[tuple[int, float, int]]) -> list[int]:
    """Una curva 0-255 → 0-255 que no baja, a partir de (valor nuevo, valor viejo, cuántos): los puntos que se
    contradicen se juntan (media ponderada) y entre puntos se interpola en línea recta. El 0 y el 255 se quedan
    donde están: un color que no hay fuera de la zona (el negro de las pesas, si fuera solo hay brazo y fondo) no se
    inventa (17/11/2026: con la diferencia del extremo, las pesas salían verdes)."""
    peso = max(1, sum(n for _, _, n in puntos) // 100)
    puntos = [(0, 0.0, peso)] + [p for p in puntos if 0 < p[0] < 255] + [(255, 255.0, peso)]
    bloques: list[list[float]] = []  # [suma de pesos·valor, suma de pesos, primer v, último v]
    for v, m, n in puntos:
        bloques.append([m * n, n, v, v])
        while len(bloques) > 1 and bloques[-2][0] / bloques[-2][1] > bloques[-1][0] / bloques[-1][1]:
            b = bloques.pop()
            bloques[-1][0] += b[0]
            bloques[-1][1] += b[1]
            bloques[-1][3] = b[3]
    nodos = []
    for s, n, v0, v1 in bloques:
        nodos.append(((v0 + v1) / 2, s / n))
    curva = []
    for v in range(256):
        if v <= nodos[0][0]:
            y = v + nodos[0][1] - nodos[0][0]
        elif v >= nodos[-1][0]:
            y = v + nodos[-1][1] - nodos[-1][0]
        else:
            i = next(k for k in range(1, len(nodos)) if nodos[k][0] >= v)
            (a, ya), (b, yb) = nodos[i - 1], nodos[i]
            y = ya + (yb - ya) * (v - a) / (b - a) if b > a else yb
        curva.append(max(0, min(255, round(y))))
    for v in range(1, 256):  # por el redondeo de los extremos
        curva[v] = max(curva[v], curva[v - 1])
    return curva


def igualar_tonos(nuevo: Image.Image, viejo: Image.Image, fuera: Image.Image, minimo: int = 1500) -> Image.Image:
    """Lleva la claridad de lo rehecho a la de la imagen: una curva que dice qué luminancia vieja corresponde a cada
    luminancia nueva, sacada de lo que está fuera de la zona (donde los dos dibujan lo mismo), y cada píxel se
    multiplica (los tres canales por igual, así no cambia de color). FLUX devolvía a veces todo el recorte más
    claro (los shorts a 119 de gris en vez de 84) y con igualar_fondo, que solo mira el fondo, lo pegado quedaba
    como una mancha clara en los shorts (17/11/2026). Con una curva por canal, el negro de las pesas se iba a
    rojizo o a verde. Si hay muy poco fuera de la zona, no se toca."""
    nuevo = nuevo if nuevo.mode == "RGB" else nuevo.convert("RGB")
    viejo = viejo if viejo.mode == "RGB" else viejo.convert("RGB")
    f = fuera.convert("L").resize(nuevo.size, Image.NEAREST).tobytes()
    if f.count(255) < minimo:
        return nuevo
    ln, lv = nuevo.convert("L").tobytes(), viejo.convert("L").tobytes()
    paso = 2 if len(f) > 120_000 else 1
    hist = [[0] * 256 for _ in range(256)]
    for i in range(0, len(f), paso):
        if f[i] == 255:
            hist[ln[i]][lv[i]] += 1
    # solo los valores que se repiten mucho (los colores lisos: fondo, piel, shorts): los pocos píxeles de un
    # contorno que no cae justo en el mismo sitio daban parejas sin sentido (claro → oscuro) y torcían la curva
    total = sum(map(sum, hist))
    minimo_valor = max(30, total * 3 // 1000)
    puntos = []
    for v, fila in enumerate(hist):
        n = sum(fila)
        if n >= minimo_valor:
            acum = 0
            for o, k in enumerate(fila):
                acum += k
                if 2 * acum >= n:
                    puntos.append((v, float(o), n))
                    break
    if len(puntos) < 2:
        return nuevo
    curva = _curva_monotona(puntos)
    if all(abs(curva[v] - v) <= 1 for v in range(256)):
        return nuevo
    # tabla[L][v]: el valor v de un canal en un píxel de luminancia L, multiplicado por curva[L] / L
    tablas = [bytes(min(255, round(v * (curva[L] / L if L else 1.0))) for v in range(256)) for L in range(256)]
    datos = nuevo.tobytes()
    out = bytearray(len(datos))
    for i, L in enumerate(ln):
        t = tablas[L]
        j = 3 * i
        out[j], out[j + 1], out[j + 2] = t[datos[j]], t[datos[j + 1]], t[datos[j + 2]]
    return Image.frombytes("RGB", nuevo.size, bytes(out))


LINEA_MAX = 110  # luminancia de lo que cuenta como línea (negro ≈ 0-40; piel ≈ 140-150; fondo ≈ 230)


def lineas_finas(im: Image.Image) -> Image.Image:
    """Las líneas oscuras de `im` (blanco), sin las manchas oscuras grandes (los shorts, el disco de una pesa)."""
    oscuro = im.convert("L").point(lambda v: 255 if v < LINEA_MAX else 0)
    return ImageChops.subtract(oscuro, oscuro.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7)))


def grosor_lineas(im: Image.Image, donde: Image.Image) -> tuple[int, float] | None:
    """(Área, grosor medio en px) de las líneas de `im` en lo blanco de `donde`: si una línea mide `g` de ancho y
    `L` de largo, ocupa g·L y al comerle 1 px por cada lado pierde 2·L, así que g ≈ 2·área / lo perdido. Con
    líneas de 1-2 px no sirve (desaparecen enteras: siempre da 2): para eso está el área."""
    lin = ImageChops.multiply(lineas_finas(im), donde.convert("L").resize(im.size, Image.NEAREST))
    a0 = lin.histogram()[255]
    a1 = lin.filter(ImageFilter.MinFilter(3)).histogram()[255]
    if a0 < 40:
        return None
    return a0, 2 * a0 / max(1, a0 - a1)


def falta_grosor(nuevo: Image.Image, viejo: Image.Image, fuera: Image.Image) -> float:
    """Cuántos px por lado les faltan a las líneas de lo rehecho para ser como las del personaje. FLUX dibuja el
    recorte agrandado y luego se encoge: de frente, sus líneas quedaban de 1-2 px y las del personaje miden 3-4,
    y en la costura del antebrazo la línea gruesa seguía fina, como partida (17/11/2026). Fuera de la zona los
    dos dibujan las mismas líneas (igual de largas), así que el grosor de las nuevas sale de comparar las áreas.
    Como mucho 1,5; 0 si no hace falta o no se puede medir."""
    gv, gn = grosor_lineas(viejo, fuera), grosor_lineas(nuevo, fuera)
    if not gv or not gn or gv[0] < 80:
        return 0.0
    falta = min(1.5, (gv[1] - gv[1] * gn[0] / gv[0]) / 2)
    return round(falta, 1) if falta >= 0.25 else 0.0


def engrosar_lineas(grande: Image.Image, lineas: Image.Image, falta: float, lado: int) -> Image.Image:
    """Engorda `falta` px por lado (en px del recorte de `lado`) las líneas de lo que devuelve FLUX, en su tamaño
    grande (así, al encogerlo, el borde queda suave): cerca de cada línea se pone el mínimo de los vecinos, que
    lleva el negro hacia fuera con su mismo antialias. `lineas`: dónde están (lineas_finas, de cualquier tamaño)."""
    k = grande.width / lado
    r = max(1, round(falta * k))
    cerca = lineas.convert("L").resize(grande.size, Image.BILINEAR).point(lambda v: 255 if v >= 64 else 0)
    cerca = cerca.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(1))
    out = grande.convert("RGB").copy()
    out.paste(out.filter(ImageFilter.MinFilter(2 * r + 1)), (0, 0), cerca)
    return out


def registrar(viejo: Image.Image, nuevo: Image.Image, zona: Image.Image | None, radio: int | None = None
              ) -> tuple[int, int]:
    """Cuánto hay que mover lo rehecho para que case con lo viejo justo fuera de la zona que se pega (el antebrazo
    que sigue, la ropa de al lado): FLUX a veces lo devuelve corrido unos px, y entonces en el borde de lo pegado
    el contorno del brazo quedaba partido o doble («se nota pegada», 17/11/2026). Se comparan las líneas oscuras
    en un anillo alrededor de la zona. (dx, dy) en px del recorte; (0, 0) si no mejora claramente."""
    lado = viejo.width
    radio = radio or max(2, lado // 40)
    P = 256
    if zona is None:
        anillo = Image.new("L", (P, P), 255)
    else:
        z = zona.convert("L").resize((P, P), Image.BILINEAR).point(lambda v: 255 if v >= 64 else 0)
        grande = z.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.MaxFilter(21))
        anillo = ImageChops.subtract(grande, z)
    anillo = anillo.resize((lado, lado), Image.NEAREST)
    lineas = lambda im: im.convert("L").point(lambda v: 255 if v < 110 else 0).filter(ImageFilter.GaussianBlur(1.5))
    lv, ln = lineas(viejo), lineas(nuevo)
    r = radio
    caja = (r, r, lado - r, lado - r)
    peso = anillo.crop(caja)
    total = sum(i * n for i, n in enumerate(peso.histogram())) or 1
    base = lv.crop(caja)

    def coste(dx, dy):
        d = ImageChops.difference(base, ln.crop((r - dx, r - dy, lado - r - dx, lado - r - dy)))
        d = ImageChops.multiply(d, peso)
        return sum(i * n for i, n in enumerate(d.histogram())) / total

    c0 = coste(0, 0)
    mejor = (c0, 0, 0)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx or dy:
                c = coste(dx, dy)
                if c < mejor[0]:
                    mejor = (c, dx, dy)
    if mejor[0] > 0.85 * c0:
        return 0, 0
    return mejor[1], mejor[2]


def mover(im: Image.Image, dx: int, dy: int, relleno: Image.Image) -> Image.Image:
    """`im` corrido (dx, dy); lo que queda al descubierto en el borde se toma de `relleno`."""
    if not dx and not dy:
        return im
    out = relleno.copy()
    out.paste(im, (dx, dy))
    return out


def pegar(im: Image.Image, rehecho: Image.Image, caja: tuple[int, int, int], umbral: int = UMBRAL_CAMBIO,
          zona: Image.Image | None = None, info: dict | None = None) -> tuple[Image.Image, int]:
    """Pega el recorte rehecho donde estaba, pero solo los píxeles que han cambiado de verdad (un poco
    ampliados y con borde suave), dentro de `zona` si se da (zona_de_cambio), y con el borde del cuadrado
    difuminado. Antes lo mueve unos px si hace falta para que el brazo case (registrar). Devuelve la imagen y
    cuántos píxeles han cambiado; en `info` (si se da) apunta cuánto se movió."""
    x, y, lado = caja
    base = im.convert("RGB")
    viejo = base.crop((x, y, x + lado, y + lado))
    zona_l = zona.convert("L").resize((lado, lado), Image.BILINEAR) if zona is not None else None
    fuera = _fuera_de_zona(zona_l, (lado, lado))
    grande = rehecho.convert("RGB")

    def encoger(grande):
        nuevo = igualar_fondo(grande.resize((lado, lado), Image.LANCZOS), viejo)
        nuevo = igualar_piel(nuevo, viejo)  # a veces FLUX aclara la mano (BG04-002 de espaldas, 17/11/2026)
        return igualar_tonos(nuevo, viejo, fuera) if zona_l is not None else nuevo

    nuevo = encoger(grande)
    dx, dy = registrar(viejo, nuevo, zona_l)
    falta = falta_grosor(mover(nuevo, dx, dy, viejo), viejo, fuera) if zona_l is not None else 0.0
    if falta:
        nuevo = encoger(engrosar_lineas(grande, lineas_finas(nuevo), falta, lado))
    nuevo = mover(nuevo, dx, dy, viejo)
    if info is not None:
        info["desplazamiento"] = [dx, dy]
        info["engorde_lineas"] = falta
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
    if zona_l is not None:
        mascara = ImageChops.multiply(mascara, zona_l)
    out = base.copy()
    out.paste(nuevo, (x, y), mascara)
    return out, n


def prompt_mano(equipo: str, estilo: str, plantilla: str = "", agarre: str = "") -> str:
    """El prompt de la pasada de manos. `agarre`: el de la mano de la biblioteca, si su ficha lo trae (una mancuerna
    vista de frente no tiene «una pesa a cada lado del puño»: con ese texto, FLUX la ponía de lado, 17/11/2026)."""
    m = MATERIALES.get(nombre_material(equipo), {"objeto": f"the {equipo}", "agarre": "the fist closed around it.",
                                                 "solo": "Only one hand."})
    texto = (plantilla or PROMPT_POR_DEFECTO).format(objeto=m["objeto"], agarre=agarre.strip() or m["agarre"], solo=m["solo"],
                                                     estilo=estilo.rstrip(".") + ".")
    return " ".join(texto.split())
