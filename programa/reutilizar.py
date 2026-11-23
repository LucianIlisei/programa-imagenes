"""Reutilizar imágenes en los canales de ejercicios (0.15.0, el creador, 23/11/2026: «no hace falta dibujar siempre: si
hay una imagen que queremos hacer y corresponde con alguna de la colección o de las aprobadas, se usa esa»).

- **Aprobadas:** al aprobar cualquier escena, su imagen se guarda tal cual (con su fondo y su rojo) en
  biblioteca-poses/<canal>/aprobadas/, con lo que la describe. Si una escena futura pide lo mismo (misma vista, fondo,
  músculo en rojo y encuadre; en las de ejercicio, el mismo ejercicio y fase; en las demás, una descripción casi igual),
  se pone esa imagen sin dibujar.
- **La colección** (coleccion/<nombre>/juez.jsonl, lo que vio el juez en cada imagen): una imagen igual con el mismo
  fondo y rojo se pone tal cual; igual con otro fondo u otro rojo, se dibuja copiando su postura; parecida, se usa como
  guía del gesto. Solo imágenes con un personaje, Blue tal cual (sin variantes) y que no sean malas.

El parecido entre textos: las palabras de los dos (sin las de siempre y con la raíz), pesando más las raras.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .archivos import ahora, escribir_json, escribir_seguro, leer_json

CARPETA_COLECCION = "coleccion"
CARPETA_APROBADAS = "aprobadas"
IGUAL = 0.75      # desde aquí, la misma imagen (se pone tal cual o se copia la postura)
PARECIDA = 0.5    # desde aquí, un gesto parecido (guía); se compara la acción principal de la escena
RARA = math.log(6)  # el peso de una palabra que sale en una de cada cinco imágenes
VISTAS_JUEZ = {"front": "frontal", "side": "lateral", "back": "espalda", "three_quarter": "tres_cuartos"}
VACIAS = set("""a an the and or of in on at to with without from for by his her its their he she it they them this that
these those is are be being very one two both each other into onto over under out off as than then there
while who whom which what when where just only also like so such same image picture blue muscular character figure man
humanoid person body standing stands stand view seen front side three quarter angle full drawn flat style plain""".split())
_CERCA = re.compile(r"tight close-up crop \(the rest of his body is outside the picture\) (?:of|from)\s*", re.IGNORECASE)
_OTRAS_FIGURAS = re.compile(r"mannequin|figures|\bmen\b|coach|people|crowd|friend|another|light gray (?:hand|arm)|"
                            r"gray featureless|two plain", re.IGNORECASE)


_MATERIAL = re.compile(r"dumbbell|barbell|\bbar\b|bench|machine|cable|kettlebell|plate|\bpad\b|rack", re.IGNORECASE)


def raiz(palabra: str) -> str:
    for fin in ("ing", "ed", "es", "s"):
        if len(palabra) > len(fin) + 3 and palabra.endswith(fin):
            return palabra[: -len(fin)]
    return palabra


def palabras(texto: str) -> set[str]:
    texto = _CERCA.sub("", texto or "").lower()
    return {raiz(p) for p in re.findall(r"[a-z]+", texto) if len(p) >= 3 and p not in VACIAS}


def nucleo(texto: str) -> str:
    """La acción principal de la escena: hasta la primera coma, dos puntos o punto y coma (sin el «close-up of»), y la
    frase siguiente si la primera tiene menos de 3 palabras que cuenten («tired, weakly curling…»)."""
    trozos = re.split(r"[,:;]", _CERCA.sub("", texto or ""))
    nucleo_ = trozos[0]
    for siguiente in trozos[1:]:
        if len(palabras(nucleo_)) >= 3:
            break
        nucleo_ += " " + siguiente
    return nucleo_


def encuadre_de_texto(texto: str) -> str:
    return "cerca" if re.search(r"close[- ]up|waist[- ]up|from the waist|upper body", texto or "", re.IGNORECASE) else "entero"


def con_otras_figuras(texto: str) -> bool:
    return bool(_OTRAS_FIGURAS.search(texto or ""))


def parecido(a: set[str], b: set[str], pesos: dict[str, float]) -> float:
    """0 (nada en común) a 1 (las mismas palabras), pesando más las palabras raras."""
    if not a or not b:
        return 0.0
    p = lambda ps: sum(pesos.get(x, 3.0) for x in ps)  # noqa: E731 (una palabra que no sale en la colección: rara)
    return p(a & b) / math.sqrt(p(a) * p(b))


def normal_rojo(texto: str) -> str:
    """«biceps», «Biceps », «the biceps» → «bicep»; vacío = sin rojo."""
    t = " ".join(re.findall(r"[a-z]+", (texto or "").lower()))
    t = re.sub(r"^(the|both)\s+", "", t)
    return raiz(t.split(" ")[0]) if t and " " not in t else t


@dataclass
class Imagen:
    ruta: Path
    descripcion: str
    vista: str
    encuadre: str      # «cerca», «entero» o «» (no se sabe)
    rojo: str          # normal_rojo del músculo en rojo, o «»
    fondo: str         # «crema» (liso claro) u «otro»
    palabras: set[str] = field(default_factory=set)


_INDICE: dict[str, tuple[float, list[Imagen], dict[str, float]]] = {}


def indice_coleccion(raiz_programa: Path) -> tuple[list[Imagen], dict[str, float]]:
    """Las imágenes válidas de todas las colecciones (coleccion/*/juez.jsonl) y el peso de cada palabra."""
    carpeta = Path(raiz_programa) / CARPETA_COLECCION
    ficheros = sorted(carpeta.glob("*/juez.jsonl")) if carpeta.is_dir() else []
    clave = str(carpeta)
    marca = sum(f.stat().st_mtime for f in ficheros)
    if clave in _INDICE and _INDICE[clave][0] == marca:
        return _INDICE[clave][1], _INDICE[clave][2]
    imagenes: list[Imagen] = []
    for jsonl in ficheros:
        malas = set()
        ficha = jsonl.parent / "ficha.csv"
        if ficha.is_file():
            with open(ficha, encoding="utf-8-sig", newline="") as f:
                malas = {r.get("original", "") for r in csv.DictReader(f, delimiter=";") if r.get("veredicto") == "mala"}
        for linea in jsonl.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            r = d.get("respuesta") or {}
            archivo = str(d.get("archivo") or "")
            ruta = jsonl.parent / "imagenes" / archivo
            if (not archivo or archivo in malas or r.get("characters") != 1 or r.get("same_character") is False
                    or str(r.get("variant") or "standard") not in ("standard", "")
                    or r.get("kind") not in ("pose", "scene", "exercise") or r.get("problems")
                    or not str(r.get("description") or "").strip() or not ruta.is_file()):
                continue
            encuadre = {"close_up": "cerca", "upper_body": "cerca", "full_body": "entero"}.get(str(r.get("framing")), "")
            imagenes.append(Imagen(ruta, str(r["description"]).strip(), VISTAS_JUEZ.get(str(r.get("view")), ""), encuadre,
                                   normal_rojo(str(r.get("red_muscle") or "")),
                                   "crema" if r.get("background") in ("plain_light", None, "") else "otro",
                                   palabras(str(r["description"]))))
    n = max(1, len(imagenes))
    df: dict[str, int] = {}
    for im in imagenes:
        for p in im.palabras:
            df[p] = df.get(p, 0) + 1
    pesos = {p: math.log(1 + n / c) for p, c in df.items()}
    _INDICE[clave] = (marca, imagenes, pesos)
    return imagenes, pesos


@dataclass
class Hallazgo:
    ruta: Path
    modo: str          # «tal_cual» (se pone sin dibujar), «exacta» (se copia la postura) o «parecida» (guía)
    parecido: float
    descripcion: str
    origen: str        # «coleccion» o «aprobada»


def de_la_coleccion(raiz_programa: Path, escena_en: str, vista: str, fondo: str, rojo: str) -> Hallazgo | None:
    """La imagen de la colección que mejor encaja con la escena (personaje solo, sin otras figuras), o None."""
    if con_otras_figuras(escena_en):
        return None
    imagenes, pesos = indice_coleccion(raiz_programa)
    mias, encuadre, rojo_n = palabras(nucleo(escena_en)), encuadre_de_texto(escena_en), normal_rojo(rojo)
    material = {m.lower() for m in _MATERIAL.findall(escena_en or "")}
    mejor: tuple[float, Imagen] | None = None
    for im in imagenes:
        if im.vista != vista or (im.encuadre and im.encuadre != encuadre):
            continue
        if material and not any(m in im.descripcion.lower() for m in material):
            continue  # 0.15.5: la escena lleva material y la imagen no (BG11-032: una silla para un banco Scott)
        comun = mias & im.palabras
        if not comun or (len(comun) < 2 and max(pesos.get(x, 3.0) for x in comun) < RARA):
            continue  # dos palabras en común, o una poco común (sale en menos de una de cada cinco imágenes)
        s = parecido(mias, im.palabras, pesos) - (0.05 if im.rojo and im.rojo != rojo_n else 0)
        if mejor is None or s > mejor[0]:
            mejor = (s, im)
    if mejor is None or mejor[0] < PARECIDA:
        return None
    s, im = mejor
    if s >= IGUAL:
        mismo = im.fondo == fondo and im.rojo == rojo_n
        return Hallazgo(im.ruta, "tal_cual" if mismo else "exacta", round(s, 2), im.descripcion, "coleccion")
    return Hallazgo(im.ruta, "parecida", round(s, 2), im.descripcion, "coleccion")


# --------------------------------------------------------------------------
# Aprobadas
# --------------------------------------------------------------------------
def carpeta_aprobadas(carpeta_canal: Path) -> Path:
    return Path(carpeta_canal) / CARPETA_APROBADAS


def clave_fondo(fondo_escena: str, fondo_estilo: str) -> str:
    """El fondo que de verdad lleva la imagen: el de la escena o, si no dice, el del estilo (sin fondo: crema)."""
    f = " ".join((fondo_escena or "").split())
    if f.lower() in ("crema", "cream", "plain"):
        return "crema"
    return (f or fondo_estilo or "crema").strip().lower()


def guardar_aprobada(carpeta_canal: Path, imagen: Path, datos: dict) -> Path:
    """Copia la imagen aprobada tal cual a aprobadas/ con lo que la describe (escena_en, vista, fondo, rojo, encuadre,
    modo, ejercicio, fase, episodio, id). Si ya estaba la misma (de la misma escena), la sustituye."""
    carpeta = carpeta_aprobadas(carpeta_canal)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{_nombre_aprobada(datos.get('episodio', ''), datos.get('id', ''))}{imagen.suffix.lower() or '.png'}"
    escribir_seguro(destino, imagen.read_bytes())
    escribir_json(destino.with_suffix(".json"), {**datos, "archivo_origen": imagen.name, "fecha": ahora()})
    return destino


def _nombre_aprobada(episodio: str, id_: str) -> str:
    origen = f"{episodio}:{id_}"
    return re.sub(r"[^a-z0-9]+", "-", origen.lower()).strip("-") + "-" + hashlib.sha1(origen.encode()).hexdigest()[:6]


def quitar_aprobada(carpeta_canal: Path, episodio: str, id_: str) -> list[Path]:
    """0.15.4: al quitar la aprobación de una escena, su imagen sale del banco (si no, se seguía reutilizando en otros
    episodios: bg11-003). No se borra: pasa a aprobadas/quitadas/. Devuelve lo movido."""
    carpeta = carpeta_aprobadas(carpeta_canal)
    nombre = _nombre_aprobada(episodio, id_)
    movidos = []
    for ruta in sorted(carpeta.glob(f"{nombre}.*")) if carpeta.is_dir() else []:
        destino = carpeta / "quitadas" / ruta.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        ruta.replace(destino)
        movidos.append(destino)
    return movidos


def aprobada_igual(carpeta_canal: Path, escena_en: str, vista: str, fondo: str, rojo: str, modo: str = "personaje",
                   ejercicio: str = "", fase: int | None = None, pesos: dict[str, float] | None = None) -> Hallazgo | None:
    """La aprobada que muestra lo mismo que pide la escena (se pone tal cual), o None. De ejercicio: el mismo
    ejercicio, fase, vista, fondo y rojo. De personaje: misma vista, fondo, rojo y encuadre y una descripción casi igual."""
    carpeta = carpeta_aprobadas(carpeta_canal)
    if not carpeta.is_dir():
        return None
    mias, encuadre, rojo_n = palabras(escena_en), encuadre_de_texto(escena_en), normal_rojo(rojo)
    mejor: tuple[float, str, Path, str] | None = None
    for meta_ruta in carpeta.glob("*.json"):
        m = leer_json(meta_ruta)
        ruta = next((meta_ruta.with_suffix(s) for s in (".png", ".jpg", ".jpeg", ".webp") if meta_ruta.with_suffix(s).is_file()), None)
        if not m or ruta is None:
            continue
        if m.get("vista") != vista or m.get("fondo") != fondo or normal_rojo(m.get("zona_roja", "")) != rojo_n:
            continue
        if modo == "ejercicio" and ejercicio:
            if m.get("ejercicio") != ejercicio or int(m.get("fase") or 0) != int(fase or 0):
                continue
            s = 1.0
        else:
            if m.get("ejercicio") or m.get("encuadre", encuadre_de_texto(m.get("escena_en", ""))) != encuadre:
                continue
            s = parecido(mias, palabras(m.get("escena_en", "")), pesos or {})
            if s < IGUAL:
                continue
        if mejor is None or (s, str(m.get("fecha", ""))) > (mejor[0], mejor[1]):
            mejor = (s, str(m.get("fecha", "")), ruta, str(m.get("escena_en", "")))
    if mejor is None:
        return None
    return Hallazgo(mejor[2], "tal_cual", round(mejor[0], 2), mejor[3], "aprobada")
