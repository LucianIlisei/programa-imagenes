"""Pinta de rojo el músculo que trabaja, sin pedírselo al modelo de imagen (desde la 0.10.1).

El 16/11/2026 se vio que FLUX.2 klein no sabe pintar un músculo concreto a partir del texto: en brazos y
piernas rellenaba el tramo entero (mangas, perneras), el pecho o los shorts, por mucho que se describiera
la zona. Así que la segunda pasada ya no es una edición con FLUX:

1. DWPose (nodo «DWPose Estimator» de comfyui_controlnet_aux, en ComfyUI) da los puntos del cuerpo:
   hombros, codos, muñecas, caderas, rodillas, tobillos y cuello (formato OpenPose de 18 puntos).
2. Con esos puntos se calcula una «cápsula» (un tramo de hueso con grosor) para cada músculo: el bíceps
   está entre el 30 % y el 90 % del tramo hombro-codo, el gemelo entre el 8 % y el 55 % del tramo
   rodilla-tobillo…
3. Dentro de esa cápsula se pinta de rojo, manteniendo el sombreado, el trozo de piel azul unido al centro
   de la cápsula: así no salta los contornos negros al tronco o a la otra pierna, y queda una mancha por
   lado. Los contornos, los shorts, las manos y las pesas no son azules: nunca se tocan.

Solo Pillow, como el resto del programa.
"""
from __future__ import annotations

import colorsys
import json
import math

from PIL import Image, ImageDraw

# OpenPose (18 puntos, el formato de «pose_keypoints_2d» de DWPose). «d» = derecha del personaje.
PUNTOS = ["nariz", "cuello", "hombro_d", "codo_d", "muneca_d", "hombro_i", "codo_i", "muneca_i",
          "cadera_d", "rodilla_d", "tobillo_d", "cadera_i", "rodilla_i", "tobillo_i", "ojo_d", "ojo_i", "oreja_d", "oreja_i"]
CONFIANZA_MIN = 0.3

ROJO = (222, 36, 36)  # rojo plano del canal

# Cada músculo: lista de piezas. Una pieza «tramo» = (a, b, t0, t1, grosor): del t0 al t1 del hueso a→b,
# con radio = grosor × largo del hueso. Se pinta a los dos lados (_d y _i) si están los puntos.
# Una pieza «poligono» = lista de (punto, desplazamiento) que se resuelve con los puntos de cada lado.
MUSCULOS: dict[str, list[tuple]] = {
    "deltoides_lateral": [("tramo", "hombro", "codo", -0.12, 0.30, 0.24)],
    "deltoides_anterior": [("tramo", "hombro", "codo", -0.10, 0.26, 0.20)],
    "deltoides_posterior": [("tramo", "hombro", "codo", -0.10, 0.28, 0.22)],
    "biceps": [("tramo", "hombro", "codo", 0.30, 0.88, 0.20)],
    "triceps": [("tramo", "hombro", "codo", 0.25, 0.90, 0.20)],
    "antebrazo": [("tramo", "codo", "muneca", 0.10, 0.70, 0.20)],
    "cuadriceps": [("tramo", "cadera", "rodilla", 0.15, 0.88, 0.24)],
    "isquiotibiales": [("tramo", "cadera", "rodilla", 0.20, 0.90, 0.22)],
    "gemelos": [("tramo", "rodilla", "tobillo", 0.14, 0.50, 0.20)],
    "trapecio_superior": [("tramo", "cuello", "hombro", 0.10, 0.80, 0.16, -0.5)],
    "pectoral": [("pecho",)],
    "abdominales": [("abdomen",)],
    "dorsal": [("dorsal",)],
}


