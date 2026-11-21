"""Catálogo de ejercicios (0.11): un solo nombre para cada ejercicio en el CSV, la colección del canal y las
ilustraciones de Simply Fitness, y las dos posiciones de cada ilustración separadas.

catalogo-ejercicios.csv (en la raíz) tiene una fila por ejercicio:
  ejercicio      el nombre que va en la columna «ejercicio» del CSV de escenas: el id de Free Exercise DB si existe
                 (Barbell_Curl, Pushups…) y, si no, uno propio con el mismo formato (Burpee, Wall_Sit…)
  nombre_es      el nombre en español
  material       el «equipment» de Free Exercise DB: body only, dumbbell, barbell, cable, machine, kettlebells,
                 bands, e-z curl bar, medicine ball, other («other»: con barra, banco o pared, sin pesas)
  estatico       «sí» si es una postura que se mantiene (plancha, sentadilla en la pared…): da igual la fase
  coleccion      las carpetas de la colección del canal (coleccion/*/ordenadas/ejercicios/<carpeta>) que son este
                 ejercicio, separadas por «|» (las copias renombradas las clasificó el juez con sus propios nombres)
  simplyfitness  el «slug» de su ilustración en referencias/simplyfitness/ («barbell-curl»)
  sf_vista       la vista de esa ilustración: frontal, lateral, espalda o tres_cuartos
  sf_figuras     cuántas figuras trae la ilustración (casi siempre 2; 1 = la ilustración entera)
  sf_orden       qué figura es el inicio (fase 0) y cuál el final (fase 1), contando de izquierda a derecha o de
                 arriba abajo: «ab» (lo normal), «ba» (al revés), «ac» (tres figuras: la primera y la tercera),
                 «bb» (solo vale la segunda)…
  sf_persona     quién sale en la ilustración: «hombre» o «mujer» (con una mujer, el modelo copiaba su cuerpo: 0.11.3)
  frase          una frase en inglés que se añade al prompt de ese ejercicio, valga para la fase que valga
                 (por ejemplo, que la barra de dominadas está sujeta por dos postes)
  notas          para el creador y el chat de Guiones

Cada ilustración de Simply Fitness trae el inicio y el final del ejercicio juntos: con las dos como «image 2» saldrían
dos personajes. separar() las parte por las zonas que no son transparentes, y posicion_sf() guarda la que toca, sin
el rojo de los músculos y sobre blanco, en referencias/simplyfitness/posiciones/ (se hace una vez).
"""
from __future__ import annotations

import csv
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageFilter

ARCHIVO = "catalogo-ejercicios.csv"
CAMPOS = ("ejercicio", "nombre_es", "material", "estatico", "coleccion", "simplyfitness", "sf_vista", "sf_figuras", "sf_orden",
          "sf_persona", "frase", "notas")
CARPETA_SF = Path("referencias") / "simplyfitness"
CARPETA_POSICIONES = "posiciones"


@dataclass(frozen=True)
class Entrada:
    ejercicio: str
    nombre_es: str = ""
    material: str = ""
    coleccion: tuple[str, ...] = ()
    estatico: bool = False
    simplyfitness: str = ""
    sf_vista: str = ""
    sf_figuras: int = 2
    sf_orden: str = "ab"
    sf_persona: str = ""
    frase: str = ""
    notas: str = ""


_cache: dict[Path, tuple[float, dict[str, Entrada]]] = {}


