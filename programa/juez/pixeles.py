"""Comprobaciones de píxeles, baratas y sin modelos, de las escenas de los canales de ejercicios.

Es el prototipo de numpy/OpenCV del 16/11/2026 (flujos_claude/juez/pixeles.py), pasado a Pillow y
Python puro: en el ordenador del creador no se pueden instalar dependencias compiladas. Para que vaya
rápido se trabaja con la imagen reducida (336 px de ancho, la cuarta parte de 1344): las máscaras se
hacen con las operaciones de Pillow (en C) y solo las componentes conexas van en Python.

Cada comprobación es {"id", "ok", "valor", "motivo", "critico"}. Los colores están calibrados con la
referencia frontal del personaje azul: azul H ≈ 100–105 en la escala de OpenCV (0–179), que en la de
Pillow (0–255) es ≈ 142–149; fondo crema ≈ RGB 243, 231, 209.
"""
from __future__ import annotations

from array import array
from collections import deque
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

# H de OpenCV (0–179) → H de Pillow (0–255).
_H = 255 / 180

CALIB = {
    "ancho_trabajo": 336,       # px de ancho con los que se trabaja (1344 / 4)
    "franja_fondo": 6,          # px del borde (en la imagen original) para saber el color del fondo
    "azul_h": (round(92 * _H), round(115 * _H)), "azul_s_min": 90, "azul_v_min": 80,
    "rojo_h_bajo": round(8 * _H), "rojo_h_alto": round(170 * _H), "rojo_s_min": 120, "rojo_v_min": 100,
    "dist_no_fondo": 45,        # distancia RGB al fondo a partir de la que un píxel no es fondo
    "dist_trazo": 70,           # … y a partir de la que, fuera del personaje, es un trazo suelto
    "area_min_mancha": 0.0004,  # fracción de la imagen
    "area_min_trazo": 60,       # px en la imagen original
    "rojo_max_def": 0.12,       # rojo / personaje
    "rojo_min_def": 0.004,
    "personaje_min": 0.02,      # fracción de la imagen que tiene que ser azul
    # Tamaños de los filtros, en px de la imagen reducida (impares). En el prototipo, a tamaño real:
    "abrir_fino": 3,            # quitar lo fino (la línea de suelo) antes de buscar el personaje (9 px)
    "cerca_nucleo": 3,          # volver a añadir lo pegado al núcleo: contorno, shorts, pesas (13 px)
    "abrir_rojo": 1,            # quitar ruido rojo (5 px; a esta escala ya lo quita la reducción)
    "cerca_azul": 11,           # una mancha roja tiene que tocar el azul así de dilatado (41 px)
    "margen_personaje": 3,      # lo que se aparta del personaje al buscar trazos en el fondo (5 px)
}


# --------------------------------------------------------------------------
# Máscaras (imágenes «L» con 0 y 255)
# --------------------------------------------------------------------------
def _umbral(banda: Image.Image, prueba) -> Image.Image:
    return banda.point([255 if prueba(v) else 0 for v in range(256)])


def _y(*mascaras: Image.Image) -> Image.Image:
    res = mascaras[0]
    for m in mascaras[1:]:
        res = ImageChops.darker(res, m)
    return res


def _o(*mascaras: Image.Image) -> Image.Image:
    res = mascaras[0]
    for m in mascaras[1:]:
        res = ImageChops.lighter(res, m)
    return res


def _no(m: Image.Image) -> Image.Image:
    return ImageChops.invert(m)


def _dilatar(m: Image.Image, k: int) -> Image.Image:
    return m.filter(ImageFilter.MaxFilter(k)) if k > 1 else m


def _erosionar(m: Image.Image, k: int) -> Image.Image:
    return m.filter(ImageFilter.MinFilter(k)) if k > 1 else m


def _abrir(m: Image.Image, k: int) -> Image.Image:
    return _dilatar(_erosionar(m, k), k)