def puntos_de(openpose: str | dict | list, ancho: int, alto: int) -> dict[str, tuple[float, float]]:
    """Los puntos fiables (confianza ≥ 0.3) del primer personaje del JSON de DWPose, en píxeles de una
    imagen de ancho×alto. Acepta coordenadas absolutas (las del lienzo de DWPose) o de 0 a 1."""
    d = json.loads(openpose) if isinstance(openpose, str) else openpose
    if isinstance(d, list):
        d = d[0] if d else {}
    gente = d.get("people") or []
    if not gente:
        return {}
    kp = gente[0].get("pose_keypoints_2d") or []
    lw, lh = d.get("canvas_width") or ancho, d.get("canvas_height") or alto
    normalizado = all(0 <= v <= 1.0 for v in kp[0::3] + kp[1::3] if v)
    sx, sy = (ancho, alto) if normalizado else (ancho / lw, alto / lh)
    res = {}
    for i, nombre in enumerate(PUNTOS):
        if 3 * i + 2 >= len(kp):
            break
        x, y, c = kp[3 * i:3 * i + 3]
        if c >= CONFIANZA_MIN and (x or y):
            res[nombre] = (x * sx, y * sy)
    return res


def _cerca(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _capsula(tamano, a, b, t0, t1, grosor, subir=0.0):
    """La cápsula (máscara) y su centro, o None si el hueso es demasiado corto."""
    largo = math.dist(a, b)
    if largo < 2:
        return None
    m = Image.new("L", tamano, 0)
    d = ImageDraw.Draw(m)
    r = grosor * largo
    p, q = _cerca(a, b, t0), _cerca(a, b, t1)
    if subir:  # desplaza la cápsula hacia arriba (el trapecio queda por encima de la línea cuello-hombro)
        p, q = (p[0], p[1] + subir * r), (q[0], q[1] + subir * r)
    d.line([p, q], fill=255, width=max(1, int(2 * r)))
    for c in (p, q):
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=255)
    return m, _cerca(p, q, 0.5), r


def mascara(tamano: tuple[int, int], pts: dict, musculo: str) -> tuple[list[tuple], list[str]]:
    """Las piezas del músculo [(máscara, centro o None, radio)] y los avisos (lados o puntos que faltan).
    Con centro: se pinta solo la piel unida al centro. Sin centro (pecho, abdomen, dorsal): toda la piel."""
    piezas_out: list[tuple] = []
    avisos: list[str] = []
    piezas = MUSCULOS.get(musculo)
    if piezas is None:
        return [], [f"no sé dónde está «{musculo}» con los puntos del cuerpo"]
    for pieza in piezas:
        tipo = pieza[0]
        if tipo == "tramo":
            _, a, b, t0, t1, grosor, *resto = pieza
            pintados = 0
            for lado in ("_d", "_i"):
                pa = pts.get(a if a == "cuello" else a + lado)
                pb = pts.get(b if b == "cuello" else b + lado)
                if pa and pb:
                    cap = _capsula(tamano, pa, pb, t0, t1, grosor, resto[0] if resto else 0.0)
                    if cap:
                        piezas_out.append(cap)
                        pintados += 1
            if pintados < 2:
                avisos.append(f"{musculo}: solo se ven {pintados} de 2 lados")
        elif tipo in ("pecho", "abdomen", "dorsal"):
            hd, hi, cu = pts.get("hombro_d"), pts.get("hombro_i"), pts.get("cuello")
            cd, ci = pts.get("cadera_d"), pts.get("cadera_i")
            if not (hd and hi and cd and ci):
                avisos.append(f"{musculo}: faltan hombros o caderas")
                continue
            m = Image.new("L", tamano, 0)
            d = ImageDraw.Draw(m)
            piezas_out.append((m, None, 0))
            if tipo == "pecho":  # del 8 % al 38 % del tronco, sin llegar a los hombros
                for h, c in ((hd, cd), (hi, ci)):
                    arriba = _cerca(h, cu or _cerca(hd, hi, 0.5), 0.15)
                    centro_a = _cerca(cu or _cerca(hd, hi, 0.5), _cerca(cd, ci, 0.5), 0.06)
                    centro_b = _cerca(cu or _cerca(hd, hi, 0.5), _cerca(cd, ci, 0.5), 0.36)
                    abajo = _cerca(arriba, _cerca(c, h, 0.0), 0.32)
                    d.polygon([arriba, centro_a, centro_b, abajo], fill=255)
            elif tipo == "abdomen":
                top_c = _cerca(cu or _cerca(hd, hi, 0.5), _cerca(cd, ci, 0.5), 0.40)
                bot_c = _cerca(cu or _cerca(hd, hi, 0.5), _cerca(cd, ci, 0.5), 0.92)
                ancho = 0.32 * math.dist(hd, hi)
                d.polygon([(top_c[0] - ancho / 2, top_c[1]), (top_c[0] + ancho / 2, top_c[1]),
                           (bot_c[0] + ancho / 2, bot_c[1]), (bot_c[0] - ancho / 2, bot_c[1])], fill=255)
            else:  # dorsal: los dos lados de la espalda, bajo las axilas
                for h, c in ((hd, cd), (hi, ci)):
                    a1 = _cerca(h, c, 0.12)
                    a2 = _cerca(a1, _cerca(cd, ci, 0.5), 0.45)
                    b2 = _cerca(_cerca(h, c, 0.70), _cerca(cd, ci, 0.5), 0.35)
                    b1 = _cerca(h, c, 0.62)
                    d.polygon([a1, a2, b2, b1], fill=255)
    return piezas_out, avisos