def cargar(raiz: Path) -> dict[str, Entrada]:
    """{ejercicio: Entrada}; vacío si no hay catálogo. Se vuelve a leer si cambia el archivo."""
    ruta = Path(raiz) / ARCHIVO
    try:
        marca = ruta.stat().st_mtime
    except OSError:
        return {}
    hecho = _cache.get(ruta)
    if hecho and hecho[0] == marca:
        return hecho[1]
    salida: dict[str, Entrada] = {}
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            nombre = (fila.get("ejercicio") or "").strip()
            if not nombre or nombre.startswith("#"):
                continue
            salida[nombre] = Entrada(
                ejercicio=nombre, nombre_es=(fila.get("nombre_es") or "").strip(),
                material=(fila.get("material") or "").strip().lower(),
                coleccion=tuple(c.strip() for c in (fila.get("coleccion") or "").split("|") if c.strip()),
                estatico=(fila.get("estatico") or "").strip().lower() in ("sí", "si", "s", "x", "1", "true", "yes"),
                simplyfitness=(fila.get("simplyfitness") or "").strip(),
                sf_vista=(fila.get("sf_vista") or "").strip().lower(), sf_figuras=_entero(fila.get("sf_figuras"), 2),
                sf_orden=(fila.get("sf_orden") or "ab").strip().lower() or "ab",
                sf_persona=(fila.get("sf_persona") or "").strip().lower(), frase=" ".join((fila.get("frase") or "").split()),
                notas=(fila.get("notas") or "").strip())
    _cache[ruta] = (marca, salida)
    return salida


def _entero(texto, defecto: int) -> int:
    try:
        return int(str(texto).strip())
    except (TypeError, ValueError):
        return defecto


def entrada(raiz: Path, ejercicio: str) -> Entrada | None:
    return cargar(raiz).get((ejercicio or "").strip())


def carpetas_de(raiz: Path, ejercicio: str) -> list[str]:
    """Las carpetas de la colección que son este ejercicio: la del mismo nombre y las del catálogo."""
    e = entrada(raiz, ejercicio)
    return list(dict.fromkeys([ejercicio, *(e.coleccion if e else ())]))


def guardar(raiz: Path, entradas: list[Entrada]) -> Path:
    ruta = Path(raiz) / ARCHIVO
    with ruta.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CAMPOS)
        for e in entradas:
            w.writerow([e.ejercicio, e.nombre_es, e.material, "sí" if e.estatico else "", "|".join(e.coleccion), e.simplyfitness, e.sf_vista,
                        e.sf_figuras if e.simplyfitness else "", e.sf_orden if e.simplyfitness else "",
                        e.sf_persona if e.simplyfitness else "", e.frase, e.notas])
    _cache.pop(ruta, None)
    return ruta


# --------------------------------------------------------------------------
# Simply Fitness: la ilustración de un ejercicio y sus dos posiciones
# --------------------------------------------------------------------------
def imagen_sf(raiz: Path, slug: str) -> Path | None:
    """La ilustración descargada: «<nombre en español> (<slug>).png»."""
    if not slug:
        return None
    carpeta = Path(raiz) / CARPETA_SF
    try:
        for p in carpeta.iterdir():
            if p.is_file() and p.stem.endswith(f"({slug})"):
                return p
    except OSError:
        pass
    return None


def _pixeles(im: Image.Image):
    """Los píxeles de una imagen, en orden (getdata desaparece en Pillow 14)."""
    plano = getattr(im, "get_flattened_data", None)
    return plano() if plano else im.getdata()


LADO_MAPA = 200  # px del lado largo del mapa en el que se buscan las figuras