def _cuenta(m: Image.Image) -> int:
    return m.histogram()[255]


def color_de_fondo(im: Image.Image, franja: int) -> tuple[int, int, int]:
    """Mediana, canal a canal, de una franja del borde de la imagen."""
    w, h = im.size
    franja = max(1, min(franja, w // 2, h // 2))
    hist = [0] * 768
    for caja in ((0, 0, w, franja), (0, h - franja, w, h), (0, 0, franja, h), (w - franja, 0, w, h)):
        for i, n in enumerate(im.crop(caja).histogram()):
            hist[i] += n
    res = []
    for c in range(3):
        canal = hist[c * 256:(c + 1) * 256]
        mitad, acum = sum(canal) / 2, 0
        for v, n in enumerate(canal):
            acum += n
            if acum >= mitad:
                res.append(v)
                break
    return tuple(res)  # type: ignore[return-value]


def _distancias(peq: Image.Image, fondo: tuple[int, int, int], d1: int, d2: int) -> tuple[Image.Image, Image.Image]:
    """Máscaras de los píxeles a más de d1 y a más de d2 (distancia RGB) del color del fondo."""
    dif = ImageChops.difference(peq, Image.new("RGB", peq.size, fondo)).tobytes()
    cuad = [v * v for v in range(256)]
    l1, l2 = d1 * d1, d2 * d2
    m1, m2 = bytearray(len(dif) // 3), bytearray(len(dif) // 3)
    for j, i in enumerate(range(0, len(dif), 3)):
        s = cuad[dif[i]] + cuad[dif[i + 1]] + cuad[dif[i + 2]]
        if s > l1:
            m1[j] = 255
            if s > l2:
                m2[j] = 255
    return Image.frombytes("L", peq.size, bytes(m1)), Image.frombytes("L", peq.size, bytes(m2))


def _componentes(m: Image.Image) -> tuple[list[dict], array]:
    """Componentes conexas (vecindad de 8) de una máscara: área, caja, centro y etiqueta de cada una,
    más la lista de etiquetas por píxel (0 = fuera)."""
    w, h = m.size
    datos = m.tobytes()
    etiquetas = array("i", [0]) * (w * h)
    comps: list[dict] = []
    for inicio in range(w * h):
        if not datos[inicio] or etiquetas[inicio]:
            continue
        n = len(comps) + 1
        etiquetas[inicio] = n
        cola = deque([inicio])
        area = sx = sy = 0
        x0, y0, x1, y1 = w, h, -1, -1
        while cola:
            p = cola.popleft()
            y, x = divmod(p, w)
            area += 1
            sx += x
            sy += y
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for dy in (-1, 0, 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    continue
                for dx in (-1, 0, 1):
                    xx = x + dx
                    if xx < 0 or xx >= w:
                        continue
                    q = yy * w + xx
                    if datos[q] and not etiquetas[q]:
                        etiquetas[q] = n
                        cola.append(q)
        comps.append({"etiqueta": n, "area": area, "caja": [x0, y0, x1 - x0 + 1, y1 - y0 + 1],
                      "centro": [sx / area, sy / area]})
    return comps, etiquetas


def _toca(etiquetas: array, n: int, mascara: bytes) -> bool:
    return any(mascara[i] for i, e in enumerate(etiquetas) if e == n)


def mascaras(im: Image.Image, c: dict = CALIB) -> dict:
    """Las máscaras de la imagen reducida: azul, rojo, no_fondo, trazo (lejos del fondo) y personaje."""
    rgb = im.convert("RGB")
    fondo = color_de_fondo(rgb, c["franja_fondo"])
    ancho = min(c["ancho_trabajo"], rgb.width)
    alto = max(1, round(rgb.height * ancho / rgb.width))
    peq = rgb.resize((ancho, alto), Image.BOX)
    hh, ss, vv = peq.convert("HSV").split()
    azul = _y(
        _umbral(hh, lambda v: c["azul_h"][0] <= v <= c["azul_h"][1]),
        _umbral(ss, lambda v: v > c["azul_s_min"]),
        _umbral(vv, lambda v: v > c["azul_v_min"]),
    )
    rojo = _y(
        _umbral(hh, lambda v: v <= c["rojo_h_bajo"] or v >= c["rojo_h_alto"]),
        _umbral(ss, lambda v: v > c["rojo_s_min"]),
        _umbral(vv, lambda v: v > c["rojo_v_min"]),
    )
    rojo = _abrir(rojo, c["abrir_rojo"])
    no_fondo, lejos = _distancias(peq, fondo, c["dist_no_fondo"], c["dist_trazo"])
    # Personaje = lo que no es fondo y está unido al azul (también shorts, contorno y pesas). Antes se
    # quitan las partes finas, para que una línea de suelo no se pegue a los pies.
    grueso = _abrir(no_fondo, c["abrir_fino"])
    comps, etiquetas = _componentes(grueso)
    azul_b = azul.tobytes()
    total_azul = max(_cuenta(azul), 1)
    azul_por_comp = [0] * (len(comps) + 1)
    for i, e in enumerate(etiquetas):
        if e and azul_b[i]:
            azul_por_comp[e] += 1
    buenas = {k["etiqueta"] for k in comps if azul_por_comp[k["etiqueta"]] > 0.01 * total_azul}
    nucleo = Image.frombytes("L", peq.size, bytes(255 if e in buenas else 0 for e in etiquetas))
    personaje = _y(no_fondo, _dilatar(nucleo, c["cerca_nucleo"]))
    return {"peq": peq, "fondo": fondo, "escala": rgb.width / ancho, "azul": azul, "rojo": rojo,
            "no_fondo": no_fondo, "lejos": lejos, "personaje": personaje}


# --------------------------------------------------------------------------
# Comprobaciones
# --------------------------------------------------------------------------
def _caja_real(caja: list[int], escala: float) -> list[int]:
    return [round(v * escala) for v in caja]


def comprobar(ruta_o_imagen, checks: dict | None = None, c: dict = CALIB) -> dict:
    """Comprueba una imagen con los checks de su escena (manchas_rojas_esperadas, rojo_max, rojo_min,
    posicion_personaje, encuadre; los demás son del juez visual y aquí no se usan)."""
    checks = checks or {}
    if isinstance(ruta_o_imagen, Image.Image):
        im, nombre = ruta_o_imagen, ""
    else:
        im, nombre = Image.open(ruta_o_imagen), Path(ruta_o_imagen).name
    with im:
        m = mascaras(im, c)
        alto_real = im.height
    peq, esc = m["peq"], m["escala"]
    w, h = peq.size
    n_total = w * h
    res: list[dict] = []

    def add(id_, ok, valor, motivo, critico):
        res.append({"id": id_, "ok": bool(ok), "valor": valor, "motivo": motivo, "critico": critico})

    n_azul = _cuenta(m["azul"])
    hay = n_azul > c["personaje_min"] * n_total
    add("personaje_presente", hay, round(n_azul / n_total, 3),
        "hay personaje azul" if hay else "casi no hay azul del personaje", True)

    # Manchas rojas
    area_min = max(1, round(c["area_min_mancha"] * n_total))
    todas, etiq_rojo = _componentes(m["rojo"])
    manchas = [k for k in todas if k["area"] >= area_min]
    esperadas = checks.get("manchas_rojas_esperadas")
    if esperadas is not None:
        add("manchas_rojas", len(manchas) == esperadas, len(manchas),
            f"{len(manchas)} manchas rojas (se esperaban {esperadas})", True)

    # Rojo / personaje
    area_pers = _cuenta(m["personaje"])
    prop = sum(k["area"] for k in manchas) / max(area_pers, 1)
    rmax = checks.get("rojo_max", c["rojo_max_def"])
    rmin = checks.get("rojo_min", c["rojo_min_def"] if (esperadas or 0) > 0 else 0)
    if prop > rmax:
        add("proporcion_roja", False, round(prop, 3),
            f"el rojo ocupa el {prop:.0%} del personaje (máx. {rmax:.0%}): pinta demasiado", True)
    elif prop < rmin:
        add("proporcion_roja", False, round(prop, 3),
            f"el rojo ocupa solo el {prop:.1%} del personaje (mín. {rmin:.1%})", True)
    else:
        add("proporcion_roja", True, round(prop, 3), f"el rojo ocupa el {prop:.1%} del personaje", True)

    # Rojo fuera del personaje
    cerca_azul = _dilatar(m["azul"], c["cerca_azul"]).tobytes()
    fuera = [k for k in manchas if not _toca(etiq_rojo, k["etiqueta"], cerca_azul)]
    add("rojo_fuera_personaje", not fuera, len(fuera),
        "todo el rojo está sobre el personaje" if not fuera else f"{len(fuera)} manchas rojas fuera del personaje", True)

    # Posición y encuadre
    pers = m["personaje"].tobytes()
    columnas = [0] * w
    y0 = y1 = None
    for y in range(h):
        fila = pers[y * w:(y + 1) * w]
        n = fila.count(255)
        if n:
            y0 = y if y0 is None else y0
            y1 = y
            for x, v in enumerate(fila):
                if v:
                    columnas[x] += 1
    caja = None
    if y0 is not None:
        xs = [x for x, n in enumerate(columnas) if n]
        x0, x1 = xs[0], xs[-1]
        mitad, acum, mediana = area_pers / 2, 0, 0
        for x, n in enumerate(columnas):
            acum += n
            if acum >= mitad:
                mediana = x + 0.5
                break
        cx = mediana / w  # la mediana: un brazo extendido no la desplaza
        tercio = "left" if cx < 0.4 else "right" if cx > 0.6 else "center"
        pedida = checks.get("posicion_personaje")
        if pedida:
            add("posicion", tercio == pedida, {"centro_x": round(cx, 2), "tercio": tercio},
                f"personaje en {tercio} (centro x={cx:.2f}); se pedía {pedida}", False)
        if checks.get("encuadre") == "waist_up":
            pies = y1 > 0.95 * h or (y1 - y0) > 0.85 * h
            add("encuadre", not pies, {"y0": round(y0 * esc), "y1": round(y1 * esc)},
                "se ven los pies: es cuerpo entero" if pies else "plano medio correcto", False)
        cortado = y0 < 1 or x0 < 1 or x1 > w - 2
        caja = _caja_real([x0, y0, x1, y1], esc)
        add("personaje_cortado", not cortado, {"caja": caja},
            "el personaje toca el borde" if cortado else "el personaje cabe entero", False)
    else:
        add("posicion", False, None, "no se encuentra el personaje", True)

    # Fondo: trazos sueltos fuera del personaje
    zona = _no(_dilatar(m["personaje"], c["margen_personaje"]))
    trazo = _y(zona, m["lejos"])
    area_trazo = max(1, round(c["area_min_trazo"] / (esc * esc)))
    trazos = [k for k in _componentes(trazo)[0] if k["area"] >= area_trazo]
    lineas = [k for k in trazos if k["caja"][2] > 6 * max(k["caja"][3], 1)]
    otros = [k for k in trazos if k not in lineas]
    std_fondo = 0.0
    if _cuenta(zona):
        std_fondo = sum(ImageStat.Stat(peq, mask=zona).stddev) / 3
    motivo = []
    if lineas:
        motivo.append(f"{len(lineas)} línea(s) horizontal(es), probablemente línea de suelo")
    if otros:
        motivo.append(f"{len(otros)} trazo(s) o elemento(s) suelto(s)")
    add("fondo_limpio", not trazos, {"lineas": len(lineas), "otros": len(otros), "std_fondo": round(std_fondo, 1)},
        "; ".join(motivo) or "fondo crema limpio", False)

    return {
        "archivo": nombre,
        "checks": res,
        "criticos_ok": all(r["ok"] for r in res if r["critico"]),
        "veredicto": veredicto(res),
        "manchas_rojas": [{"area": round(k["area"] * esc * esc), "caja": _caja_real(k["caja"], esc),
                           "centro": [round(v * esc) for v in k["centro"]]} for k in manchas],
        "caja_personaje": caja,
        "trazos": [_caja_real(k["caja"], esc) for k in trazos],
        "fondo_rgb": list(m["fondo"]),
        "alto": alto_real,
    }


def calibrar(ref: str | Path | Image.Image, c: dict = CALIB, margen: int = 17) -> dict:
    """La calibración para un personaje de OTRO color (0.10): busca en su referencia el tono más
    frecuente de lo saturado (sin el rojo de los músculos ni el fondo) y pone el rango «azul» alrededor.
    Con la referencia azul da ≈ el rango de CALIB. Si no encuentra color, devuelve CALIB tal cual."""
    im = ref if isinstance(ref, Image.Image) else Image.open(ref)
    with im:
        rgb = im.convert("RGB")
        ancho = min(c["ancho_trabajo"], rgb.width)
        peq = rgb.resize((ancho, max(1, round(rgb.height * ancho / rgb.width))), Image.BOX)
    hh, ss, vv = (b.tobytes() for b in peq.convert("HSV").split())
    hist = [0] * 256
    for h, s, v in zip(hh, ss, vv):
        if s > c["azul_s_min"] and v > c["azul_v_min"] and c["rojo_h_bajo"] < h < c["rojo_h_alto"]:
            hist[h] += 1
    total = sum(hist)
    if total < 200:
        return dict(c)
    suave = [sum(hist[(i + d) % 256] for d in range(-4, 5)) for i in range(256)]
    pico = max(range(256), key=lambda i: suave[i])
    lo, hi = max(c["rojo_h_bajo"] + 1, pico - margen), min(c["rojo_h_alto"] - 1, pico + margen)
    return {**c, "azul_h": (lo, hi), "calibrado_con_pico": pico}


def veredicto(checks: list[dict]) -> str:
    """«mala» si falla algo crítico, «regular» si falla algo que no lo es y «buena» si pasa todo."""
    if not all(r["ok"] for r in checks if r["critico"]):
        return "mala"
    return "buena" if all(r["ok"] for r in checks) else "regular"


def superposicion(ruta: str | Path, resultado: dict, salida: str | Path) -> Path:
    """Imagen para revisar el juez: caja del personaje en verde, manchas rojas en amarillo y trazos
    sueltos del fondo en magenta."""
    with Image.open(ruta) as im:
        rgb = im.convert("RGB")
    d = ImageDraw.Draw(rgb)
    if resultado.get("caja_personaje"):
        d.rectangle(resultado["caja_personaje"], outline=(0, 200, 0), width=3)
    for k in resultado.get("manchas_rojas") or []:
        x, y, cw, ch = k["caja"]
        d.rectangle([x, y, x + cw, y + ch], outline=(255, 220, 0), width=3)
    for x, y, cw, ch in resultado.get("trazos") or []:
        d.rectangle([x, y, x + cw, y + ch], outline=(220, 0, 220), width=3)
    salida = Path(salida)
    rgb.save(salida)
    return salida


if __name__ == "__main__":  # python -m programa.juez.pixeles imagen.png [checks.json clave]
    import json
    import sys

    chk = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))[sys.argv[3]] if len(sys.argv) > 3 else {}
    r = comprobar(sys.argv[1], chk)
    print(f"{r['archivo']}: {r['veredicto']}")
    for k in r["checks"]:
        print(f"  {'OK ' if k['ok'] else 'MAL'} {'*' if k['critico'] else ' '} {k['id']}: {k['motivo']}")