def _es_azul(r, g, b) -> bool:
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    return 0.50 <= h <= 0.70 and s > 0.30 and v > 0.25


def _trozo(px, zona, caja, centro, radio) -> list[tuple[int, int]]:
    """La piel azul de la zona unida al centro (4-vecindad). Si en el centro no hay piel, la más cercana."""
    z = zona.load()
    x0, y0, x1, y1 = caja
    cx, cy = int(round(centro[0])), int(round(centro[1]))
    inicio = None
    for r in range(0, max(2, int(radio)) + 1):
        for dx in range(-r, r + 1):
            for dy in ((-r, r) if abs(dx) != r else range(-r, r + 1)):
                x, y = cx + dx, cy + dy
                if x0 <= x < x1 and y0 <= y < y1 and z[x, y] and _es_azul(*px[x, y]):
                    inicio = (x, y)
                    break
            if inicio:
                break
        if inicio:
            break
    if not inicio:
        return []
    visto = {inicio}
    cola = [inicio]
    for x, y in cola:
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) not in visto and x0 <= nx < x1 and y0 <= ny < y1 and z[nx, ny] and _es_azul(*px[nx, ny]):
                visto.add((nx, ny))
                cola.append((nx, ny))
    return cola


def pintar(im: Image.Image, piezas: list[tuple]) -> tuple[Image.Image, int]:
    """Pinta de rojo la piel azul de cada pieza, con el mismo sombreado. Devuelve (imagen, píxeles pintados)."""
    out = im.convert("RGB").copy()
    px = out.load()
    n = 0
    for zona, centro, radio in piezas:
        caja = zona.getbbox()
        if not caja:
            continue
        if centro is not None:
            puntos = _trozo(px, zona, caja, centro, radio)
        else:
            z = zona.load()
            puntos = [(x, y) for y in range(caja[1], caja[3]) for x in range(caja[0], caja[2])
                      if z[x, y] and _es_azul(*px[x, y])]
        for x, y in puntos:
            r, g, b = px[x, y]
            f = max(0.45, min(1.0, max(r, g, b) / 235))
            px[x, y] = (round(ROJO[0] * f), round(ROJO[1] * f), round(ROJO[2] * f))
        n += len(puntos)
    return out, n


def desplazar(openpose, dx: float, dy: float, ancho: int, alto: int) -> str:
    """Pasa los puntos de un recorte (en x, y) a la imagen entera de ancho×alto."""
    d = json.loads(openpose) if isinstance(openpose, str) else openpose
    lista = d if isinstance(d, list) else [d]
    for lienzo in lista:
        for persona in lienzo.get("people") or []:
            for clave in ("pose_keypoints_2d", "hand_left_keypoints_2d", "hand_right_keypoints_2d"):
                kp = persona.get(clave) or []
                for i in range(0, len(kp) - 2, 3):
                    if kp[i + 2] > 0:
                        kp[i] += dx
                        kp[i + 1] += dy
        lienzo["canvas_width"], lienzo["canvas_height"] = ancho, alto
    return json.dumps(lista)