def _componentes(mapa: Image.Image) -> tuple[list[int], list[dict]]:
    """Las zonas conectadas (8 vecinos) de un mapa en blanco y negro: la etiqueta de cada píxel y, por zona, su
    número de píxeles y su recuadro."""
    w, h = mapa.size
    on = [v > 0 for v in _pixeles(mapa)]
    etiqueta = [0] * (w * h)
    zonas: list[dict] = []
    for inicio in range(w * h):
        if not on[inicio] or etiqueta[inicio]:
            continue
        n = len(zonas) + 1
        etiqueta[inicio] = n
        cola = deque([inicio])
        x0 = y0 = 10 ** 9
        x1 = y1 = -1
        cuenta = 0
        while cola:
            i = cola.popleft()
            cuenta += 1
            x, y = i % w, i // w
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for dy in (-1, 0, 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    continue
                for dx in (-1, 0, 1):
                    xx = x + dx
                    if 0 <= xx < w:
                        j = yy * w + xx
                        if on[j] and not etiqueta[j]:
                            etiqueta[j] = n
                            cola.append(j)
        zonas.append({"ids": {n}, "n": cuenta, "caja": (x0, y0, x1, y1)})
    return etiqueta, zonas


def _distancias(semilla: set[int], w: int, h: int) -> list[int]:
    """Cuántos píxeles (8 vecinos) hay de cada punto del mapa a la figura más cercana de la semilla."""
    lejos = w * h
    dist = [lejos] * (w * h)
    cola = deque()
    for i in semilla:
        dist[i] = 0
        cola.append(i)
    while cola:
        i = cola.popleft()
        x, y, d = i % w, i // w, dist[i] + 1
        for dy in (-1, 0, 1):
            yy = y + dy
            if 0 <= yy < h:
                for dx in (-1, 0, 1):
                    xx = x + dx
                    if 0 <= xx < w:
                        j = yy * w + xx
                        if dist[j] > d:
                            dist[j] = d
                            cola.append(j)
    return dist


def _partir(pixeles: set[int], w: int) -> list[set[int]]:
    """Dos figuras pegadas (una sola zona): se parten por la columna (o la fila) más vacía del tercio central."""
    xs = [i % w for i in pixeles]
    ys = [i // w for i in pixeles]
    horizontal = (max(xs) - min(xs)) >= (max(ys) - min(ys))
    coord = (lambda i: i % w) if horizontal else (lambda i: i // w)
    a0, a1 = (min(xs), max(xs)) if horizontal else (min(ys), max(ys))
    cuenta: dict[int, int] = {}
    for i in pixeles:
        cuenta[coord(i)] = cuenta.get(coord(i), 0) + 1
    tercio = max(1, (a1 - a0) // 3)
    corte = min(range(a0 + tercio, a1 - tercio + 1), key=lambda k: (cuenta.get(k, 0), abs(k - (a0 + a1) / 2)))
    return [{i for i in pixeles if coord(i) <= corte}, {i for i in pixeles if coord(i) > corte}]


def separar(im: Image.Image, figuras: int = 2) -> list[Image.Image]:
    """Las figuras de una ilustración con fondo transparente (RGBA), en orden de lectura (de izquierda a derecha o
    de arriba abajo), cada una con su material y sin nada de las otras. Las figuras son las zonas más grandes; cada
    trozo suelto (un banco, una pesa, un cable) va con la figura que tiene más cerca. Las sombras sueltas (zonas sin
    nada oscuro) se quitan. Si dos figuras están pegadas, se parten por donde hay menos dibujo."""
    rgba = im.convert("RGBA")
    w, h = rgba.size
    if figuras <= 1:
        caja = rgba.getchannel("A").getbbox()
        return [rgba.crop(caja)] if caja else []
    f = max(1, -(-max(w, h) // LADO_MAPA))
    pw, ph = -(-w // f), -(-h // f)
    alfa = rgba.getchannel("A").point(lambda a: 255 if a > 24 else 0)
    mapa = alfa.resize((pw, ph), Image.BOX).point(lambda a: 255 if a > 0 else 0)
    mapa = mapa.filter(ImageFilter.MaxFilter(3))
    # lo oscuro (líneas y ropa): una zona sin nada oscuro es una sombra o un trozo de suelo
    gris = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    gris.alpha_composite(rgba)
    oscuro = gris.convert("L").point(lambda v: 255 if v < 150 else 0).resize((pw, ph), Image.BOX)
    oscuro = [v > 0 for v in _pixeles(oscuro)]
    etiqueta, zonas = _componentes(mapa)
    total = sum(z["n"] for z in zonas) or 1
    grupos: dict[int, set[int]] = {}
    for i, e in enumerate(etiqueta):
        if e:
            grupos.setdefault(e, set()).add(i)
    zonas = [z for z in zonas if z["n"] >= total * 0.002]  # motas sueltas fuera
    zonas = [z for z in zonas if any(oscuro[i] for i in grupos[min(z["ids"])])] or zonas  # sombras sueltas fuera
    zonas.sort(key=lambda z: -z["n"])
    if not zonas:
        return []
    if len(zonas) < figuras or zonas[figuras - 1]["n"] < zonas[0]["n"] * 0.15:
        # las figuras están pegadas: la zona grande se parte en dos
        semillas = _partir(grupos[min(zonas[0]["ids"])], pw)
        resto = zonas[1:]
    else:
        semillas = [set(grupos[min(z["ids"])]) for z in zonas[:figuras]]
        resto = zonas[figuras:]
    if resto:
        dist = [_distancias(s, pw, ph) for s in semillas]
        for z in resto:
            pix = grupos[min(z["ids"])]
            k = min(range(len(semillas)), key=lambda s: min(dist[s][i] for i in pix))
            semillas[k] |= pix
    centros = []
    for s in semillas:
        xs = [i % pw for i in s]
        ys = [i // pw for i in s]
        centros.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    eje = 0 if (max(c[0] for c in centros) - min(c[0] for c in centros)) >=         (max(c[1] for c in centros) - min(c[1] for c in centros)) else 1
    orden = sorted(range(len(semillas)), key=lambda k: centros[k][eje])
    salida = []
    for k in orden:
        dentro = Image.new("L", (pw, ph), 0)
        dentro.putdata([255 if i in semillas[k] else 0 for i in range(pw * ph)])
        mascara = dentro.resize((pw * f, ph * f), Image.NEAREST).crop((0, 0, w, h))
        figura = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        figura.paste(rgba, (0, 0), mascara)
        caja = figura.getchannel("A").getbbox()
        if caja:
            salida.append(figura.crop(caja))
    return salida


def sin_rojo(im: Image.Image) -> Image.Image:
    """Quita el rojo de los músculos (claro: blanco; oscuro: gris de línea): FLUX lo copiaría en el personaje."""
    rgb = im.convert("RGB")
    datos = []
    for r, g, b in _pixeles(rgb):
        if r - max(g, b) > 35:
            v = 252 if r > 150 else 70
            datos.append((v, v, v))
        else:
            datos.append((r, g, b))
    rgb.putdata(datos)
    return rgb


def sobre_blanco(figura: Image.Image, margen: float = 0.08) -> Image.Image:
    """La figura sobre fondo blanco con un margen alrededor."""
    w, h = figura.size
    m = int(max(w, h) * margen)
    lienzo = Image.new("RGBA", (w + 2 * m, h + 2 * m), (255, 255, 255, 255))
    lienzo.alpha_composite(figura.convert("RGBA"), (m, m))
    return lienzo.convert("RGB")


def indice_de_fase(e: Entrada, fase: int) -> int:
    """La figura (0 = la primera) que toca para la fase."""
    orden = (e.sf_orden or "ab").strip() or "ab"
    letra = orden[0] if int(fase) == 0 else orden[-1]
    return max(0, min(ord(letra) - ord("a"), max(1, e.sf_figuras) - 1))


def posicion_sf(raiz: Path, ejercicio: str, fase: int) -> Path | None:
    """La posición de la ilustración de Simply Fitness del ejercicio que toca para la fase (0 = inicio, 1 = final),
    sin rojo y sobre blanco. Se guarda en referencias/simplyfitness/posiciones/<slug>_<a|b>.png la primera vez."""
    e = entrada(raiz, ejercicio)
    if e is None or not e.simplyfitness:
        return None
    original = imagen_sf(raiz, e.simplyfitness)
    if original is None:
        return None
    i = indice_de_fase(e, fase)
    carpeta = Path(raiz) / CARPETA_SF / CARPETA_POSICIONES
    destino = carpeta / f"{e.simplyfitness}_{chr(ord('a') + i)}.png"
    if destino.is_file() and destino.stat().st_mtime >= original.stat().st_mtime:
        return destino
    with Image.open(original) as im:
        figuras = separar(im, max(1, e.sf_figuras))
    if not figuras:
        return None
    figura = figuras[min(i, len(figuras) - 1)]
    carpeta.mkdir(parents=True, exist_ok=True)
    sin_rojo(sobre_blanco(figura)).save(destino)
    return destino