def pintar_musculo(im: Image.Image, openpose, musculo: str) -> tuple[Image.Image, dict]:
    """Todo junto: puntos → zona → pintar. El dict dice cuántos píxeles se pintaron y los avisos."""
    pts = puntos_de(openpose, *im.size)
    if not pts:
        return im.convert("RGB"), {"pintados": 0, "avisos": ["DWPose no ha encontrado el cuerpo"], "puntos": {}}
    piezas, avisos = mascara(im.size, pts, musculo)
    out, n = pintar(im, piezas)
    if n == 0:
        avisos.append("no había piel azul donde va el músculo")
    return out, {"pintados": n, "avisos": avisos, "puntos": {k: [round(v[0]), round(v[1])] for k, v in pts.items()}}


# --------------------------------------------------------------------------
# Comprobar la pose con los mismos puntos (el juez visual no ve la altura de los brazos: 16/11/2026)
# --------------------------------------------------------------------------
SUBIDA_MAX_MANOS = 0.14   # cuánto puede subir la muñeca sobre el hombro, en largos de brazo (medido en bg02)
CODO_MIN_GRADOS = 144     # ángulo del codo para «brazos rectos» (bien: 150-154°; brazos en U: 130-138°)


def _angulo(a, b, c) -> float:
    """Ángulo en b (grados) entre b→a y b→c."""
    v1, v2 = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
    n = math.hypot(*v1) * math.hypot(*v2)
    if n == 0:
        return 180.0
    return math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / n))))


def comprobar_brazos(pts: dict, checks: dict) -> list[dict]:
    """Checks de la pose con los puntos del cuerpo: «altura_manos»: «hombros» (manos a la altura de los
    hombros, como en la elevación lateral) y «brazos_rectos»: true. Sin puntos: un aviso, no un fallo."""
    res: list[dict] = []
    altura = str(checks.get("altura_manos") or "").lower()
    rectos = bool(checks.get("brazos_rectos"))
    if not (altura or rectos):
        return res
    lados = [l for l in ("_d", "_i") if all(pts.get(p + l) for p in ("hombro", "codo", "muneca"))]
    if not lados:
        return [{"id": "puntos_brazos", "ok": False, "valor": None, "critico": False,
                 "motivo": "no se ven los brazos en los puntos del cuerpo: la altura y la forma no se han medido"}]
    if altura in ("hombros", "shoulders", "shoulder_level"):
        subidas = []
        for l in lados:
            h, c, m = pts["hombro" + l], pts["codo" + l], pts["muneca" + l]
            largo = math.dist(h, c) + math.dist(c, m) or 1
            subidas.append(round((h[1] - m[1]) / largo, 2))
        peor = max(subidas, key=abs)
        ok = all(-0.25 <= s <= SUBIDA_MAX_MANOS for s in subidas)
        res.append({"id": "altura_manos", "ok": ok, "valor": subidas, "critico": True,
                    "motivo": "manos a la altura de los hombros" if ok else
                    ("manos por encima de los hombros" if peor > 0 else "manos por debajo de los hombros")
                    + f" ({peor:+.2f} largos de brazo)"})
    if rectos:
        angulos = [round(_angulo(pts["hombro" + l], pts["codo" + l], pts["muneca" + l])) for l in lados]
        ok = all(a >= CODO_MIN_GRADOS for a in angulos)
        res.append({"id": "brazos_rectos", "ok": ok, "valor": angulos, "critico": True,
                    "motivo": "brazos rectos" if ok else f"codos doblados ({min(angulos)}°; se piden {CODO_MIN_GRADOS}° o más)"})
    return res

