"""Canales de ejercicios con ComfyUI (desde la 0.10): un personaje de referencia (en cuatro vistas),
la pose de Free Exercise DB y el músculo que trabaja en rojo plano. Gratis: todo pasa en ComfyUI.

Un episodio es de este tipo si su carpeta tiene «estilo-ejercicios.toml» (en vez de
bloques-prompt.toml). Su estilo es ese archivo más refs/personaje-<vista>.png. Las zonas rojas
salen de «musculos.toml» y las frases para reescribir prompts de «juez-reglas.toml» (los dos en la
raíz, comunes a todos los canales).

Por cada escena (generar_escena_ejercicio):
  1. N semillas con la POSE y sin rojo: referencia del personaje en la vista pedida («image 1») y la pose
     («image 2»: la de la biblioteca del canal si hay una aprobada; si no, la foto de Free Exercise DB).
     Cada tanda (cada vez que se genera la escena) tiene sus semillas: regenerar da otras candidatas.
  2. Si la escena lleva músculo, se pinta de rojo. Por defecto (pintado = "puntos", 0.10.1), DWPose da los
     puntos del cuerpo y pintar.py pinta la zona de musculos.toml. Con pintado = "flux" (el modo antiguo),
     una segunda pasada de FLUX sobre cada una: «recolor only <zona>».
  3. Juez de píxeles (barato) a todas; juez visual (Qwen3-VL) a las que pasan lo crítico.
  4. Se queda la mejor que pasa todo lo crítico. Si ninguna, se reescribe el prompt con las reglas y
     los fallos y se repite (como mucho `rondas` veces). Si aun así no hay ninguna, se usa la de más
     nota y la escena va a la Redo list para que la mire el creador.
  5. Pasada de manos (0.10.3, manos.py): si el ejercicio lleva material y la biblioteca del canal tiene una
     mano para ese material, se rehacen las manos de la elegida mirando esa mano, y se vuelve a pintar.
     Desde la 0.10.4 también cuando no pasa ninguna (sobre la de más nota), y el juez la vuelve a mirar.
     Desde la 0.10.5, antes el juez mira cada mano de cerca (mirar_manos): de frente y de lado, si en las dos
     se ven los dedos y 1 o 2 pesas, ya están bien y no se rehacen. De espaldas, o si el juez ve la palma
     mal, se rehacen siempre.
Todas las candidatas se guardan en imagenes/candidatas/ (nunca se borran) y el informe de cada escena
en juez/<id>.json; juez/informe.csv resume todas.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import VERSION
from .archivos import ahora, escribir_json, escribir_seguro, leer_json, registro_de, siguiente_correccion, siguiente_variante
from .comfy import CERROJO, ClienteComfy, ErrorComfy, Hecha, Salida
from .config import Config
from .ejercicios import BaseEjercicios, ErrorEjercicios
from .escenas import Fila
from .gemini import Resultado
from . import catalogo, reutilizar, manos, pintar
from .juez import pixeles, visual
from .prompts import ErrorBloques

ARCHIVO_ESTILO = "estilo-ejercicios.toml"
VISTAS = ("frontal", "lateral", "espalda", "tres_cuartos")
MODOS = ("ejercicio", "personaje")
POSICIONES = ("left", "center", "right")
POSICION_EN = {
    "left": "Character on the left third of the image, empty space on the right.",
    "center": "Character centered.",
    "right": "Character on the right third of the image, empty space on the left.",
}
VERSION_JUEZ = 1
# Avisos que no impiden quedarse con una candidata en el modo una a una (0.10.11): con tus imágenes de referencia
# salen casi siempre (línea de suelo, la máquina o el banco) y por ellos se dibujaban las 4 (bg06, 20/11/2026).
AVISOS_DE_FONDO = {"fondo_limpio", "sobra_algo"}


class ErrorEstilo(ErrorBloques):
    """El estilo de ejercicios falta o está mal (es un ErrorBloques: la web ya sabe enseñarlo)."""


# --------------------------------------------------------------------------
# Estilo del canal, músculos y reglas
# --------------------------------------------------------------------------
# Con una pose de la biblioteca del canal (0.10.2): «image 2» es un dibujo aprobado del mismo personaje y estilo.
# Probado el 17/11/2026 con la elevación lateral: con la foto de Free Exercise DB salían los brazos por encima de
# los hombros en 12 de 12; con un dibujo aprobado como referencia, a la altura de los hombros en 4 de 4.
BIBLIOTECA_POR_DEFECTO = ("{vista}. Draw the character from image 1 in exactly the same pose and framing as the character "
                          "in image 2: {escena}. Keep the character from image 1 exactly: {personaje}. {material} Keep the "
                          "flat 2D vector art style of image 1: {estilo}. {posicion} No text.")
MATERIAL_POR_DEFECTO = ("Draw only the equipment the person in image 2 is holding or using, in the same flat style "
                        "(dumbbells as black hexagonal dumbbells); do not add any other equipment or furniture.")
# Sin nombrar «dumbbell»: con FLUX, nombrar lo que no se quiere lo dibuja (bg01, 16/11/2026).
SIN_MATERIAL_POR_DEFECTO = "His hands hold nothing at all, and the picture has no gym equipment of any kind."
# Con una imagen de la colección del canal de otra vista u otra fase (0.10.6): de ella, el personaje, el material y
# cómo se agarra; la pose y la cámara, las del texto (si se copia la pose exacta, en un jalón que pide la barra abajo
# salen los brazos arriba).
COLECCION_SUELTA_POR_DEFECTO = (
    "{vista}. Draw the character from image 1 doing this exercise: {escena}. Image 2 shows this same character doing "
    "this same exercise in the channel's own drawing style: copy from it how the character, the equipment and the grip "
    "look, but follow exactly the pose and the camera view written here. Keep the character from image 1 exactly: "
    "{personaje}. {material} Keep the flat 2D vector art style of image 1: {estilo}. {posicion} No text.")
# Con una imagen de un ejercicio PARECIDO (no hay ninguna del mismo, 0.10.6): de ella, solo el personaje y el dibujo.
COLECCION_PARECIDA_POR_DEFECTO = (
    "{vista}. Draw the character from image 1 doing this exercise: {escena}. Image 2 shows the same character doing a "
    "similar exercise in the channel's own drawing style: use it only for how the character and the drawing look; the "
    "exercise, the equipment, the pose and the camera view are exactly the ones written here. Keep the character from "
    "image 1 exactly: {personaje}. {material} Keep the flat 2D vector art style of image 1: {estilo}. {posicion} No text.")
# Cómo es cada material (0.10.7). La frase «material» del estilo decía «(dumbbells as black hexagonal dumbbells)» en
# todos los ejercicios, y FLUX ponía pesas hexagonales en la barra del jalón y una mancuerna en el goblet squat que
# pedía kettlebell (bg05, 19/11/2026). Ahora ese paréntesis se cambia por el del material del ejercicio (el
# «equipment» de Free Exercise DB). Con mancuernas pide además dos pesas por mancuerna: salían tres.
PARENTESIS_MANCUERNAS = "(dumbbells as black hexagonal dumbbells)"
ASPECTO_MATERIAL = {
    "dumbbell": "(black hexagonal dumbbells, each with exactly two weights, one on each side of the fist)",
    # sin «on both ends» ni «long»: de lado, FLUX enseñaba los dos extremos y ponía la barra atravesada (bg05, 19/11/2026)
    "barbell": "(a barbell with round black weight plates)",
    "e-z curl bar": "(a short zigzag metal curl bar with round black weight plates on both ends)",
    # sin «not a dumbbell» (nombrarlo lo dibuja); con el asa marcada: sin ella salía una bola sin asa clara (bg06, 21/11/2026)
    "kettlebells": "(a black kettlebell: a round iron ball with a thick arched handle on top, the hands wrapped around the handle)",
    "cable": "(the cable machine; the handle or bar on the cable is plain metal with no weights on it)",
    "machine": "(the gym machine itself)",
    "bands": "(a resistance band)",
}


def aspecto_material(texto: str, equipo: str) -> str:
    """La frase {material} con el paréntesis de las mancuernas cambiado por el del material del ejercicio (o quitado
    si es otro). Si el estilo trae otra frase, no se toca."""
    if PARENTESIS_MANCUERNAS not in texto:
        return texto
    nuevo = ASPECTO_MATERIAL.get((equipo or "").strip().lower(), "")
    texto = texto.replace(PARENTESIS_MANCUERNAS, nuevo)
    return " ".join(texto.replace(" ;", ";").replace(" ,", ",").split())


# {material} con una imagen de otro ejercicio: el material sale del texto, no de «image 2»
MATERIAL_DEL_TEXTO = ("Draw only the equipment named in this description, in the same flat style (dumbbells as black "
                      "hexagonal dumbbells); do not add any other equipment or furniture.")
# Con una imagen de la colección que lleva otro material que la escena (un peso muerto con mancuernas para uno con barra)
OTRO_MATERIAL = "The equipment is the one written here, not the one in image 2."
# Las imágenes de la colección suelen llevar el músculo en rojo: el rojo lo pone luego el programa.
# 0.11.3: con la ilustración (o la foto) de otra persona como «image 2», el modelo copiaba su cuerpo: con la de una
# mujer, el personaje salía con cuerpo de mujer (BG08-013). La frase va en positivo (nombrar lo que no se quiere lo dibuja).
CUERPO_EN = {"hombre": "male", "mujer": "female"}
SOLO_LA_POSE = {
    "hombre": ("Only the pose comes from image 2: the body is always the man from image 1, with his broad flat muscular "
               "chest, wide shoulders, straight waist and narrow hips."),
    "mujer": "Only the pose comes from image 2: the body is always the woman from image 1.",
}
# 0.15.1: en positivo; nombrar el pelo y la ropa para quitarlos los dibujaba (BG11-033 con pelo negro y pantalón azul)
NO_COPIAR_CUERPO = ("From image 2 take only the pose and the equipment: everything else about him stays exactly as in image "
                    "1: his smooth bald blue head, his broad bare blue chest (shirtless), his dark gray shorts and his bare "
                    "blue feet.")
SIN_ROJO_DE_LA_REFERENCIA = "Ignore any red color on the character in image 2: his whole body stays blue."


@dataclass
class Estilo:
    carpeta: Path
    fecha: str
    canal: str
    personaje: str
    estilo: str
    vistas: dict[str, str]
    referencias: dict[str, Path]
    plantilla_ejercicio: str
    plantilla_personaje: str
    plantilla_pintar: str
    plantilla_rojo_una_pasada: str
    ancho: int = 1344
    alto: int = 768
    pasos: int = 4
    dos_pasadas: bool = True
    # «puntos»: DWPose da el cuerpo y el programa pinta el músculo (0.10.1). «flux»: la segunda pasada antigua,
    # una edición de FLUX con «Recolor only…» (pinta brazos y piernas enteros: solo para comparar).
    pintado: str = "puntos"
    semillas: int = 4
    rondas: int = 3
    juez_visual: bool = True
    correcciones: list[str] = field(default_factory=list)
    # {material} de la plantilla «ejercicio»: con material (mancuernas…) o sin nada («body only»)
    plantilla_biblioteca: str = ""  # «image 2» es una imagen aprobada del canal (vacía = BIBLIOTECA_POR_DEFECTO)
    plantilla_material: str = MATERIAL_POR_DEFECTO
    plantilla_sin_material: str = SIN_MATERIAL_POR_DEFECTO
    # Pasada de manos (0.10.3): rehace las manos que sujetan material mirando la mano de la biblioteca
    pasada_manos: bool = True
    plantilla_manos: str = ""  # vacía = manos.PROMPT_POR_DEFECTO
    # Antes de la pasada, el juez mira cada mano de cerca y, si ya está bien, no se rehace (0.10.5)
    mirar_manos: bool = True
    # «image 2» de la colección del canal (coleccion/<nombre>/ordenadas/ejercicios/, 0.10.6) si no hay pose en la
    # biblioteca: «coleccion» = qué carpeta de coleccion/ (vacío = todas); usar_coleccion = false, solo la foto
    usar_coleccion: bool = True
    coleccion: str = ""
    # pintar_musculo = false (0.10.7, el creador: «a partir de ahora dame sin pintados»): no se pinta el músculo y
    # el juez exige que no haya nada rojo (así caen también las que copian el rojo de la referencia)
    pintar_musculo: bool = True
    # una_a_una = true (0.10.10): dibuja una candidata, la juzga y, si saca 100, se queda con ella sin dibujar más; si
    # no, la siguiente (hasta «semillas»). Más rápido cuando sale bien a la primera; cada vuelta cambia de modelo
    una_a_una: bool = False
    # contar_miembros (0.10.11): el juez cuenta manos, pies, brazos y piernas en una pregunta aparte (unos 4 s más por
    # candidata); más de dos por personaje, o «miembros de más», suspende
    contar_miembros: bool = True
    plantilla_coleccion_suelta: str = ""  # vacía = COLECCION_SUELTA_POR_DEFECTO
    plantilla_coleccion_parecida: str = ""  # vacía = COLECCION_PARECIDA_POR_DEFECTO
    # sexo = "hombre" o "mujer" (0.11.3): el personaje es siempre así. Con una referencia de otra persona, el prompt
    # pide solo la pose (SOLO_LA_POSE) y el juez suspende la imagen si ve el otro cuerpo. Vacío = no se mira.
    sexo: str = ""
    # flujo = "simple" (0.12, el creador: «hay cosas que hacen que empeoren»): 4 candidatas de golpe, una ronda, sin
    # pasada de manos; «image 2» solo de su personaje (el mismo ejercicio, sin rojo), de referencias/<canal>/ o de una
    # ilustración de Simply Fitness de su mismo sexo (si no, solo el texto); prompt corto sin frases añadidas.
    simple: bool = False
    # modelo = "qwen" (0.13): Qwen-Image-Edit-2511 en vez de FLUX.2 klein 4B para dibujar, corregir y arreglar zonas
    # (comfy.flujo_qwen); 8 pasos si no se dice otra cosa. El juez sigue siendo el mismo.
    modelo: str = "flux"
    # acelerador = false (0.13.1, solo con Qwen): sin el acelerador Lightning, la calidad completa de la plantilla
    # (40 pasos y cfg 4 si no se dice otra cosa). Para la gráfica alquilada: mucho más lento.
    acelerador: bool = True
    # [referencias] mancuerna = "refs/mancuerna.png" (0.13.6, el creador: «que dibuje mejor la mancuerna»): en el flujo
    # simple, una mancuerna de muestra como última imagen en las escenas con mancuernas (mancuerna_de).
    ref_mancuerna: Path | None = None
    # 0.14.0 (el creador, 23/11/2026: «el fondo en el programa»): el fondo de las escenas que no piden otro (la columna
    # «fondo» del CSV vacía), en inglés, y si hay, una imagen de ese fondo ([referencias] fondo) para que salga igual.
    fondo: str = ""
    ref_fondo: Path | None = None
    # repaso_mancuernas = true (0.15.1, el creador, 23/11/2026: «arreglar bugs de mancuernas»): tras dibujar una escena con
    # mancuernas, Qwen la retoca tocando solo las mancuernas (y que la cara quede lisa); la de antes queda de candidata
    repaso_mancuernas: bool = False
    # pasos_manos = 40 (0.15.7, el creador, 23/11/2026: «la de 40 pasos es la única que está bien»): las escenas en las
    # que sujeta algo (barra, mancuernas) se dibujan con esos pasos y sin el acelerador; con 8 pasos, las manos salían
    # como bultos, sin pulgar. Unos 4 min por imagen en la L40S en vez de 15-25 s. 0 = como las demás.
    pasos_manos: int = 0
    # ilustraciones = false (0.15.10, el creador, 24/11/2026: «sin referencia de ejercicio; como mucho, imágenes anteriores
    # o aprobadas»): ni Simply Fitness ni las ilustraciones de fuera como «image 2»; la pose sale del texto, o de una
    # imagen de su propio personaje (biblioteca de poses, colección del canal, aprobadas). Con ellas, Qwen copiaba su
    # tamaño, su pelo, su ropa y su encuadre (BG11-020, 022, 030).
    ilustraciones: bool = True
    # afinar_pesas = 0.5 (0.15.11, el creador, 24/11/2026: «8 pasos en todas, y en las de las pesas, una pasada media»):
    # en las escenas con pesas, tras dibujar a 8 pasos, una pasada sobre la misma imagen con pasos_afinado pasos sin
    # acelerador que redibuja la mitad (denoise): la pose y el fondo se quedan y las manos se cierran sobre el mango
    # (BG11-020). 0 = sin pasada. A 40 pasos, los planos enteros perdían la composición (020, 022, 030, 033).
    afinar_pesas: float = 0.0
    # afinar_mancuernas = 0.5 (0.16.3, el creador, 24/11/2026: «si hay mancuernas, más pasos, solo por las manos, que
    # sujete bien las mancuernas»): la misma pasada de afinado, solo en las escenas con mancuernas, con una frase más
    # sobre las manos (MANOS_AFINADO)
    afinar_mancuernas: float = 0.0
    # coleccion_igual = true (0.16.3, el creador: «busca también en la colección de Blue Gains»): aunque la colección no
    # guíe el dibujo (usar_coleccion = false), una imagen suya que muestra lo mismo se pone tal cual, sin dibujar
    coleccion_igual: bool = True
    # coleccion_cualquiera = true (0.16.6, el creador: «siempre busca en la colección si hay algo que haga el
    # ejercicio; si no es así, se genera»): si no hay una imagen de la colección en la misma vista y fase, sin rojo,
    # vale cualquiera del ejercicio (la más parecida primero) antes de dibujar
    coleccion_cualquiera: bool = False
    # rojo_solo_cerca = true (0.16.4, el creador, 24/11/2026: «sí, en rojo», como en el vídeo de gemelos): con
    # pintar_musculo, el músculo va en rojo solo en los primeros planos; si el CSV no trae zona_roja, sale del texto
    # (musculo_de_texto). En los planos enteros, todo azul.
    rojo_solo_cerca: bool = False
    pasos_afinado: int = 40
    # 0.16.0 (el creador, 24/11/2026: el estilo del vídeo de gemelos de Blue Gains, «sin fondo, que no ocupe toda la
    # pantalla»): posicion = dónde va el personaje si el CSV no lo dice (left, center o right); composicion = una frase
    # en inglés con su tamaño en la imagen (no en los primeros planos)
    posicion: str = ""
    composicion: str = ""
    # recortar = true (0.16.1): al exportar, cada imagen sale también sin el fondo crema (<id>_sinfondo.png, PNG
    # transparente) para que la edición ponga el fondo
    recortar: bool = False


def es_de_ejercicios(carpeta: Path) -> bool:
    return (Path(carpeta) / ARCHIVO_ESTILO).is_file()


NOMBRE_MODELO = {"flux": "FLUX.2 klein 4B (ComfyUI)", "qwen": "Qwen-Image-Edit-2511 (ComfyUI)"}


def _modelo_de(gen: dict) -> str:
    return "qwen" if str(gen.get("modelo", "")).strip().lower() in ("qwen", "qwen-image-edit", "qwen_image_edit") else "flux"


def cargar_estilo(carpeta: Path) -> Estilo:
    ruta = Path(carpeta) / ARCHIVO_ESTILO
    try:
        d = tomllib.loads(ruta.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise ErrorEstilo(f"Falta {ARCHIVO_ESTILO} en {Path(carpeta).name}.") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ErrorEstilo(f"{ARCHIVO_ESTILO} tiene un error de formato: {exc}") from exc
    faltan = [k for k in ("personaje", "estilo") if not str(d.get(k, "")).strip()]
    pl = d.get("plantillas") or {}
    faltan += [f"plantillas.{k}" for k in ("ejercicio", "personaje", "pintar", "rojo_una_pasada") if not str(pl.get(k, "")).strip()]
    if faltan:
        raise ErrorEstilo(f"A {ARCHIVO_ESTILO} le falta: {', '.join(faltan)}.")
    refs = d.get("referencias") or {}
    gen = d.get("generacion") or {}
    vistas = {**{"frontal": "Front view, full body", "lateral": "Side profile view, full body",
                 "espalda": "Back view, full body", "tres_cuartos": "Three-quarter front view, full body"},
              **(d.get("vistas") or {})}
    e = Estilo(
        carpeta=Path(carpeta), fecha=str(d.get("fecha", "")), canal=str(d.get("canal", "")),
        personaje=" ".join(str(d["personaje"]).split()), estilo=" ".join(str(d["estilo"]).split()),
        vistas=vistas,
        referencias={v: Path(carpeta) / refs.get(v, f"refs/personaje-{v}.png") for v in VISTAS},
        ref_mancuerna=(Path(carpeta) / str(refs["mancuerna"])) if refs.get("mancuerna") else None,
        fondo=" ".join(str(d.get("fondo", "")).split()),
        repaso_mancuernas=bool(gen.get("repaso_mancuernas", False)),
        pasos_manos=max(0, int(gen.get("pasos_manos", 0))),
        ilustraciones=bool(gen.get("ilustraciones", True)),
        afinar_pesas=max(0.0, min(1.0, float(gen.get("afinar_pesas", 0.0)))),
        afinar_mancuernas=max(0.0, min(1.0, float(gen.get("afinar_mancuernas", 0.0)))),
        coleccion_igual=bool(gen.get("coleccion_igual", True)),
        coleccion_cualquiera=bool(gen.get("coleccion_cualquiera", False)),
        rojo_solo_cerca=bool(gen.get("rojo_solo_cerca", False)),
        pasos_afinado=max(1, int(gen.get("pasos_afinado", 40))),
        posicion=str(d.get("posicion", "") or "").strip().lower(),
        composicion=" ".join(str(d.get("composicion", "") or "").split()),
        recortar=bool(d.get("recortar", False)),
        ref_fondo=(Path(carpeta) / str(refs["fondo"])) if refs.get("fondo") else None,
        plantilla_ejercicio=" ".join(str(pl["ejercicio"]).split()),
        plantilla_personaje=" ".join(str(pl["personaje"]).split()),
        plantilla_pintar=" ".join(str(pl["pintar"]).split()),
        plantilla_rojo_una_pasada=" ".join(str(pl["rojo_una_pasada"]).split()),
        ancho=int(gen.get("ancho", 1344)), alto=int(gen.get("alto", 768)),
        pasos=int(gen.get("pasos", (8 if gen.get("acelerador", True) else 40) if _modelo_de(gen) == "qwen" else 4)),
        modelo=_modelo_de(gen), acelerador=bool(gen.get("acelerador", True)),
        dos_pasadas=bool(gen.get("dos_pasadas", True)),
        pintado="flux" if str(gen.get("pintado", "puntos")).strip().lower() == "flux" else "puntos",
        semillas=max(1, min(12, int(gen.get("semillas", 4)))),
        rondas=max(1, min(5, int(gen.get("rondas", 3)))), juez_visual=bool(gen.get("juez_visual", True)),
        correcciones=[str(x) for x in d.get("correcciones", [])],
        plantilla_biblioteca=" ".join(str(pl.get("biblioteca") or BIBLIOTECA_POR_DEFECTO).split()),
        plantilla_material=" ".join(str(pl.get("material") or MATERIAL_POR_DEFECTO).split()),
        plantilla_sin_material=" ".join(str(pl.get("sin_material") or SIN_MATERIAL_POR_DEFECTO).split()),
        pasada_manos=bool(gen.get("pasada_manos", True)),
        plantilla_manos=" ".join(str(pl.get("manos") or "").split()),
        mirar_manos=bool(gen.get("mirar_manos", True)),
        usar_coleccion=bool(gen.get("usar_coleccion", True)),
        pintar_musculo=bool(gen.get("pintar_musculo", True)),
        una_a_una=bool(gen.get("una_a_una", False)),
        contar_miembros=bool(gen.get("contar_miembros", True)),
        coleccion=str(gen.get("coleccion", "")).strip(),
        plantilla_coleccion_suelta=" ".join(str(pl.get("coleccion_suelta") or COLECCION_SUELTA_POR_DEFECTO).split()),
        plantilla_coleccion_parecida=" ".join(str(pl.get("coleccion_parecida") or COLECCION_PARECIDA_POR_DEFECTO).split()),
        sexo=str(d.get("sexo", "")).strip().lower() if str(d.get("sexo", "")).strip().lower() in CUERPO_EN else "",
        simple=str(gen.get("flujo", "")).strip().lower() == "simple",
    )
    if e.simple:  # tú eliges entre las 4: sin una a una, sin rondas que alargan el prompt y sin rehacer las manos
        e.una_a_una, e.rondas, e.pasada_manos, e.mirar_manos = False, 1, False, False
    return e


@dataclass
class Musculo:
    clave: str
    nombre: str
    zonas: dict[str, str]
    manchas: dict[str, int]
    rojo_max: float | None
    fuentes: list[str]


def cargar_musculos(ruta: Path) -> dict[str, Musculo]:
    if not Path(ruta).is_file():
        return {}
    d = tomllib.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    salida = {}
    for clave, v in d.items():
        if not isinstance(v, dict):
            continue
        salida[clave] = Musculo(
            clave=clave, nombre=str(v.get("nombre", clave)),
            zonas={k: " ".join(str(v[k]).split()) for k in VISTAS if v.get(k)},
            manchas={k: int(n) for k, n in (v.get("manchas") or {}).items()},
            rojo_max=float(v["rojo_max"]) if "rojo_max" in v else None,
            fuentes=[str(x) for x in v.get("fuentes", [])],
        )
    return salida


# Las frases de los checks que trae el programa (0.10.5): valen hasta que juez-reglas.toml tenga la suya.
REGLAS_POR_DEFECTO = {
    "personajes": {"pasada": 1, "frase": "Only ONE character in the whole image: no second figure, no copy of him."},
    "mancuernas": {"pasada": 1, "frase": "At most one dumbbell in each hand and no other dumbbells anywhere in the "
                                         "image."},
    "cuerpo": {"pasada": 1, "frase": "Draw exactly the same body as the character in image 1, with the same chest, "
                                     "shoulders, waist and hips."},
}


def cargar_reglas(ruta: Path) -> dict[str, dict]:
    if not Path(ruta).is_file():
        return dict(REGLAS_POR_DEFECTO)
    d = tomllib.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    return {**REGLAS_POR_DEFECTO, **{k: v for k, v in d.items() if isinstance(v, dict) and v.get("frase")}}


def checks_del_episodio(carpeta: Path) -> dict[str, dict]:
    """checks-epNN.json (opcional, lo entrega el chat con el CSV): {id: {checks}}."""
    for ruta in sorted(Path(carpeta).glob("checks*.json")):
        d = leer_json(ruta)
        if isinstance(d, dict):
            return {str(k).upper(): v for k, v in d.items() if isinstance(v, dict)}
    return {}


def base_de(cfg: Config) -> BaseEjercicios:
    return BaseEjercicios(cfg.raiz / "ejercicios")


# --------------------------------------------------------------------------
# Una escena
# --------------------------------------------------------------------------
@dataclass
class Escena:
    fila: Fila
    vista: str
    ejercicio: str
    fase: int
    musculo: Musculo | None
    zona: str
    posicion: str
    checks: dict
    ref_personaje: Path
    foto: Path | None
    avisos: list[str] = field(default_factory=list)
    biblioteca: Path | None = None  # pose aprobada antes (biblioteca-poses/<canal>/), en vez de la foto
    equipo: str = ""  # el «equipment» de Free Exercise DB («dumbbell», «body only»…)
    coleccion: Path | None = None  # si no hay biblioteca: una imagen de la colección del canal (0.10.6)
    coleccion_modo: str = ""  # «exacta» (se copia la pose), «suelta» (otra vista o fase) o «parecida» (otro ejercicio)
    coleccion_de: str = ""  # el ejercicio de esa imagen
    coleccion_mismo_material: bool = True  # la imagen lleva el material de la escena (según juez.jsonl)
    frase: str = ""  # la frase propia del ejercicio en el catálogo (0.11.3)
    persona_ref: str = ""  # quién sale en la ilustración de Simply Fitness: «hombre» o «mujer» (0.11.3)
    # 0.15.0: en las escenas sin ejercicio, una imagen de la colección con el mismo gesto («exacta»: se copia la postura;
    # «tal_cual»: igual hasta en el fondo y el rojo, la pone el banco sin dibujar) o parecido («parecida»: guía)
    gesto: Path | None = None
    gesto_modo: str = ""
    gesto_desc: str = ""


def escena_de(ep, cfg: Config, estilo: Estilo, musculos: dict[str, Musculo], fila: Fila,
              checks_ep: dict | None = None, base: BaseEjercicios | None = None, bajar: bool = False) -> Escena:
    avisos: list[str] = []
    vista = (fila.vista or "frontal").strip().lower().replace(" ", "_").replace("-", "_")
    if vista not in VISTAS:
        avisos.append(f"vista «{fila.vista}» desconocida: uso frontal (valen {', '.join(VISTAS)})")
        vista = "frontal"
    ref = estilo.referencias[vista]
    if (estilo.simple and ref.is_file() and reutilizar.encuadre_de_texto(fila.escena_en) == "cerca"
            and not dibuja_entero(fila, estilo)):
        ref = ref_de_cerca(ref)  # 0.15.1: un primer plano, con el personaje de medio cuerpo
    if not ref.is_file():
        avisos.append(f"falta la referencia del personaje para la vista {vista}: {ref.name}")
    ejercicio = (fila.ejercicio or "").strip()
    try:
        fase = int(str(fila.fase or "1").strip() or 1)
    except ValueError:
        avisos.append(f"fase «{fila.fase}» no válida: uso 1 (final)")
        fase = 1
    foto = None
    equipo = ""  # lo que dice Free Exercise DB: «body only» = manos vacías
    if ejercicio:
        base = base or base_de(cfg)
        del_catalogo = catalogo.entrada(cfg.raiz, ejercicio)  # 0.11: el nombre único del ejercicio
        cache = base.carpeta / "fotos" / f"{ejercicio}_{fase}.jpg"
        if estilo.simple:
            pass  # 0.12: el flujo simple no usa la foto de Free Exercise DB (una persona real: copiaba su cuerpo)
        elif bajar:
            try:
                foto = base.foto(ejercicio, fase)
            except ErrorEjercicios as exc:
                if del_catalogo is None:  # un ejercicio propio del catálogo no tiene foto: no es un fallo
                    avisos.append(str(exc))
        elif cache.is_file():
            foto = cache
        if base.hay_lista():
            try:
                datos = base.ejercicio(ejercicio)
                if datos is None and del_catalogo is None:
                    avisos.append(f"el ejercicio «{ejercicio}» no está en el catálogo ni en Free Exercise DB")
                elif datos is not None:
                    equipo = str(datos.get("equipment") or "").strip().lower()
            except ErrorEjercicios as exc:
                avisos.append(str(exc))
        if del_catalogo is not None and del_catalogo.material:
            # el del catálogo manda: Free Exercise DB dice «body only» en las dominadas o las flexiones inclinadas, y el
            # prompt pediría «no gym equipment of any kind»
            equipo = del_catalogo.material
    elif fila.modo == "ejercicio":
        avisos.append("modo ejercicio sin columna ejercicio: la pose sale solo del texto")
    musculo, zona = None, ""
    clave = clave_roja(fila, estilo)
    if clave:
        if clave in musculos:
            musculo = musculos[clave]
            zona = musculo.zonas.get(vista, "")
            if not zona and estilo.rojo_solo_cerca and musculo.zonas:
                # en un primer plano vale la descripción de otra vista (los gemelos no tienen la de frente)
                zona = musculo.zonas.get("lateral") or next(iter(musculo.zonas.values()))
            if not zona:
                avisos.append(f"{musculo.nombre} no tiene zona para la vista {vista} en musculos.toml: sin rojo")
        elif " " in clave:  # el CSV trae la zona escrita (en inglés)
            zona = clave
        else:
            avisos.append(f"zona_roja «{clave}» no está en musculos.toml: sin rojo")
    posicion = (fila.posicion or "").strip().lower()
    if posicion and posicion not in POSICIONES:
        avisos.append(f"posición «{fila.posicion}» no válida (left, center o right)")
        posicion = ""
    if not posicion and estilo.posicion in POSICIONES:
        posicion = estilo.posicion  # 0.16.0: la del estilo
    checks: dict = {"vista": vista, "encuadre": "full_body_ok"}
    if zona:
        checks["manchas_rojas_esperadas"] = (musculo.manchas.get(vista) if musculo else None)
        if checks["manchas_rojas_esperadas"] is None:
            checks.pop("manchas_rojas_esperadas")
        if musculo and musculo.rojo_max:
            checks["rojo_max"] = musculo.rojo_max
    else:
        checks["manchas_rojas_esperadas"] = 0
        checks["rojo_max"] = 0.0
    if posicion:
        checks["posicion_personaje"] = posicion
    if equipo in ("body only", "none"):
        checks["equipo"] = "none"  # sin mancuernas: el modelo tiende a añadirlas (bg01, 16/11/2026)
    if "dumbbell" in equipo and vista != "lateral":
        # 0.10.11: si el texto pide una mancuerna en cada mano, el juez suspende si se ven menos (al curl martillo de
        # bg06 le faltaba la de la mano que cuelga). De lado no (0.10.12): la otra mancuerna queda tapada por el
        # cuerpo, como en las ilustraciones de referencia (la zancada de bg06 suspendía por eso las 4 candidatas)
        texto = (fila.escena_en or "").lower()
        if any(s in texto for s in ("each hand", "two dumbbells", "both dumbbells", "other dumbbell", "pair of dumbbells")):
            checks["mancuernas_esperadas"] = 2
    checks.update((checks_ep or {}).get(fila.id, {}))
    # «referencia» en checks-epNN.json (0.10.7): «foto» = la foto de Free Exercise DB aunque haya biblioteca o
    # colección; o el nombre de una imagen de la colección («…__BG 29_dl_bot.png»), que se usa en vez de la que elegiría
    # el programa (con «referencia_modo»: «exacta», «suelta» o «parecida», si no, según la vista y el ejercicio).
    elegida = str(checks.pop("referencia", "") or "").strip()
    modo_elegido = str(checks.pop("referencia_modo", "") or "").strip().lower()
    forzar = elegida.lower()
    col = None
    if elegida and forzar != "foto":
        col = referencia_elegida(cfg, estilo, elegida, ejercicio, fase, vista, equipo, modo_elegido)
        if col is None:
            avisos.append(f"no encuentro la referencia «{elegida}» en la colección: uso la que toca")
    bib = (pose_de_biblioteca(cfg, estilo, ejercicio, fase, vista)
           if ejercicio and forzar != "foto" and col is None else None)
    if estilo.simple and forzar == "foto":
        avisos.append("el flujo simple no usa la foto de Free Exercise DB: «referencia»: «foto» no cuenta")
    if col is None and not bib and ejercicio and forzar != "foto":
        col = referencia_de_coleccion(cfg, estilo, ejercicio, fase, vista, base, equipo, fila.escena_en,
                                      solo_mismo=estilo.simple)
        if (not estilo.simple and col is not None and col.modo == "exacta" and not _limpia(cfg, col, ejercicio, fase, vista)
                and referencia_simplyfitness(cfg, ejercicio, fase)):
            col = None  # 0.11: una de la colección con rojo o a medio movimiento, no: antes, la ilustración
        # en el flujo simple, tu personaje (aunque sea en otra vista o fase) va antes que la ilustración de otra persona
        if estilo.ilustraciones and (col is None or (col.modo != "exacta" and not estilo.simple)):
            # 0.10.11: una ilustración del ejercicio en referencias/<canal>/ va antes que una del canal de otra vista,
            # fase o ejercicio
            externa = referencia_externa(cfg, estilo, ejercicio, fase, vista)
            if externa:
                col = RefColeccion(externa, "externa", ejercicio)
            elif _ilustracion_vale(cfg, estilo, ejercicio):
                # 0.11: si no, la posición que toca de la ilustración de Simply Fitness del ejercicio (catálogo)
                sf = referencia_simplyfitness(cfg, ejercicio, fase)
                if sf:
                    if estilo.modelo == "qwen":
                        sf = sf_en_azul(sf)  # 0.15.5: Qwen copiaba su piel blanca y su ropa azul marino (BG11-022, 033)
                    col = RefColeccion(sf, "simplyfitness", ejercicio)
                    sf_vista = catalogo.entrada(cfg.raiz, ejercicio).sf_vista
                    if sf_vista and sf_vista != vista:
                        avisos.append(f"la ilustración de Simply Fitness es {_VISTA_ES.get(sf_vista, sf_vista)} y la "
                                      f"escena pide {_VISTA_ES.get(vista, vista)}: FLUX suele copiar la vista de la "
                                      f"ilustración")
    entrada = catalogo.entrada(cfg.raiz, ejercicio) if ejercicio else None
    if estilo.simple and ejercicio and not bib and col is None:
        avisos.append("no hay imagen de la pose (ni de tu personaje ni una ilustración que valga): sale solo del texto")
    gesto = None
    if estilo.simple and estilo.usar_coleccion and not ejercicio and not bib and col is None:
        gesto = reutilizar.de_la_coleccion(cfg.raiz, fila.escena_en, vista, fondo_clave(fila, estilo), rojo_clave(fila, estilo))
    return Escena(fila, vista, ejercicio, fase, musculo, zona, posicion, checks, ref, foto, avisos, bib, equipo,
                  col.ruta if col else None, col.modo if col else "", col.ejercicio if col else "",
                  col.mismo_material if col else True, entrada.frase if entrada else "",
                  entrada.sf_persona if entrada and col and col.modo == "simplyfitness" else "",
                  gesto=gesto.ruta if gesto else None, gesto_modo=gesto.modo if gesto else "",
                  gesto_desc=f"{gesto.descripcion} ({gesto.parecido:.2f})" if gesto else "")


def ref_de_cerca(ref: Path) -> Path:
    """0.15.1: para un primer plano, el personaje de la referencia de la cabeza a la cintura. Con la figura entera, Qwen
    dibujaba el cuerpo entero aunque el texto pidiera la mano o el brazo (bg11). Se guarda al lado de la referencia como
    personaje-<vista>-cerca.png y se rehace si la referencia cambia."""
    destino = ref.with_name(f"{ref.stem}-cerca{ref.suffix}")
    if destino.is_file() and destino.stat().st_mtime >= ref.stat().st_mtime:
        return destino
    with Image.open(ref) as original:
        im = original.convert("RGB")
    w, h = im.size
    peq = im.resize((w // 4, h // 4))
    px = peq.load()
    azul = [(x, y) for y in range(peq.height) for x in range(peq.width)
            if px[x, y][2] > 150 and px[x, y][0] < 120]  # el personaje (la línea del suelo y el fondo, no)
    if not azul:
        return ref
    x0, x1 = min(x for x, _ in azul) * 4, max(x for x, _ in azul) * 4 + 4
    y0, y1 = min(y for _, y in azul) * 4, max(y for _, y in azul) * 4 + 4
    alto = int((y1 - y0) * 0.5)  # de la cabeza a la cintura
    cx, ancho = (x0 + x1) // 2, max(x1 - x0, alto) + alto // 4
    caja = (max(0, cx - ancho // 2), max(0, y0 - alto // 12), min(w, cx + ancho // 2), min(h, y0 + alto))
    im.crop(caja).save(destino)
    return destino


def fondo_clave(fila: Fila, estilo: Estilo) -> str:
    """El fondo que llevará de verdad la imagen de esa fila (0.15.0): para comparar con las aprobadas y la colección."""
    return reutilizar.clave_fondo(getattr(fila, "fondo", ""), estilo.fondo)


# 0.16.4: el músculo que nombra el texto de un primer plano (lo que va detrás de «close-up … of»), con la clave de
# musculos.toml. Primero los músculos por su nombre («biceps», «calves»…); si no hay, por el sitio del cuerpo
# («shoulder», «upper arm»…): «… curls toward his shoulder, the biceps bulging» es el bíceps (BG12-013). En cada
# lista, lo concreto antes que lo general.
_MUSCULO_POR_NOMBRE = (
    (r"\b(?:calf|calves)\b", "gemelos"),
    (r"\bhamstrings?\b", "isquiotibiales"),
    (r"\b(?:quads?|quadriceps)\b", "cuadriceps"),
    (r"\bglutes?\b", "gluteos"),
    (r"\b(?:abs|abdominals?|obliques?|six[- ]pack)\b", "abdominales"),
    (r"\b(?:pecs?|pectorals?)\b", "pectoral"),
    (r"\b(?:traps?|trapezius)\b", "trapecio_superior"),
    (r"\b(?:rear delts?|rear deltoids?)\b", "deltoides_posterior"),
    (r"\b(?:front delts?|front deltoids?)\b", "deltoides_anterior"),
    (r"\b(?:delts?|deltoids?)\b", "deltoides_lateral"),
    (r"\blats\b", "dorsal"),
    (r"\btriceps\b", "triceps"),
    (r"\bbiceps\b", "biceps"),
)
_MUSCULO_POR_SITIO = (
    (r"\blower legs?\b", "gemelos"),
    (r"\bback of (?:his )?thighs?\b", "isquiotibiales"),
    (r"\bthighs?\b", "cuadriceps"),
    (r"\b(?:buttocks?|butt)\b", "gluteos"),
    (r"\b(?:core|stomach)\b", "abdominales"),
    (r"\bchest\b", "pectoral"),
    (r"\bback of (?:his )?shoulders?\b", "deltoides_posterior"),
    (r"\bfront of (?:his )?shoulders?\b", "deltoides_anterior"),
    (r"\bshoulders?\b", "deltoides_lateral"),
    (r"\b(?:upper back|back muscles)\b", "dorsal"),
    (r"\bback of (?:his )?(?:upper )?arm\b", "triceps"),
    (r"\bupper arm\b", "biceps"),
)
_MUSCULO_DEL_TEXTO = _MUSCULO_POR_NOMBRE + _MUSCULO_POR_SITIO


def detras_del_primer_plano(texto: str) -> str:
    """Lo que enseña un primer plano: lo que va detrás de «close-up crop (…) of», sin el paréntesis (su «the rest of
    his body» se tomaba por el «of» y se miraba la frase entera: BG12-013 pintaba el hombro). «» si no es primer plano."""
    m = re.search(r"close[- ]up(?: crop| shot)?(?:\s*\([^)]*\))?\s*(?:of|from)\b", texto or "", re.I)
    return (texto or "")[m.end():] if m else ""


def musculo_de_texto(texto: str) -> str:
    resto = detras_del_primer_plano(texto)
    for patron, clave in _MUSCULO_DEL_TEXTO:
        if re.search(patron, resto, re.I):
            return clave
    return ""


def clave_roja(fila: Fila, estilo: Estilo) -> str:
    """La zona roja de la escena: la del CSV (o la del texto) si el estilo pinta el músculo; con rojo_solo_cerca, solo
    en los primeros planos (0.16.4)."""
    if not estilo.pintar_musculo:
        return ""
    clave = (fila.zona_roja or "").strip()
    if estilo.rojo_solo_cerca:
        if reutilizar.encuadre_de_texto(fila.escena_en) != "cerca":
            return ""
        clave = clave or musculo_de_texto(fila.escena_en)
    return clave


def rojo_clave(fila: Fila, estilo: Estilo) -> str:
    return clave_roja(fila, estilo)


def _formatear(plantilla: str, **v) -> str:
    class _Dic(dict):
        def __missing__(self, k):
            return ""
    return " ".join(plantilla.format_map(_Dic(v)).split())


def partir_zona(zona: str) -> tuple[str, str]:
    """«La zona. Lo que se queda azul» (musculos.toml) → ("La zona", "Lo que se queda azul")."""
    z = " ".join(zona.split()).rstrip(".")
    i = z.find(". ")
    return (z, "") if i < 0 else (z[:i], z[i + 2:].strip())


def _tras_la_primera_frase(texto: str, frase: str) -> str:
    if not frase:
        return texto
    i = texto.find(". ")
    return f"{texto} {frase}." if i < 0 else f"{texto[:i + 1]} {frase}.{texto[i + 1:]}"


def pinta_con_puntos(esc: Escena, estilo: Estilo) -> bool:
    """¿El músculo lo pinta el programa con los puntos del cuerpo (DWPose)? Si no, FLUX con «Recolor only…»."""
    return bool(esc.zona and estilo.dos_pasadas and estilo.pintado == "puntos" and esc.musculo
                and esc.musculo.clave in pintar.MUSCULOS)


def vista_del_prompt(esc: Escena, estilo: Estilo) -> str:
    """La vista para el prompt. Si el texto de la escena pide un primer plano («close-up», 0.13.4), sin el «full body» de
    la vista: con él, el modelo dibujaba el cuerpo entero aunque el texto pidiera la mano o el brazo (bg10, 21/11/2026)."""
    vista = estilo.vistas[esc.vista]
    if re.search(r"close[- ]up", esc.fila.escena_en, re.IGNORECASE):
        vista = re.sub(r",?\s*full[- ]body", "", vista, flags=re.IGNORECASE).strip().rstrip(",") + ", close-up"
    return vista


def dibuja_entero(fila: Fila, estilo: Estilo) -> bool:
    """Con Qwen, un primer plano se dibuja de cuerpo entero (0.15.7). 0.16.6 (el creador, 24/11/2026: «todos los
    personajes de cuerpo entero, como en el vídeo; no los hagas de mitad de cintura»): y se queda entero, salvo el plano
    de una parte del cuerpo (recorta_despues)."""
    return bool(estilo.simple and estilo.modelo == "qwen" and reutilizar.encuadre_de_texto(fila.escena_en) == "cerca")


def recorta_despues(fila: Fila, estilo: Estilo) -> bool:
    """Se recorta solo el plano de una parte del cuerpo que tiene franja (gemelos, abdomen…, 0.16.2); los demás
    primeros planos (brazos, manos, cara) quedan de cuerpo entero (0.16.6)."""
    return dibuja_entero(fila, estilo) and franja_de(fila.escena_en) is not None


_DE_CERCA = re.compile(r"(?:tight |extreme |medium )?close[- ]up(?: crop| shot)?(?: \([^)]*\))?(?: of| from)?\s*", re.IGNORECASE)


def texto_entero(texto: str) -> str:
    """El texto de un primer plano, para dibujarlo de cuerpo entero: sin «tight close-up crop (…) of»."""
    t = _DE_CERCA.sub("", texto or "").strip()
    t = re.sub(r"(?:his )?upper body from the waist up,?\s*", "", t, flags=re.IGNORECASE).strip()
    return f"showing {t}" if re.match(r"(?:his|the|two|a|an)\b", t, re.IGNORECASE) else t


# 0.16.2 (el creador, 24/11/2026, como en el vídeo de gemelos: «cuando se habla de un músculo, que salga solo esa parte
# ejercitándolo»): en un primer plano que nombra una parte del cuerpo, el recorte es solo esa franja de la figura
# (fracciones de su alto, de la coronilla 0 a los pies 1; > 1 deja ver lo que pisa, el escalón). Los brazos se mueven
# demasiado para una franja fija: con ellos sigue el recorte de medio cuerpo.
_PARTES = (
    (re.compile(r"\b(?:calf|calves|lower legs?|shins?|ankles?|feet|foot|heels?|toes)\b", re.I), (0.58, 1.08)),
    (re.compile(r"\b(?:thighs?|quads?|quadriceps|hamstrings?|knees?|legs?)\b", re.I), (0.40, 1.08)),
    (re.compile(r"\b(?:glutes?|buttocks?|butt|hips?)\b", re.I), (0.36, 0.74)),
    (re.compile(r"\b(?:abs|abdominals?|core|waist|stomach|belly|obliques?)\b", re.I), (0.20, 0.60)),
    (re.compile(r"\b(?:chest|pecs?|pectorals?)\b", re.I), (0.08, 0.46)),
    (re.compile(r"\b(?:shoulders?|delts?|deltoids?|traps?|trapezius|neck)\b", re.I), (0.02, 0.42)),
    (re.compile(r"\b(?:lats|upper back|lower back|back muscles)\b", re.I), (0.08, 0.58)),
)


FRANJA_CABEZA = (-0.07, 0.42)  # desde un poco por encima de la cabeza hasta el pecho


def franja_de(texto: str) -> tuple[float, float] | None:
    """La franja de la figura que enseña un primer plano según la parte del cuerpo que nombra (0.16.2), o None (medio
    cuerpo). Solo mira lo que va detrás de «close-up … of»."""
    resto = detras_del_primer_plano(texto)
    if not resto:
        return None
    if re.match(r"\s*(?:his\s+)?(?:(?:left|right|flexed|raised|two|both)\s+)*(?:arms?|biceps|triceps|forearms?|hands?|"
                r"elbows?|wrists?|fingers?|upper arms?)\b", resto, re.I):
        return None  # los brazos: medio cuerpo
    if re.match(r"\s*(?:his\s+)?(?:head|face)\b", resto, re.I):
        return FRANJA_CABEZA  # 0.16.8: la cabeza entera, con aire por encima (BG12-004 salía cortada)
    for patron, franja in _PARTES:
        if patron.search(resto):
            return franja
    return None


def recortar_cerca(datos: bytes, ancho: int, alto: int, parte: float = 0.62,
                   franja: tuple[float, float] | None = None) -> bytes:
    """De la imagen de cuerpo entero, el personaje de la cabeza a un poco por debajo de la cintura (parte = 0.62 de su
    alto; con pesas en las manos, 0.78, hasta medio muslo: las manos con la barra quedaban en el borde, BG11-037), a
    (ancho, alto). Con franja (0.16.2), solo esa parte del cuerpo (franja_de)."""
    with Image.open(io.BytesIO(datos)) as original:
        im = original.convert("RGB")
    w, h = im.size
    peq = im.resize((max(1, w // 4), max(1, h // 4)))
    px = peq.load()
    azul = [(x, y) for y in range(peq.height) for x in range(peq.width)
            if px[x, y][2] > 150 and px[x, y][0] < 120 and px[x, y][1] > 100]
    if azul:
        x0, x1 = min(x for x, _ in azul) * 4, max(x for x, _ in azul) * 4 + 4
        y0, y1 = min(y for _, y in azul) * 4, max(y for _, y in azul) * 4 + 4
        if y1 - y0 < h * 0.6:  # ya no es de cuerpo entero: se deja como está
            alto_c = h
            cx, arriba = (x0 + x1) // 2, 0
        elif franja:
            fig = y1 - y0
            sup, inf = max(0, y0 + int(fig * franja[0])), min(h, y0 + int(fig * franja[1]))
            en_franja = [x * 4 for x, y in azul if sup <= y * 4 <= inf] or [x0, x1]
            bx0, bx1 = min(en_franja), max(en_franja) + 4
            alto_c = max(inf - sup, h // 4)
            if alto_c * ancho / alto < (bx1 - bx0) * 1.25:  # que quepa a lo ancho
                alto_c = int((bx1 - bx0) * 1.25 * alto / ancho)
            cx, arriba = (bx0 + bx1) // 2, max(0, (sup + inf) // 2 - alto_c // 2)
        else:
            alto_c = max(int((y1 - y0) * parte), h // 3)
            cx, arriba = (x0 + x1) // 2, max(0, y0 - int(alto_c * 0.06))
    else:
        alto_c, cx, arriba = int(h * 0.6), w // 2, 0
    alto_c = min(alto_c, h)
    ancho_c = min(w, int(alto_c * ancho / alto))
    izq = min(max(0, cx - ancho_c // 2), w - ancho_c)
    arriba = min(arriba, h - alto_c)
    salida = io.BytesIO()
    im.crop((izq, arriba, izq + ancho_c, arriba + alto_c)).resize((ancho, alto), Image.LANCZOS).save(salida, "PNG")
    return salida.getvalue()


def prompts_simples(esc: Escena, estilo: Estilo, extra: str = "") -> dict:
    """El prompt del flujo simple (0.12): la plantilla que toca según «image 2» y el material, sin frases añadidas.
    Con su personaje en la misma vista y fase, copia la pose («biblioteca»); en otra vista o fase, su aspecto y el
    material, y la pose del texto («coleccion_suelta»); con una ilustración de fuera, la pose («ejercicio»); sin
    imagen 2, solo el texto («personaje» y el material escrito)."""
    entero = dibuja_entero(esc.fila, estilo)  # 0.15.7: el primer plano se dibuja entero (y se recorta si es una parte)
    comunes = dict(vista=estilo.vistas[esc.vista] if entero else vista_del_prompt(esc, estilo),
                   escena=(texto_entero(esc.fila.escena_en) if entero else esc.fila.escena_en.strip()).rstrip("."),
                   personaje=estilo.personaje, estilo=estilo.estilo,
                   posicion=POSICION_EN.get(esc.posicion, POSICION_EN["center"]), zona="", zona_resto="")
    sin_material = str(esc.checks.get("equipo", "")).lower() in ("none", "ninguno") or esc.equipo in ("body only", "none")
    modo = "exacta" if esc.biblioteca else (esc.coleccion_modo if esc.coleccion else "")
    if modo == "exacta":
        plantilla = estilo.plantilla_biblioteca or BIBLIOTECA_POR_DEFECTO
    elif modo == "suelta":
        plantilla = estilo.plantilla_coleccion_suelta
    elif modo:  # externa, simplyfitness (o una «referencia» de los checks de otro ejercicio)
        plantilla = estilo.plantilla_ejercicio
    else:
        plantilla = estilo.plantilla_personaje
    if sin_material:
        material = estilo.plantilla_sin_material
    elif not modo or (modo == "suelta" and not esc.coleccion_mismo_material) or modo == "parecida":
        material = MATERIAL_DEL_TEXTO  # no hay imagen 2 con este material: el que dice el texto
    else:
        material = estilo.plantilla_material
    if not sin_material:
        material = aspecto_material(material, esc.equipo)
    comunes["material"] = material
    pose = _formatear(plantilla, **comunes)
    if "{material}" not in plantilla and material not in pose:
        pose += " " + material
    if esc.gesto and not (esc.biblioteca or esc.coleccion or esc.foto):  # 0.15.0: el gesto de la colección
        pose += " " + (GESTO_EXACTO if esc.gesto_modo in ("exacta", "tal_cual") else GESTO_PARECIDO)
    if modo in ("externa", "simplyfitness"):
        # 0.15.1: «image 2» es otra persona vestida (Simply Fitness): Qwen le copiaba la camiseta y los pantalones (BG11-022)
        pose += " " + NO_COPIAR_CUERPO
    if estilo.modelo == "qwen":
        pose += "".join(" " + f for f in frases_qwen(esc))
    base = len(referencias_de(esc))
    numero = {tipo: base + i + 1 for i, (tipo, _) in enumerate(extras_de(esc, estilo))}
    fondo = frase_fondo(esc, estilo, numero.get("fondo"))  # 0.14.0
    if "fondo" in numero and (esc.biblioteca or esc.coleccion or esc.gesto):
        # 0.15.13: la pose de «image 2» está sobre crema y Qwen a veces se llevaba ese fondo (BG11-032)
        fondo += (" Image 2 only gives his pose and what he holds: its plain cream background is never used; the whole "
                  f"room around him is the gym of image {numero['fondo']}.")
    if fondo:
        if fondo not in (FONDO_CREMA_EN, FONDO_CREMA_OBJETOS):
            # 0.14.1: con un fondo con cosas (el gimnasio), el material habla solo de lo que tiene en las manos: «no
            # añadas material ni muebles» y «sin material de gimnasio» borraban el gimnasio del fondo
            for viejo, nuevo in FRASES_SOLO_MANOS:
                pose = pose.replace(viejo, nuevo)
        pose += " " + fondo
    if estilo.composicion and not recorta_despues(esc.fila, estilo):
        pose += " " + estilo.composicion  # 0.16.0: su tamaño en la imagen
    if "mancuerna" in numero:  # 0.13.6
        dos = cuantas_mancuernas(esc.fila.escena_en).startswith("He holds exactly two")
        pose += " " + frase_mancuerna(numero["mancuerna"], dos)
        if dos and esc.vista == "lateral":
            pose += " " + DOS_DE_PERFIL
    cerca = reutilizar.encuadre_de_texto(esc.fila.escena_en) == "cerca"
    if "fondo" in numero or estilo.modelo == "qwen":  # 0.16.6: con Qwen, siempre (bg12: mancuernas de más y la pose)
        # 0.15.2: con la imagen de la sala, Qwen dejaba al personaje de pie y quieto, y los primeros planos le salían de
        # cuerpo entero (BG11-017); con la acción delante, se mueve y el primer plano queda de medio cuerpo
        accion = comunes["escena"]
        if "fondo" not in numero and fondo in (FONDO_CREMA_EN, FONDO_CREMA_OBJETOS):
            # 0.16.8: el fondo crema, en la primera frase: con «seen from a low camera angle» Qwen dibujaba el techo y
            # las máquinas de un gimnasio aunque la frase del fondo, más abajo, pidiera crema (BG12-025, 027)
            accion = f"On a plain flat light cream background with nothing else on it, {accion}"
        if "fondo" in numero and not accion.lower().startswith("in the gym"):
            # 0.15.12: y el gimnasio, lo primero: con las referencias sobre crema (el personaje, una pose de la
            # biblioteca) Qwen dibujaba a veces el fondo crema (BG11-006, 013, 030, 042)
            accion = f"In the gym of image {numero['fondo']}: {accion}"
        pose = f"{accion}. {pose}"
    if esc.zona and estilo.pintar_musculo and not pinta_con_puntos(esc, estilo):
        # 0.14.0: el músculo en rojo en la misma pasada (el creador, 23/11/2026), sin DWPose
        zona, resto = partir_zona(esc.zona)
        pose += " " + _formatear(estilo.plantilla_rojo_una_pasada, zona=zona, zona_resto=f"{resto}." if resto else "")
    if extra.strip():
        pose += f" Additional direction for this image: {extra.strip().rstrip('.')}."
    res = {"pose": pose, "pintar": None}
    if pinta_con_puntos(esc, estilo):
        res["pintado"] = "puntos"
    return res


def prompts_de(esc: Escena, estilo: Estilo, extra: str = "") -> dict:
    """{"pose": prompt de la primera pasada, "pintar": el de la segunda con FLUX (o None)} y, si el músculo lo
    pinta el programa, "pintado": "puntos"."""
    if estilo.simple:
        return prompts_simples(esc, estilo, extra)
    # La zona va sola tras «Recolor only» y lo que se queda azul, en su propia frase: juntas, salía
    # «… stay blue with flat solid red» (bg01, 16/11/2026).
    zona, resto = partir_zona(esc.zona)
    comunes = dict(vista=vista_del_prompt(esc, estilo), escena=esc.fila.escena_en.strip().rstrip("."),
                   personaje=estilo.personaje, estilo=estilo.estilo,
                   posicion=POSICION_EN.get(esc.posicion, POSICION_EN["center"]), zona=zona,
                   zona_resto=f"{resto}." if resto else "")
    sin_material = str(esc.checks.get("equipo", "")).lower() in ("none", "ninguno")
    comunes["material"] = estilo.plantilla_sin_material if sin_material else estilo.plantilla_material
    modo = "" if esc.biblioteca or not esc.coleccion else esc.coleccion_modo
    if not sin_material and (modo == "parecida" or (modo and not esc.coleccion_mismo_material)):
        comunes["material"] = MATERIAL_DEL_TEXTO  # el material, del texto: el de «image 2» es otro
    if esc.biblioteca or modo == "exacta":
        plantilla = estilo.plantilla_biblioteca  # «image 2» es un dibujo del mismo personaje, la misma vista y fase
    elif modo == "suelta":
        plantilla = estilo.plantilla_coleccion_suelta
    elif modo == "parecida":
        plantilla = estilo.plantilla_coleccion_parecida
    elif modo in ("externa", "simplyfitness"):
        plantilla = estilo.plantilla_ejercicio  # como la foto: copiar la pose, no a la persona, su ropa ni su dibujo
    else:
        plantilla = estilo.plantilla_ejercicio if esc.ejercicio else estilo.plantilla_personaje
    if not sin_material:
        comunes["material"] = aspecto_material(comunes["material"], esc.equipo)
    pose = _formatear(plantilla, **comunes)
    if esc.coleccion and not esc.biblioteca:
        if modo in ("exacta", "suelta") and not esc.coleccion_mismo_material and not sin_material:
            pose += " " + OTRO_MATERIAL
        pose += " " + SIN_ROJO_DE_LA_REFERENCIA
    if estilo.sexo and not esc.biblioteca and (modo in ("externa", "simplyfitness") or (not esc.coleccion and esc.ejercicio)):
        # «image 2» es otra persona (una ilustración de fuera o la foto): de ella, solo la pose (0.11.3)
        pose += " " + SOLO_LA_POSE[estilo.sexo]
        if esc.persona_ref and CUERPO_EN.get(esc.persona_ref) != CUERPO_EN[estilo.sexo]:
            pose += " " + NO_COPIAR_CUERPO
    if esc.frase:
        pose += " " + esc.frase
    pintar = None
    if pinta_con_puntos(esc, estilo):
        pass  # la pose sin rojo; el músculo lo pinta pintar.py
    elif esc.zona and estilo.dos_pasadas:
        pintar = _formatear(estilo.plantilla_pintar, **comunes)
        if "{zona_resto}" not in estilo.plantilla_pintar:  # plantilla antigua
            pintar = _tras_la_primera_frase(pintar, resto)
    elif esc.zona:
        rojo = _formatear(estilo.plantilla_rojo_una_pasada, **comunes)
        if "{zona_resto}" not in estilo.plantilla_rojo_una_pasada:
            rojo = f"{rojo} {resto}." if resto else rojo
        pose = f"{pose} {rojo}"
    if sin_material and "{material}" not in plantilla:
        # plantilla antigua (sin {material}): quita la frase de las mancuernas y pide las manos vacías
        pose = pose.replace(" " + estilo.plantilla_material, "").replace(estilo.plantilla_material, "")
        pose += " " + estilo.plantilla_sin_material
    if extra.strip():
        pose += f" Additional direction for this image: {extra.strip().rstrip('.')}."
    res = {"pose": pose, "pintar": pintar}
    if pinta_con_puntos(esc, estilo):
        res["pintado"] = "puntos"
    return res


MAX_REFERENCIAS = 3  # Qwen-Image-Edit admite «image 1» a «image 3»


REPASO_MANCUERNAS = (
    "Edit image 1. Fix only the dumbbells he is holding and keep everything else exactly the same: his pose, body, hands, "
    "shorts, the background and the framing. {cuantas}Every dumbbell he holds looks exactly like the dumbbell in image 2: "
    "a short straight gray handle with one plain black hexagonal head on each end, with no letters or numbers. Remove any "
    "extra, duplicated, merged, broken or floating dumbbell or weight plate near him; the dumbbells on a rack in the "
    "background stay as they are. Each hand grips its dumbbell by the middle of the handle. His head and face stay exactly "
    "as in image 1.")  # 0.15.1: nombrar la nariz para quitarla la dibujaba (BG11-007)


def necesita_repaso(esc: Escena, estilo: Estilo) -> bool:
    """¿Se repasan las mancuernas de esta escena (0.15.1)? Flujo simple, el estilo lo pide y la escena las lleva."""
    return bool(estilo.simple and estilo.repaso_mancuernas
                and (esc.equipo == "dumbbell" or re.search(r"dumbbell", esc.fila.escena_en, re.IGNORECASE)))


def cerca_del_personaje(im: Image.Image, margen: float = 0.08) -> Image.Image:
    """Máscara (L, 0/255) de lo que queda a menos de «margen» del ancho de la imagen de un píxel azul del personaje."""
    peq = im.resize((max(1, im.width // 4), max(1, im.height // 4)))
    r, _, b = peq.split()
    azul = ImageChops.multiply(b.point(lambda v: 255 if v > 150 else 0), r.point(lambda v: 255 if v < 120 else 0))
    lado = max(3, int(peq.width * margen) * 2 + 1)
    return azul.filter(ImageFilter.MaxFilter(lado)).resize(im.size)


def mezclar_repaso(antes: bytes, despues: bytes, umbral: int = 60, abrir: int = 7) -> tuple[bytes, float]:
    """0.15.1: del repaso, solo lo que cambia de verdad (una mancuerna, una pesa de más, la nariz), pegado sobre la imagen
    de antes. Al «dejarlo todo igual», Qwen llenaba las paredes lisas de puntitos (BG11-006) y movía un poco las líneas:
    los cambios pequeños y sueltos se quitan (MinFilter/MaxFilter) y los grandes se pegan con el borde suave.
    Devuelve (PNG, parte de la imagen que cambia)."""
    with Image.open(io.BytesIO(antes)) as a, Image.open(io.BytesIO(despues)) as d:
        a, d = a.convert("RGB"), d.convert("RGB")
    if d.size != a.size:
        d = d.resize(a.size, Image.LANCZOS)
    mascara = ImageChops.difference(a, d).convert("L").point(lambda v: 255 if v > umbral else 0)
    mascara = mascara.filter(ImageFilter.MinFilter(abrir)).filter(ImageFilter.MaxFilter(abrir))
    # 0.15.3: solo cerca del personaje (sus manos, sus mancuernas, su cara); el repaso también retocaba las mancuernas
    # del estante del fondo y se pegaban borrosas (BG11-011)
    mascara = ImageChops.multiply(mascara, cerca_del_personaje(a))
    cambio = mascara.histogram()[255] / (a.width * a.height)
    suave = mascara.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(5))
    salida = io.BytesIO()
    Image.composite(d, a, suave).save(salida, "PNG")
    return salida.getvalue(), cambio


def cuantas_mancuernas(texto: str) -> str:
    t = (texto or "").lower()
    if re.search(r"two (?:\w+ ){0,3}dumbbells|each hand|both dumbbells|pair of dumbbells|other dumbbell", t):
        return "He holds exactly two dumbbells, one in each hand. "
    if re.search(r"\b(?:a|one) (?:\w+ ){0,3}dumbbell\b", t):
        return "He holds exactly one dumbbell. "
    return ""


# 0.15.5, el feedback del creador sobre bg11. Las frases van en positivo: nombrar la boca o la nariz las dibujaba.
_EMOCIONES = re.compile(
    r"\b(?:disappoint\w*|puzzl\w*|confus\w*|angr\w*|happ\w*|laugh\w*|smil\w*|winc\w*|shock\w*|surpris\w*|proud|"
    r"sad\w*|tired|exhaust\w*|scared|afraid|worr\w*|annoy\w*|impress\w*|frustrat\w*|excit\w*|bored|nervous|"
    r"embarrass\w*|grin\w*|frown\w*|pain\w*|struggl\w*|strain\w*|serious|confident|smug|cheer\w*|crying|upset)\b",
    re.IGNORECASE)
CARA_SIN_GESTOS = ("Whatever he feels shows only in his body pose and in his two white slit eyes: his head stays the same "
                   "smooth blank mask as in image 1.")  # BG11-009, 026, 034
FIGURAS_GRISES = ("Every other person in the picture is plain light gray all over, from the top of the head down to the "
                  "feet, like a smooth wooden art mannequin with a blank egg-shaped head; only he is blue.")  # BG11-003, 014
AGARRE = ("Each hand that holds something closes all its fingers firmly around the handle or the bar, with the thumb "
          "wrapped around it.")  # BG11-011, 017, 030, 031, 033
_SUJETA = re.compile(r"dumbbell|barbell|\bbar\b|\bEZ\b|kettlebell|holding|holds", re.IGNORECASE)


def frases_qwen(esc: Escena) -> list[str]:
    """Las frases que se añaden con Qwen según lo que pide la escena (0.15.5)."""
    texto = esc.fila.escena_en or ""
    frases = []
    if _EMOCIONES.search(texto):
        frases.append(CARA_SIN_GESTOS)
    if reutilizar.con_otras_figuras(texto) and re.search(r"gr[ae]y|mannequin", texto, re.IGNORECASE):
        frases.append(FIGURAS_GRISES)
    if sujeta_algo(esc):
        frases.append(AGARRE)
    return frases


def sujeta_algo(esc: Escena) -> bool:
    """¿Lleva algo en las manos (barra, mancuernas…)? Por el texto o por el material del ejercicio."""
    return bool(_SUJETA.search(esc.fila.escena_en or "") or esc.equipo in ("dumbbell", "barbell", "e-z curl bar",
                                                                          "kettlebells"))


_PESAS = re.compile(r"dumbbell|barbell|\bbar\b|\bEZ\b|kettlebell|weight plate|plates", re.IGNORECASE)


def lleva_pesas(esc: Escena) -> bool:
    """¿Lleva pesas en las manos (mancuernas, barra, kettlebell)? Un móvil o el codo, no (0.15.7)."""
    return bool(_PESAS.search(esc.fila.escena_en or "") or esc.equipo in ("dumbbell", "barbell", "e-z curl bar",
                                                                          "kettlebells"))


MANOS_AFINADO = ("Focus on his hands: each hand that holds a dumbbell wraps all four fingers and the thumb firmly around "
                 "the middle of its short handle, with the knuckles and fingers clearly drawn, and the dumbbell sits "
                 "straight in his closed fist.")


def lleva_mancuernas(esc: Escena) -> bool:
    return bool(esc.equipo == "dumbbell" or re.search(r"dumbbell", esc.fila.escena_en or "", re.IGNORECASE))


def nivel_afinado(esc: Escena, estilo: Estilo) -> float:
    """Cuánto redibuja la pasada de afinado (denoise) en esta escena, o 0: con pesas (afinar_pesas, 0.15.11) o solo con
    mancuernas (afinar_mancuernas, 0.16.3). Solo con Qwen."""
    if estilo.modelo != "qwen":
        return 0.0
    nivel = estilo.afinar_pesas if lleva_pesas(esc) else 0.0
    if lleva_mancuernas(esc):
        nivel = max(nivel, estilo.afinar_mancuernas)
    return nivel


def necesita_afinado(esc: Escena, estilo: Estilo) -> bool:
    """¿Lleva la pasada de afinado?"""
    return nivel_afinado(esc, estilo) > 0


def pasos_de(esc: Escena, estilo: Estilo) -> tuple[int, bool]:
    """(pasos, acelerador) para dibujar la escena: con pasos_manos y pesas en las manos, sin acelerador (0.15.7; el
    creador: «a 40 pasos las que tengan pesas, si no, a 8»)."""
    if estilo.modelo == "qwen" and estilo.pasos_manos and lleva_pesas(esc):
        return estilo.pasos_manos, False
    return estilo.pasos, estilo.acelerador


GESTO_EXACTO = ("Image 2 shows the same character in exactly this pose: copy his body pose, gesture and framing from "
                "image 2 exactly; only what this description asks may change. Do not copy its background, its red areas "
                "or any text.")
GESTO_PARECIDO = ("Image 2 shows the same character in a similar pose: use it only as a guide for the body pose and "
                  "gesture; where it differs from this description, follow the description. Do not copy its background, "
                  "its red areas or any text.")
FRASES_SOLO_MANOS = (
    ("do not add any other equipment or furniture",
     "he holds or uses no other equipment (the equipment of the room stays in the background)"),
    (", and the picture has no gym equipment of any kind", ""),
    (" and the picture has no gym equipment of any kind", ""),
)
FONDO_CREMA_EN = ("Background: plain solid light cream that fills the whole picture behind him, with no floor, no ground "
                  "line, no horizon line, no floor shadow and no shadow under the feet.")


# 0.16.0: el fondo del estilo de Blue Gains (vídeo de gemelos, 24/11/2026). 0.16.1 (el creador: «solo el personaje,
# sin fondo, y el fondo lo pone la edición»): crema liso para recortarlo al exportar (recortar = true): solo Blue y lo que
# toca, sin sombra (la pone la edición)
FONDO_CREMA_OBJETOS = ("Background: plain flat light cream color that fills the whole picture, with nothing else on it: no "
                       "walls, no floor, no ground line, no shadow under his feet and no other objects. Only he appears, "
                       "together with what this description says he holds, sits on, lies on, stands on or looks into "
                       "(dumbbells, a bar, a bench, a step, a machine, a mirror, a phone), drawn whole in the same flat "
                       "style and casting no shadow.")
_CREMA = ("crema", "cream", "plain")


def es_crema(texto: str) -> bool:
    return " ".join(str(texto or "").split()).lower() in _CREMA


def fondo_de(esc: Escena) -> str:
    """El fondo que pide la escena (columna «fondo», 0.14.0): «crema», un sitio escrito, o «» (el del estilo)."""
    f = " ".join(str(getattr(esc.fila, "fondo", "") or "").split())
    return "crema" if f.lower() in ("crema", "cream", "plain") else f


def extras_de(esc: Escena, estilo: Estilo | None) -> list[tuple[str, Path]]:
    """Las imágenes de muestra (flujo simple) que van detrás del personaje y de la pose, hasta MAX_REFERENCIAS: primero
    el fondo del estilo si la escena lo usa (0.14.0), luego la mancuerna si lleva mancuernas (0.13.6)."""
    if estilo is None or not estilo.simple:
        return []
    extras: list[tuple[str, Path]] = []
    # 0.15.1: con la sala entera, Qwen copiaba su encuadre y los primeros planos salían de cuerpo entero (BG11-017,
    # 021); sin ella, salían en otro gimnasio. 0.15.5: el primer plano lleva la sala recortada (ref_fondo_cerca)
    cerca = reutilizar.encuadre_de_texto(esc.fila.escena_en) == "cerca"
    if (estilo.fondo and not es_crema(estilo.fondo) and not fondo_de(esc) and estilo.ref_fondo is not None
            and estilo.ref_fondo.is_file()):
        recortada = cerca and not recorta_despues(esc.fila, estilo)
        extras.append(("fondo", ref_fondo_cerca(estilo.ref_fondo) if recortada else estilo.ref_fondo))
    if (estilo.ref_mancuerna is not None and estilo.ref_mancuerna.is_file()
            and (esc.equipo == "dumbbell" or re.search(r"dumbbell", esc.fila.escena_en, re.IGNORECASE))):
        extras.append(("mancuerna", estilo.ref_mancuerna))
    return extras[:max(0, MAX_REFERENCIAS - len(referencias_de(esc)))]


def ref_fondo_cerca(ref: Path) -> Path:
    """0.15.5: para un primer plano, la sala de muestra recortada por el centro (la pared, el reloj, la parte de arriba del
    estante y de la jaula), del mismo tamaño: Qwen copia ese encuadre cerrado. Se guarda al lado como <nombre>-cerca.png
    y se rehace si la sala cambia."""
    destino = ref.with_name(f"{ref.stem}-cerca{ref.suffix}")
    if destino.is_file() and destino.stat().st_mtime >= ref.stat().st_mtime:
        return destino
    with Image.open(ref) as original:
        im = original.convert("RGB")
    w, h = im.size
    caja = (int(w * 0.18), int(h * 0.05), int(w * 0.73), int(h * 0.60))
    im.crop(caja).resize((w, h), Image.LANCZOS).save(destino)
    return destino


def mancuerna_de(esc: Escena, estilo: Estilo | None) -> Path | None:
    """La mancuerna de muestra (0.13.6), si la escena la lleva (ver extras_de)."""
    return next((p for tipo, p in extras_de(esc, estilo) if tipo == "mancuerna"), None)


def frase_fondo(esc: Escena, estilo: Estilo, n: int | None) -> str:
    """El fondo en el prompt (0.14.0): crema, el sitio escrito en el CSV, el del estilo (con su imagen «n» si la hay), o
    nada si el estilo no tiene fondo propio (entonces manda el texto del estilo, como antes)."""
    f = fondo_de(esc) or ("crema" if es_crema(estilo.fondo) else "")
    if f == "crema":
        return FONDO_CREMA_OBJETOS if es_crema(estilo.fondo) else FONDO_CREMA_EN
    if f:
        return (f"Background: {f.rstrip('.')}, drawn in the same flat 2D style with thick outlines and flat colors, "
                "simple and uncluttered. The place fills the whole picture from edge to edge.")  # 0.15.5: BG11-001
    if not estilo.fondo:
        return ""
    if n:
        return (f"Background: the same gym as in image {n} ({estilo.fondo.rstrip('.')}): the same walls, floor, equipment, "
                f"colors and light. The camera framing and his pose come only from this description, not from image {n}. "
                f"Image {n} only shows the room: never copy a person from it.")
    return f"Background: {estilo.fondo.rstrip('.')}."


DOS_MANCUERNAS = ("The two dumbbells are two separate short objects, one in each hand, with a clear gap between them; "
                  "they never touch each other or join into one long bar.")  # 0.15.12: se juntaban en una larga (BG11-013)


# De perfil, las dos mancuernas quedan una delante de otra y Qwen las juntaba en una larga (BG11-007, 013)
DOS_DE_PERFIL = ("In this side view, the dumbbell in his near hand is beside his near thigh, and the one in his far hand is "
                 "mostly hidden behind his body, so only one short dumbbell is fully visible.")


def frase_mancuerna(n: int, dos: bool = False) -> str:
    return (f"Every dumbbell looks exactly like the dumbbell in image {n}, and it is small next to him: each of its heads "
            "is about as big as his fist. The same plain black hexagonal heads and the "
            "same short gray handle, with blank sides and no letters, numbers or logos. Image "
            f"{n} is only a sample of what a dumbbell looks like: never draw that sample dumbbell as an extra, separate or "
            "floating object; only the dumbbells this description asks for appear, and nothing else is copied from image "
            f"{n}." + (" " + DOS_MANCUERNAS if dos else ""))


def referencias_de(esc: Escena, estilo: Estilo | None = None) -> list[Path]:
    """Las imágenes de la escena: el personaje, la de la pose si hay y, con estilo, las de muestra (fondo, mancuerna)."""
    segunda = esc.biblioteca or esc.coleccion or esc.foto or esc.gesto
    refs = [esc.ref_personaje] + ([segunda] if segunda else [])
    return refs + ([p for _, p in extras_de(esc, estilo)] if estilo is not None else [])


# --------------------------------------------------------------------------
# Reescribir el prompt con los fallos
# --------------------------------------------------------------------------
_ALTURA_EN = {"hombros": "exactly at shoulder height and no higher, so the arms are parallel to the floor like the letter T"}
_PALMA_EN = {"down": "the floor, thumb pointing forward", "abajo": "the floor, thumb pointing forward", "up": "up",
             "arriba": "up", "forward": "forward", "delante": "forward"}
_BRAZOS_EN = {0: "zero arms are", 1: "one arm is", 2: "two arms are"}
_VISTA_EN = {"frontal": "a front view", "lateral": "a side profile view", "espalda": "a back view", "tres_cuartos": "a three-quarter front view"}


def reescribir(prompts: dict, fallos: list[str], esc: Escena, reglas: dict[str, dict]) -> tuple[dict, list[str]]:
    """Añade la frase de cada fallo (juez-reglas.toml) al prompt que toca. Devuelve (prompts, frases añadidas)."""
    nuevos = dict(prompts)
    lado = str(esc.checks.get("lado_brazo_levantado_en_imagen", "")).lower()
    valores = dict(
        lado={"izquierda": "left", "derecha": "right"}.get(lado, lado), zona=partir_zona(esc.zona)[0],
        n=esc.checks.get("manchas_rojas_esperadas", ""), palma=_PALMA_EN.get(str(esc.checks.get("palma", "")).lower(), ""),
        altura=_ALTURA_EN.get(str(esc.checks.get("altura_manos", "")).lower(), ""),
        brazos=_BRAZOS_EN.get(esc.checks.get("brazos_levantados"), ""), vista_en=_VISTA_EN.get(esc.vista, ""),
        posicion_en=POSICION_EN.get(esc.posicion, ""),
    )
    añadidas = []
    for id_ in dict.fromkeys(fallos):
        r = reglas.get(id_)
        if not r:
            continue
        frase = _formatear(r["frase"], **valores)
        if not frase or "{" in frase:
            continue
        if int(r.get("pasada", 1)) == 2 and nuevos.get("pintado") == "puntos":
            continue  # el rojo lo pinta el programa: no se arregla con el prompt de la pose
        destino = "pintar" if int(r.get("pasada", 1)) == 2 and nuevos.get("pintar") else "pose"
        if frase not in nuevos[destino]:
            nuevos[destino] = f"{nuevos[destino]} {frase}"
            añadidas.append(frase)
    return nuevos, añadidas


# --------------------------------------------------------------------------
# Juez
# --------------------------------------------------------------------------
def _calibracion(estilo: Estilo) -> dict:
    ref = estilo.referencias.get("frontal")
    if ref and ref.is_file():
        return pixeles.calibrar(ref)
    return dict(pixeles.CALIB)


def juzgar(comfy, estilo: Estilo, esc: Escena, candidatas: list[dict], calib: dict) -> None:
    """Rellena en cada candidata: pixeles, visual, checks, pasa, nota y veredicto."""
    for c in candidatas:
        with Image.open(io.BytesIO(c["hecha"].datos)) as im:
            c["pixeles"] = pixeles.comprobar(im.copy(), esc.checks, calib)
        c["visual"], c["respuesta"] = [], ""
    para_juez = [c for c in candidatas if c["pixeles"]["criticos_ok"]]
    if estilo.juez_visual and para_juez:
        pregunta = visual.pregunta(esc.checks, estilo.personaje, esc.zona, esc.equipo, CUERPO_EN.get(estilo.sexo, ""))
        textos = comfy.preguntar_varias([c["hecha"].salida.como_entrada for c in para_juez], [pregunta] * len(para_juez))
        for c, t in zip(para_juez, textos):
            c["respuesta"] = t
            c["visual"] = visual.evaluar(visual.leer_respuesta(t), esc.checks, esc.zona, esc.equipo,
                                         CUERPO_EN.get(estilo.sexo, ""))
        if estilo.contar_miembros:
            miembros = comfy.preguntar_varias([c["hecha"].salida.como_entrada for c in para_juez],
                                              [visual.pregunta_miembros()] * len(para_juez), max_tokens=150)
            for c, t in zip(para_juez, miembros):
                c["visual"] = c["visual"] + visual.evaluar_miembros(visual.leer_respuesta(t))
    for c in candidatas:
        todos = c["pixeles"]["checks"] + c["visual"] + c.get("checks_puntos", [])
        if "pintado" in c:  # pintado con puntos (0.10.1): si no se encontró el cuerpo, no vale
            info = c["pintado"]
            ok = info.get("pintados", 0) > 0
            todos = todos + [{"id": "pintado", "ok": ok, "valor": info.get("pintados", 0),
                              "motivo": "músculo pintado con los puntos del cuerpo" if ok
                              else "no se ha podido pintar: " + "; ".join(info.get("avisos") or ["sin puntos"]), "critico": True}]
        c["checks"] = todos
        c["pasa"] = all(x["ok"] for x in todos if x["critico"])
        if estilo.juez_visual and c["pixeles"]["criticos_ok"] and not c["visual"]:
            c["pasa"] = False
        c["nota"] = visual.nota(todos)
        c["veredicto"] = pixeles.veredicto(todos)


# --------------------------------------------------------------------------
# Generar
# --------------------------------------------------------------------------
def semillas(id_: str, ronda: int, n: int, tanda: int = 1) -> list[int]:
    """Las semillas de una ronda. Cada tanda (cada vez que se genera la escena) tiene las suyas: con las mismas,
    regenerar daba otra vez las mismas candidatas y sus archivos pisaban los de antes (17/11/2026)."""
    base = int(hashlib.sha1(id_.encode()).hexdigest()[:6], 16) % 1_000_000
    return [base + 100_000 * (tanda - 1) + 1000 * ronda + 7 * i for i in range(n)]


def tanda_nueva(ep, cand_dir: Path, id_: str, n: int) -> int:
    """El número de la tanda que empieza: una más que las del informe del juez, y más aún si ya hay candidatas con
    esas semillas (las candidatas no se sobrescriben nunca)."""
    t = len((leer_json(carpeta_juez(ep) / f"{id_}.json") or {}).get("tandas") or []) + 1
    while any((cand_dir / f"{id_}_r1_s{s}_pose.png").exists() for s in semillas(id_, 1, n, t)):
        t += 1
    return t


def _subir(comfy, ruta: Path, sub: str) -> str:
    datos = ruta.read_bytes()
    huella = hashlib.sha1(datos).hexdigest()[:10]
    mime = "image/png" if ruta.suffix.lower() == ".png" else "image/jpeg" if ruta.suffix.lower() in (".jpg", ".jpeg") else "image/webp"
    return comfy.subir(datos, f"{ruta.stem}-{huella}{ruta.suffix.lower()}", sub, mime)


def _carpeta_candidatas(ep) -> Path:
    return ep.imagenes / "candidatas"


def carpeta_juez(ep) -> Path:
    return ep.carpeta / "juez"


def _meta(cfg: Config, ep, fila: Fila, estilo: Estilo, stem: str) -> dict:
    return {
        "id": fila.id, "episodio": ep.nombre, "fecha": ahora(), "programa": VERSION,
        "motor": "comfyui", "modelo": NOMBRE_MODELO.get(estilo.modelo, NOMBRE_MODELO["flux"]), "coste_estimado_usd": 0,
        "formato_respuesta": {"type": "image", "mime_type": "image/png", "aspect_ratio": "16:9",
                              "image_size": f"{estilo.ancho}×{estilo.alto}"},
        "razonamiento": "—", "modo": fila.modo, "seccion": fila.seccion, "fondo_hex": fila.fondo_hex, "seg": fila.seg,
        "escena_en": fila.escena_en, "en_edicion": fila.en_edicion, "estilo_fecha": estilo.fecha,
    }


def _guardar_version(ep, cfg: Config, fila: Fila, estilo: Estilo, hecha: Hecha, meta_extra: dict, stem: str | None = None) -> Path:
    from .generar import guardar  # aquí, para no importar generar (y Gemini) al cargar el módulo
    stem = stem or f"{fila.id}_v{siguiente_variante(ep.imagenes, fila.id)}"
    meta = {**_meta(cfg, ep, fila, estilo, stem), **meta_extra}
    res = Resultado(datos=hecha.datos, mime="image/png", interaction_id=hecha.prompt_id, texto="", uso=None,
                    intentos=1, segundos=hecha.segundos)
    return guardar(ep.imagenes, stem, res, meta)


def caja_personaje(im: Image.Image, margen_x: float = 0.08, margen_y: float = 0.05) -> tuple[int, int, int, int] | None:
    """El recuadro (x, y, ancho, alto) del personaje, con un margen: es lo que se le da a DWPose."""
    m = pixeles.mascaras(im)
    bb = m["personaje"].getbbox()
    if not bb:
        return None
    e = m["escala"]
    x0, y0, x1, y1 = (round(v * e) for v in bb)
    mx, my = round(margen_x * (x1 - x0)), round(margen_y * (y1 - y0))
    x0, y0 = max(0, x0 - mx), max(0, y0 - my)
    x1, y1 = min(im.width, x1 + mx), min(im.height, y1 + my)
    return (x0, y0, x1 - x0, y1 - y0)


# 0.11.1: ejercicios en los que las dos manos sujetan UNA sola pesa. La pasada de manos pone una mancuerna en cada
# mano: en el goblet squat de bg08 dejó la mancuerna emborronada, con manchas grises (21/11/2026).
UNA_PESA_A_DOS_MANOS = {"Goblet_Squat", "Two-Hand_Dumbbell_Front_Raise", "Seated_Triceps_Press",
                        "Standing_Dumbbell_Triceps_Extension", "Straight-Arm_Dumbbell_Pullover",
                        "Bent-Arm_Dumbbell_Pullover", "Medicine_Ball_Squat", "Medicine_Ball_Deadlift"}


def una_pesa_a_dos_manos(esc: Escena) -> bool:
    """Si las dos manos sujetan una sola pesa (por el ejercicio o por el texto): entonces no hay pasada de manos."""
    if esc.ejercicio in UNA_PESA_A_DOS_MANOS:
        return True
    texto = " ".join((esc.fila.escena_en or "").lower().split())
    return "goblet" in texto or (any(s in texto for s in ("one dumbbell", "a single dumbbell", "single dumbbell"))
                                 and any(s in texto for s in ("both hands", "two hands")))


def necesita_puntos(esc: Escena, estilo: Estilo, cfg: Config | None = None) -> bool:
    """¿Hay que pedir a DWPose los puntos del cuerpo? Para pintar el músculo, para medir los brazos o (0.10.11) para
    mirar las manos de cerca y, si hace falta, rehacerlas: sin pintar no se buscaban y las manos no se miraban."""
    if pinta_con_puntos(esc, estilo) or esc.checks.get("altura_manos") or esc.checks.get("brazos_rectos"):
        return True
    return bool(cfg is not None and estilo.pasada_manos and esc.equipo and not una_pesa_a_dos_manos(esc)
                and mano_de_biblioteca(cfg, estilo, esc.equipo, esc.vista, esc.ejercicio, esc.fase))


def pintar_candidatas(comfy, esc: Escena, candidatas: list[dict], cand_dir: Path, sub: str, fila: Fila, ronda: int,
                      pinta: bool = True) -> None:
    """Segunda pasada sin FLUX: DWPose en ComfyUI da los puntos del cuerpo de cada candidata y aquí se pinta
    el músculo (pintar.py). La pintada se sube a ComfyUI para que la mire el juez visual. Con los mismos
    puntos se mide la pose (altura de las manos, brazos rectos). Con pinta=False, solo se mide."""
    musculo = esc.musculo.clave if esc.musculo else ""
    ims, cajas = [], []
    for c in candidatas:
        with Image.open(io.BytesIO(c["hecha"].datos)) as im:
            ims.append(im.convert("RGB"))
        cajas.append(caja_personaje(ims[-1]))
    poses = comfy.poses_varias([c["hecha"].salida.como_entrada for c in candidatas], cajas)
    for c, im, caja, js in zip(candidatas, ims, cajas, poses):
        if caja:
            js = pintar.desplazar(js, caja[0], caja[1], im.width, im.height)
        c["openpose"] = js  # cuerpo y manos, en píxeles de la imagen entera (para la pasada de manos)
        c["checks_puntos"] = pintar.comprobar_brazos(pintar.puntos_de(js, im.width, im.height), esc.checks)
        if not pinta:
            continue
        out, info = pintar.pintar_musculo(im, js, musculo)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        datos = buf.getvalue()
        nombre = f"{fila.id}_r{ronda}_s{c['hecha'].semilla}_rojo.png"
        escribir_seguro(cand_dir / nombre, datos)
        cita = comfy.subir(datos, f"{Path(nombre).stem}-{hashlib.sha1(datos).hexdigest()[:10]}.png", sub)
        salida = Salida(cita.rsplit("/", 1)[-1], cita.rsplit("/", 1)[0] if "/" in cita else "", "input")
        c["hecha"] = Hecha(datos, salida, c["hecha"].prompt_id, c["hecha"].segundos, c["hecha"].semilla)
        c["archivo"], c["pintado"] = nombre, info


def mano_de_biblioteca(cfg: Config, estilo: Estilo, equipo: str, vista: str = "", ejercicio: str = "",
                       fase: int | None = None) -> Path | None:
    """La mano aprobada para ese material en biblioteca-poses/<canal>/manos/, de la más concreta a la general:
    - <material>_<ejercicio>_<fase>_<vista>.png (p. ej. dumbbell_Side_Lateral_Raise_1_frontal.png: en lo alto de la
      elevación lateral la palma mira al suelo y la mancuerna se ve de frente; con la general, que agarra el mango
      en vertical, el juez suspendía la palma, 17/11/2026), <material>_<ejercicio>_<vista>.png,
      <material>_<ejercicio>.png;
    - <material>_<vista>.png (p. ej. dumbbell_espalda.png: de espaldas la mano va de otra manera; con la general
      salía al revés) y, si no hay, <material>.png (dumbbell.png)."""
    nombre = manos.nombre_material(equipo)
    if not nombre or nombre in ("body-only", "none"):
        return None
    carpeta = carpeta_biblioteca(cfg, estilo) / manos.CARPETA
    archivos = []
    if ejercicio:
        if fase is not None and vista:
            archivos.append(f"{nombre}_{ejercicio}_{int(fase)}_{vista}.png")
        if vista:
            archivos.append(f"{nombre}_{ejercicio}_{vista}.png")
        archivos.append(f"{nombre}_{ejercicio}.png")
    if vista:
        archivos.append(f"{nombre}_{vista}.png")
    archivos.append(f"{nombre}.png")
    for archivo in archivos:
        if (carpeta / archivo).is_file():
            return carpeta / archivo
    return None


# Puntos que no pueden quedar dentro del recorte de una mano que se rehace (0.10.15): con la mano junto a la cabeza,
# al pegar la mancuerna nueva se borraba la cara (BG07-019); con un pie, DWPose lo tomaba por una mano y le pegaba una
# mancuerna (BG07-021)
PUNTOS_INTOCABLES = ("nariz", "ojo_d", "ojo_i", "oreja_d", "oreja_i", "tobillo_d", "tobillo_i")


def mano_tocable(m, pts: dict) -> bool:
    """¿Se puede rehacer esta mano? No, si en su recorte cae la cabeza o un tobillo."""
    x, y, s = m.caja
    return not any(x <= pts[k][0] <= x + s and y <= pts[k][1] <= y + s for k in PUNTOS_INTOCABLES if k in pts)


def _manos_de_candidata(c: dict, cand_dir: Path) -> tuple[Image.Image, str, list] | None:
    """(la imagen SIN rojo, los puntos de DWPose, un manos.Mano por cada mano encontrada que se pueda tocar) de una
    candidata, o None si no tiene puntos o falta su imagen."""
    js = c.get("openpose")
    limpia = cand_dir / (c.get("archivo_pose") or "")
    if not js or not c.get("archivo_pose") or not limpia.is_file():
        return None
    with Image.open(io.BytesIO(limpia.read_bytes())) as im0:
        im = im0.convert("RGB")
    pts = pintar.puntos_de(js, im.width, im.height)
    lista = manos.cajas(pts, manos.manos_de(js, im.width, im.height), im.width, im.height)
    return im, js, [m for m in lista if mano_tocable(m, pts)]


LADO_MIRAR = 448  # px del recorte de cada mano que mira el juez (como en la prueba del 19/11/2026)


def mirar_manos(comfy, cfg: Config, estilo: Estilo, esc: Escena, c: dict, cand_dir: Path, sub: str, fila: Fila,
                ronda: int) -> dict | None:
    """¿Hace falta la pasada de manos? El juez mira cada mano recortada de cerca (visual.pregunta_mano).
    Devuelve {"bien": True/False, "motivo", "manos": [...]} o None si no toca mirar (sin pasada de manos, sin
    material, sin mano en la biblioteca, sin puntos o con mirar_manos = false). «bien» solo si es de frente o de
    lado, el juez no ve la palma mal, se encuentran las dos manos y en las dos se ven los dedos y 1 o 2 pesas."""
    if not (estilo.mirar_manos and estilo.pasada_manos and esc.equipo) or una_pesa_a_dos_manos(esc):
        return None
    if mano_de_biblioteca(cfg, estilo, esc.equipo, esc.vista, esc.ejercicio, esc.fase) is None:
        return None
    if esc.vista == "espalda":
        # de espaldas el juez no distingue una mano buena de una mala, y la de la biblioteca da la pesa de canto
        return {"bien": False, "motivo": "de espaldas: las manos se rehacen siempre", "manos": []}
    if any(x["id"] == "palma" and not x["ok"] for x in c.get("checks") or []):
        return {"bien": False, "motivo": "el juez ve la palma mal: la pasada de manos la puede arreglar", "manos": []}
    hay = _manos_de_candidata(c, cand_dir)
    if hay is None:
        return None
    im, _, lista = hay
    if len(lista) < 2:
        # 0.10.15: antes se rehacían igual, y la «mano» podía ser un pie (BG07-021). Ahora no se tocan.
        return {"bien": None, "motivo": f"solo se encuentra{'n' if len(lista) != 1 else ''} {len(lista)} mano(s) "
                "que se pueda tocar: no las rehago", "manos": []}
    citas = []
    for m in lista:
        x, y, s = m.caja
        recorte = im.crop((x, y, x + s, y + s)).resize((LADO_MIRAR, LADO_MIRAR), Image.LANCZOS)
        buf = io.BytesIO()
        recorte.save(buf, "PNG")
        datos = buf.getvalue()
        nombre = f"{fila.id}_r{ronda}_s{c['hecha'].semilla}_mano_{m.lado}_mirar"
        citas.append(comfy.subir(datos, f"{nombre}-{hashlib.sha1(datos).hexdigest()[:10]}.png", sub))
    textos = comfy.preguntar_varias(citas, [visual.pregunta_mano()] * len(citas), max_tokens=150)
    vistas = []
    for m, t in zip(lista, textos):
        v = visual.evaluar_mano(visual.leer_respuesta(t))
        if v.get("pesas") == 0:
            # 0.11.2: sin ninguna pesa es una mano libre (apoyada en el banco): la pasada le ponía una mancuerna
            # (BG07-020 y BG08-018). Si falta una que tendría que estar, lo dice el juez de la imagen entera.
            v = {**v, "ok": True, "libre": True, "motivo": "no ve ninguna pesa: es una mano libre y no se toca"}
        vistas.append({"lado": m.lado, "caja": list(m.caja), **v, "respuesta": t})
    bien = all(v["ok"] for v in vistas)
    motivo = ("las dos manos ya están bien: se ven los dedos y la mancuerna" if bien else
              "; ".join(f"mano {v['lado']}: {v['motivo']}" for v in vistas if not v["ok"]))
    return {"bien": bien, "motivo": motivo, "manos": vistas}


def arreglar_manos(comfy, cfg: Config, estilo: Estilo, esc: Escena, c: dict, cand_dir: Path, sub: str, fila: Fila,
                   ronda: int, aviso=print, solo_lados: set[str] | None = None) -> tuple[Hecha, dict] | None:
    """Pasada de manos sobre la candidata elegida (manos.py): rehace cada mano que sujeta material mirando la mano
    de la biblioteca, sobre la imagen SIN rojo, y vuelve a pintar el músculo con los mismos puntos.
    Devuelve (la imagen nueva, info) o None si no toca (sin material, sin mano en la biblioteca, sin puntos)."""
    if not estilo.pasada_manos or not esc.equipo or una_pesa_a_dos_manos(esc):
        return None
    ruta_mano = mano_de_biblioteca(cfg, estilo, esc.equipo, esc.vista, esc.ejercicio, esc.fase)
    if ruta_mano is None:
        return None
    hay = _manos_de_candidata(c, cand_dir)
    if hay is None:
        return None
    try:
        bib = manos.cargar_mano_biblioteca(ruta_mano)
    except ValueError as exc:
        aviso(f"  {fila.id}: no uso la mano de la biblioteca ({ruta_mano.name}): {exc}")
        return None
    t0 = time.monotonic()
    im, js, lista = hay
    if solo_lados is not None:  # 0.10.15: solo las que el juez vio mal (rehacía también la que se apoya en el banco)
        lista = [m for m in lista if m.lado in solo_lados]
    if not lista:
        return None
    prompt = manos.prompt_mano(esc.equipo, estilo.estilo, estilo.plantilla_manos, bib.agarre)
    semilla = c["hecha"].semilla or 0
    pedidos = []

    def subir_png(imagen: Image.Image, nombre: str) -> str:
        buf = io.BytesIO()
        imagen.save(buf, "PNG")
        datos_png = buf.getvalue()
        return comfy.subir(datos_png, f"{nombre}-{hashlib.sha1(datos_png).hexdigest()[:10]}.png", sub)

    zonas = []
    for m in lista:
        col, ref, zona = manos.preparar(im, m, bib)
        zonas.append(zona)
        base_nombre = f"{fila.id}_r{ronda}_s{semilla}_mano_{m.lado}"
        pedidos.append(dict(imagen=subir_png(col, base_nombre + "_collage"), referencia=subir_png(ref, base_nombre + "_ref"),
                            prompt=prompt, semilla=semilla, prefijo=f"{sub}/{base_nombre}", lado_px=manos.LADO_PX,
                            pasos=estilo.pasos))
    aviso(f"  {fila.id}: pasada de manos ({len(pedidos)})")
    rehechas = comfy.manos_varias(pedidos)
    out = im
    detalle = []
    for m, h, zona in zip(lista, rehechas, zonas):
        info_pegar = {}
        with Image.open(io.BytesIO(h.datos)) as r:
            out, n = manos.pegar(out, r.convert("RGB"), m.caja, zona=zona, info=info_pegar)
        detalle.append({"lado": m.lado, "caja": list(m.caja), "cambiados": n,
                        "ancho_antebrazo": m.ancho_antebrazo, "muneca": [round(v, 1) for v in m.muneca],
                        "desplazamiento": info_pegar.get("desplazamiento"),
                        "engorde_lineas": info_pegar.get("engorde_lineas")})
    base = f"{fila.id}_r{ronda}_s{semilla}_manos"
    buf = io.BytesIO()
    out.save(buf, "PNG")
    escribir_seguro(cand_dir / f"{base}_pose.png", buf.getvalue())
    final, archivo = out, f"{base}_pose.png"
    pintado = None
    musculo = esc.musculo.clave if esc.musculo else ""
    if musculo and estilo.pintado == "puntos":
        final, pintado = pintar.pintar_musculo(out, js, musculo)
        archivo = f"{base}_rojo.png"
    buf = io.BytesIO()
    final.save(buf, "PNG")
    datos = buf.getvalue()
    if archivo.endswith("_rojo.png"):
        escribir_seguro(cand_dir / archivo, datos)
    segundos = round(time.monotonic() - t0, 1)
    info = {"mano_biblioteca": ruta_mano.name, "manos": detalle, "archivo": archivo, "pose": f"{base}_pose.png",
            "segundos": segundos, "pintado": pintado}
    return Hecha(datos, None, "", round((c["hecha"].segundos or 0) + segundos, 1), c["hecha"].semilla), info


def juzgar_arreglada(comfy, estilo: Estilo, esc: Escena, c: dict, hecha: Hecha, manos_info: dict, calib: dict,
                     sub: str) -> dict:
    """El juez otra vez, solo con la imagen que ha salido de la pasada de manos (la candidata `c` arreglada): se
    sube a ComfyUI para el juez visual. Devuelve la candidata nueva con pasa, nota, veredicto y checks."""
    nombre = Path(manos_info.get("archivo") or "manos.png").stem
    cita = comfy.subir(hecha.datos, f"{nombre}-{hashlib.sha1(hecha.datos).hexdigest()[:10]}.png", sub)
    salida = Salida(cita.rsplit("/", 1)[-1], cita.rsplit("/", 1)[0] if "/" in cita else "", "input")
    otra = {"hecha": Hecha(hecha.datos, salida, hecha.prompt_id, hecha.segundos, hecha.semilla),
            "checks_puntos": c.get("checks_puntos", [])}
    if manos_info.get("pintado") is not None:
        otra["pintado"] = manos_info["pintado"]
    juzgar(comfy, estilo, esc, [otra], calib)
    return otra


def _resumen_candidata(c: dict, ronda: int) -> dict:
    return {
        "archivo": c["archivo"], "archivo_pose": c.get("archivo_pose"), "ronda": ronda, "semilla": c["hecha"].semilla,
        "pasa": c["pasa"], "nota": c["nota"], "veredicto": c["veredicto"], "checks": c["checks"],
        "respuesta_juez": c.get("respuesta", ""), "segundos": c["hecha"].segundos,
    }


def generar_escena_ejercicio(ep, cfg: Config, comfy: ClienteComfy, id_: str, extra: str = "", aviso=print,
                             prompt: str | None = None, base: BaseEjercicios | None = None,
                             estilo: Estilo | None = None) -> Path:
    """Genera la escena con el bucle completo y pone en uso la elegida. Devuelve su ruta."""
    fila = ep.fila(id_)
    estilo = estilo or cargar_estilo(ep.carpeta)
    musculos = cargar_musculos(cfg.raiz / "musculos.toml")
    reglas = cargar_reglas(cfg.raiz / "juez-reglas.toml")
    base = base or base_de(cfg)
    esc = escena_de(ep, cfg, estilo, musculos, fila, checks_del_episodio(ep.carpeta), base, bajar=True)
    if not esc.ref_personaje.is_file():
        raise ValueError(f"Falta la referencia del personaje para la vista {esc.vista}: {esc.ref_personaje}")
    prompts = prompts_de(esc, estilo, extra)
    if prompt and prompt.strip():
        prompts["pose"] = prompt.strip()
    calib = _calibracion(estilo)
    cand_dir = _carpeta_candidatas(ep)
    sub = f"imagenes-lucian/{ep.nombre}"
    rondas: list[dict] = []
    elegida = None
    manos_info = None
    t0 = time.monotonic()
    with CERROJO:
        comfy.vivo()
        if necesita_puntos(esc, estilo, cfg) and not comfy.tiene_pose():
            raise ErrorComfy("A ComfyUI le falta el detector de poses (DWPose, del paquete comfyui_controlnet_aux), que "
                             "se usa para pintar el músculo. Instálalo desde el Manager de ComfyUI y reinícialo.")
        refs = [_subir(comfy, r, sub) for r in referencias_de(esc, estilo)]
        tanda = tanda_nueva(ep, cand_dir, fila.id, estilo.semillas)
        todas: list[tuple[dict, int]] = []  # todas las candidatas (completas, con sus puntos), por si no pasa ninguna
        for ronda in range(1, estilo.rondas + 1):
            ss = semillas(fila.id, ronda, estilo.semillas, tanda)
            aviso(f"  {fila.id}: ronda {ronda}, {len(ss)} semillas")
            ancho_g, alto_g = estilo.ancho, estilo.alto
            if recorta_despues(fila, estilo):  # 0.15.7: más grande, para que el recorte no haya que ampliarlo tanto
                ancho_g, alto_g = int(estilo.ancho * 1.5) // 16 * 16, int(estilo.alto * 1.5) // 16 * 16
            pasos_g, acelerador_g = pasos_de(esc, estilo)
            if pasos_g != estilo.pasos:
                aviso(f"  {fila.id}: lleva algo en las manos: {pasos_g} pasos sin acelerador (unos minutos)")
            pedidos = [dict(prompt=prompts["pose"], referencias=refs, semilla=s, ancho=ancho_g, alto=alto_g,
                            prefijo=f"{sub}/{fila.id}_r{ronda}_s{s}_pose", pasos=pasos_g, motor=estilo.modelo,
                            acelerador=acelerador_g) for s in ss]
            # con Qwen y poca RAM (el portátil), se vacía la memoria antes y después del juez; con mucha, no
            vaciar = estilo.modelo == "qwen" and hasattr(comfy, "liberar") and getattr(comfy, "memoria_justa", lambda: True)()

            def hacer(pedidos_: list[dict]) -> list[dict]:
                """Dibuja, pinta o mide y juzga esas candidatas."""
                poses = comfy.generar_varias(pedidos_)
                if vaciar:
                    comfy.liberar()  # Qwen ocupa casi toda la RAM: fuera antes de cargar el juez (ComfyUI se cerraba)
                cands = []
                for h in poses:
                    nombre = f"{fila.id}_r{ronda}_s{h.semilla}_pose.png"
                    escribir_seguro(cand_dir / nombre, h.datos)
                    cands.append({"hecha": h, "archivo": nombre, "archivo_pose": nombre})
                if prompts.get("pintado") == "puntos":
                    pintar_candidatas(comfy, esc, cands, cand_dir, sub, fila, ronda)
                elif necesita_puntos(esc, estilo, cfg):  # solo medir la pose (o las manos)
                    pintar_candidatas(comfy, esc, cands, cand_dir, sub, fila, ronda, pinta=False)
                elif prompts.get("pintar"):
                    pintadas = comfy.generar_varias([dict(
                        prompt=prompts["pintar"], referencias=[c["hecha"].salida.como_entrada], semilla=c["hecha"].semilla,
                        ancho=estilo.ancho, alto=estilo.alto, prefijo=f"{sub}/{fila.id}_r{ronda}_s{c['hecha'].semilla}_rojo",
                        pasos=estilo.pasos) for c in cands])
                    if necesita_puntos(esc, estilo, cfg):
                        pintar_candidatas(comfy, esc, cands, cand_dir, sub, fila, ronda, pinta=False)
                    for c, h in zip(cands, pintadas):
                        h.segundos = round(h.segundos + c["hecha"].segundos, 1)
                        nombre = f"{fila.id}_r{ronda}_s{h.semilla}_rojo.png"
                        escribir_seguro(cand_dir / nombre, h.datos)
                        c["hecha"], c["archivo"] = h, nombre
                juzgar(comfy, estilo, esc, cands, calib)
                if vaciar:
                    comfy.liberar()  # y el juez fuera antes de volver a cargar Qwen
                return cands

            if estilo.una_a_una:
                # 0.10.10: una a una; la primera con un 100 (todo bien, sin avisos) se queda y no se dibujan más
                candidatas = []
                for i, pedido in enumerate(pedidos, 1):
                    c = hacer([pedido])[0]
                    candidatas.append(c)
                    solo_fondo = all(not x["critico"] and x["id"] in AVISOS_DE_FONDO for x in c["checks"] if not x["ok"])
                    if c["pasa"] and solo_fondo:
                        aviso(f"  {fila.id}: la candidata {i} vale (nota {c['nota']}); no hago más")
                        break
            else:
                candidatas = hacer(pedidos)
            todas += [(c, ronda) for c in candidatas]
            buenas = sorted((c for c in candidatas if c["pasa"]), key=lambda c: -c["nota"])
            fallos = [x["id"] for c in candidatas for x in c["checks"] if not x["ok"]]
            info = {"ronda": ronda, "prompts": dict(prompts), "candidatas": [_resumen_candidata(c, ronda) for c in candidatas]}
            rondas.append(info)
            if buenas:
                elegida = (buenas[0], ronda)
                break
            # Los fallos que más se repiten primero: así la frase de lo que más falla va antes.
            orden = sorted(dict.fromkeys(fallos), key=lambda f: -fallos.count(f))
            prompts, añadidas = reescribir(prompts, orden, esc, reglas)
            info["reescrito"] = añadidas
            if ronda < estilo.rondas:
                aviso(f"  {fila.id}: ninguna pasa en la ronda {ronda}; " + ("reescribo el prompt" if añadidas else "repito con otras semillas"))
            else:
                aviso(f"  {fila.id}: ninguna pasa en la ronda {ronda}; me quedo con la de más nota")

        def pasada(c: dict, ronda_c: int) -> tuple[dict | None, tuple[Hecha, dict] | None]:
            """(lo que vio el juez en las manos de cerca, el arreglo de la pasada o None). Si las manos ya están
            bien, no se rehacen (0.10.5)."""
            mirada = mirar_manos(comfy, cfg, estilo, esc, c, cand_dir, sub, fila, ronda_c)
            solo = None
            if mirada is not None:
                if mirada["bien"] is None:
                    aviso(f"  {fila.id}: {mirada['motivo']}")
                    return mirada, None
                aviso(f"  {fila.id}: " + ("las manos ya están bien, no las rehago" if mirada["bien"]
                                          else f"manos de cerca: {mirada['motivo']}; las rehago"))
                if mirada["bien"]:
                    return mirada, None
                if mirada["manos"]:
                    solo = {m["lado"] for m in mirada["manos"] if not m["ok"]}
            return mirada, arreglar_manos(comfy, cfg, estilo, esc, c, cand_dir, sub, fila, ronda_c, aviso, solo)

        if elegida is None:  # la de más nota de todas, para revisar a mano
            c, ronda_elegida = max(todas, key=lambda x: x[0]["nota"])
            revision_manual = True
            cand_info = _resumen_candidata(c, ronda_elegida)
            hecha = c["hecha"]
            # La pasada de manos también: de frente, el juez solía rechazarlas todas por la palma, justo lo que
            # arregla la mano de la biblioteca, y así no se hacía nunca (17/11/2026). Luego el juez la vuelve a mirar.
            mirada, arreglo = pasada(c, ronda_elegida)
            if arreglo:
                hecha, manos_info = arreglo
                otra = juzgar_arreglada(comfy, estilo, esc, c, hecha, manos_info, calib, sub)
                manos_info["juez_tras_manos"] = {"pasa": otra["pasa"], "nota": otra["nota"],
                                                 "fallos": [x["id"] for x in otra["checks"] if not x["ok"]]}
                aviso(f"  {fila.id}: tras la pasada de manos, " + ("ya pasa el juez" if otra["pasa"] else "sigue sin pasar"))
                if otra["pasa"]:
                    revision_manual = False
                    cand_info = {**cand_info, "pasa": True, "nota": otra["nota"], "veredicto": otra["veredicto"],
                                 "checks": otra["checks"], "respuesta_juez": otra.get("respuesta", "")}
        else:
            revision_manual = False
            c, ronda_elegida = elegida
            cand_info = _resumen_candidata(c, ronda_elegida)
            hecha = c["hecha"]
            mirada, arreglo = pasada(c, ronda_elegida)
            if arreglo:
                # 0.10.15: el juez vuelve a mirar la imagen arreglada; antes se daba por buena sin mirarla y salieron
                # una cara borrada y una mancuerna de más (bg07). Si ya no pasa, se queda la candidata sin rehacer.
                otra = juzgar_arreglada(comfy, estilo, esc, c, arreglo[0], arreglo[1], calib, sub)
                arreglo[1]["juez_tras_manos"] = {"pasa": otra["pasa"], "nota": otra["nota"],
                                                 "fallos": [x["id"] for x in otra["checks"] if not x["ok"]]}
                if otra["pasa"]:
                    hecha, manos_info = arreglo
                    cand_info = {**cand_info, "nota": otra["nota"], "veredicto": otra["veredicto"],
                                 "checks": otra["checks"], "respuesta_juez": otra.get("respuesta", "")}
                else:
                    aviso(f"  {fila.id}: con las manos rehechas ya no pasa el juez: me quedo con la de antes")
                    manos_info = {"descartada": True, "juez_tras_manos": arreglo[1]["juez_tras_manos"],
                                  "mano_biblioteca": arreglo[1].get("mano_biblioteca")}
                    arreglo = None
        if mirada is not None:
            manos_info = {**(manos_info or {}), "mirada": mirada, "pasada": arreglo is not None}
        repaso = None
        if necesita_repaso(esc, estilo) and getattr(hecha, "salida", None) is not None:  # 0.15.1
            refs_repaso = [hecha.salida.como_entrada]
            if estilo.ref_mancuerna is not None and estilo.ref_mancuerna.is_file():
                refs_repaso.append(_subir(comfy, estilo.ref_mancuerna, sub))
            texto_repaso = REPASO_MANCUERNAS.format(cuantas=cuantas_mancuernas(fila.escena_en))
            if len(refs_repaso) < 2:
                texto_repaso = texto_repaso.replace("looks exactly like the dumbbell in image 2: ", "is ")
            try:
                nueva = comfy.generar_varias([dict(prompt=texto_repaso, referencias=refs_repaso, semilla=hecha.semilla or 1,
                                                   ancho=estilo.ancho, alto=estilo.alto, prefijo=f"{sub}/{fila.id}_repaso",
                                                   pasos=estilo.pasos, motor=estilo.modelo, acelerador=estilo.acelerador)])[0]
                nombre_repaso = f"{fila.id}_t{tanda}_repaso.png"
                escribir_seguro(cand_dir / nombre_repaso, nueva.datos)  # el repaso tal cual, para comparar
                mezcla, cambio = mezclar_repaso(hecha.datos, nueva.datos)
                repaso = {"antes": cand_info["archivo"], "despues": nombre_repaso, "segundos": nueva.segundos,
                          "prompt": texto_repaso, "cambio": round(cambio, 5)}
                hecha = replace(nueva, datos=mezcla)
                aviso(f"  {fila.id}: mancuernas repasadas")
            except ErrorComfy as exc:
                repaso = {"error": str(exc)}
                aviso(f"  {fila.id}: no he podido repasar las mancuernas ({exc}); me quedo con la de antes")
        afinado = None
        if necesita_afinado(esc, estilo):  # 0.15.11: la pasada media sobre la imagen hecha
            try:
                antes = f"{fila.id}_t{tanda}_antes_de_afinar.png"
                escribir_seguro(cand_dir / antes, hecha.datos)
                inicio = comfy.subir(hecha.datos, f"{fila.id}_afinar-{hashlib.sha1(hecha.datos).hexdigest()[:10]}.png",
                                     sub)
                with Image.open(io.BytesIO(hecha.datos)) as im_hecha:
                    aw, ah = im_hecha.size
                nivel = nivel_afinado(esc, estilo)
                aviso(f"  {fila.id}: lleva pesas: pasada de afinado de las manos ({estilo.pasos_afinado} pasos al "
                      f"{int(nivel * 100)} %)")
                texto_fino = prompts["pose"] + (" " + MANOS_AFINADO if lleva_mancuernas(esc) else "")
                fina = comfy.generar_varias([dict(
                    prompt=texto_fino, referencias=refs, semilla=hecha.semilla or 1, ancho=aw, alto=ah,
                    prefijo=f"{sub}/{fila.id}_afinado", pasos=estilo.pasos_afinado, motor=estilo.modelo,
                    acelerador=False, inicio=inicio, denoise=nivel)])[0]
                afinado = {"antes": antes, "denoise": nivel, "pasos": estilo.pasos_afinado,
                           "segundos": fina.segundos}
                hecha = replace(fina, semilla=hecha.semilla)
            except ErrorComfy as exc:
                afinado = {"error": str(exc)}
                aviso(f"  {fila.id}: no he podido afinar ({exc}); me quedo con la de 8 pasos")
    recorte = None
    if recorta_despues(fila, estilo):
        hecha = replace(hecha, datos=recortar_cerca(hecha.datos, estilo.ancho, estilo.alto,
                                                    0.78 if lleva_pesas(esc) else 0.62, franja_de(fila.escena_en)))
        recorte = "una parte del cuerpo"
        aviso(f"  {fila.id}: primer plano recortado de la imagen entera")
    usado = rondas[ronda_elegida - 1]["prompts"]
    juez = {"nota": cand_info["nota"], "veredicto": cand_info["veredicto"], "pasa": cand_info["pasa"],
            "rondas": len(rondas), "tanda": tanda, "revision_manual": revision_manual, "candidata": cand_info["archivo"],
            "checks": cand_info["checks"], "segundos_total": round(time.monotonic() - t0, 1)}
    ruta = _guardar_version(ep, cfg, fila, estilo, hecha, {
        "tipo": "nueva", "prompt": usado["pose"], "prompt_pintar": usado.get("pintar"),
        "pintado": usado.get("pintado") or ("flux" if usado.get("pintar") else None), "extra": extra.strip(),
        "prompt_editado": bool(prompt and prompt.strip()), "semilla": cand_info["semilla"],
        "referencias": [r.name for r in referencias_de(esc, estilo)], "vista": esc.vista, "ejercicio": esc.ejercicio,
        "fase": esc.fase, "zona_roja": esc.musculo.clave if esc.musculo else (esc.zona or ""), "juez": juez,
        "manos": manos_info, "repaso": repaso, "recorte": recorte, "afinado": afinado,
    })
    ep.usar(fila.id, ruta.name)
    if revision_manual:
        ep.marcar_redo(fila.id)
    _guardar_informe(ep, fila, esc, rondas, ruta.name, juez)
    return ruta


def corregir_escena_ejercicio(ep, cfg: Config, comfy: ClienteComfy, id_: str, instruccion: str, base_archivo: str | None = None,
                              aviso=print) -> Path:
    """Edita la imagen en uso (o la versión `base_archivo`) con una instrucción, en ComfyUI: la imagen es la
    única referencia. Sale una corrección (E01-006_v1_c1) y se pone en uso. Sin juez: la miras tú."""
    fila = ep.fila(id_)
    estilo = cargar_estilo(ep.carpeta)
    base = ep.imagenes / base_archivo if base_archivo else ep.actual(fila.id)
    if base is None or not base.is_file():
        raise ValueError(f"{fila.id} no tiene imagen que corregir.")
    texto = (f"{instruccion.strip().rstrip('.')}. Keep everything else exactly identical: the same character, the same pose, "
             "the same outlines, the same colors and the same background.")
    with CERROJO:
        comfy.vivo()
        ref = _subir(comfy, base, f"imagenes-lucian/{ep.nombre}")
        meta_base = leer_json(registro_de(base))
        semilla = int(meta_base.get("semilla") or semillas(fila.id, 9, 1)[0])
        hecha = comfy.generar_varias([dict(prompt=texto, referencias=[ref], semilla=semilla, ancho=estilo.ancho,
                                           alto=estilo.alto, prefijo=f"imagenes-lucian/{ep.nombre}/{fila.id}_correccion",
                                           pasos=estilo.pasos, motor=estilo.modelo, acelerador=estilo.acelerador)])[0]
    stem = siguiente_correccion(ep.imagenes, base)
    ruta = _guardar_version(ep, cfg, fila, estilo, hecha, {
        "tipo": "correccion", "instruccion": instruccion.strip(), "prompt": texto, "basada_en": base.name,
        "metodo": "imagen_adjunta", "referencias": [base.name], "semilla": semilla,
    }, stem=stem)
    ep.usar(fila.id, ruta.name)
    return ruta


# --------------------------------------------------------------------------
# Arreglar una zona (0.12): solo lo que está mal, con una referencia si se quiere
# --------------------------------------------------------------------------
# El creador marca un recuadro sobre la imagen y escribe qué hay que arreglar. Se recorta esa zona con margen (FLUX ve
# alrededor y mantiene el dibujo), se redibuja a 768 px con la instrucción y, si la hay, una imagen de referencia como
# «image 2», y se pega SOLO dentro del recuadro, con el borde suave, igualando los tonos con lo de fuera y encajando
# las líneas si FLUX lo ha corrido unos píxeles (lo de la pasada de manos). Lo de fuera del recuadro no cambia.
MARGEN_ZONA = 0.5  # contexto alrededor del recuadro, en proporción de su lado mayor
LADO_ZONA = 768  # px del lado mayor con el que trabaja FLUX
CARPETA_REFS_ZONA = Path("refs") / "zonas"  # dentro del episodio: las referencias que da el creador


def prompt_zona(instruccion: str, estilo: Estilo, con_referencia: bool) -> str:
    texto = (f"Image 1 is a close-up crop of a flat 2D cartoon illustration. Redraw image 1 with exactly the same "
             f"framing and change only this: {instruccion.strip().rstrip('.')}. Keep everything else exactly "
             f"identical: the same character, the same pose, the same outlines, the same colors and the same "
             f"background. Flat 2D vector art style: {estilo.estilo}.")
    if con_referencia:
        texto += (" Use image 2 only as a visual reference for how that part should look; do not copy anything else "
                  "from image 2.")
    return texto


def caja_de_zona(caja, ancho: int, alto: int) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
    """(el recuadro comprobado (x, y, w, h), el recorte con margen (x0, y0, x1, y1)). El recorte es cuadrado si cabe
    (así se pueden encajar las líneas) y nunca se sale de la imagen."""
    try:
        x, y, w, h = (int(round(float(v))) for v in caja)
    except (TypeError, ValueError):
        raise ValueError("Marca sobre la imagen el recuadro que hay que arreglar.")
    x, y = max(0, min(x, ancho - 1)), max(0, min(y, alto - 1))
    w, h = max(0, min(w, ancho - x)), max(0, min(h, alto - y))
    if w < 12 or h < 12:
        raise ValueError("El recuadro es demasiado pequeño: márcalo un poco más grande.")
    lado = int(max(w, h) * (1 + 2 * MARGEN_ZONA))
    cx, cy = x + w / 2, y + h / 2
    if lado <= min(ancho, alto):
        x0 = int(max(0, min(cx - lado / 2, ancho - lado)))
        y0 = int(max(0, min(cy - lado / 2, alto - lado)))
        return (x, y, w, h), (x0, y0, x0 + lado, y0 + lado)
    m = int(max(w, h) * MARGEN_ZONA)
    return (x, y, w, h), (max(0, x - m), max(0, y - m), min(ancho, x + w + m), min(alto, y + h + m))


def pegar_zona(im: Image.Image, rehecho: Image.Image, recorte: tuple[int, int, int, int],
               caja: tuple[int, int, int, int]) -> Image.Image:
    """Pega `rehecho` (el recorte redibujado, de cualquier tamaño) solo dentro de `caja`, con el borde suave."""
    x0, y0, x1, y1 = recorte
    x, y, w, h = caja
    base = im.convert("RGB")
    viejo = base.crop(recorte)
    nuevo = rehecho.convert("RGB").resize(viejo.size, Image.LANCZOS)
    dentro = Image.new("L", viejo.size, 0)
    ImageDraw.Draw(dentro).rectangle([x - x0, y - y0, x - x0 + w - 1, y - y0 + h - 1], fill=255)
    fuera = dentro.point(lambda v: 0 if v else 255)
    nuevo = manos.igualar_tonos(nuevo, viejo, fuera)  # la claridad de lo de fuera, donde los dos dibujan lo mismo
    if viejo.width == viejo.height:
        dx, dy = manos.registrar(viejo, nuevo, dentro)
        nuevo = manos.mover(nuevo, dx, dy, viejo)
    # el borde se difumina solo hacia dentro: fuera del recuadro no cambia ni un píxel
    suave = max(2, min(w, h) // 14)
    mascara = dentro.filter(ImageFilter.MinFilter(2 * suave + 1)).filter(ImageFilter.GaussianBlur(suave / 2))
    mascara = ImageChops.multiply(mascara, dentro)
    out = base.copy()
    out.paste(nuevo, (x0, y0), mascara)
    return out


def arreglar_zona(ep, cfg: Config, comfy: ClienteComfy, id_: str, instruccion: str, caja, base_archivo: str | None = None,
                  referencia: str | None = None, aviso=print) -> Path:
    """Arregla solo el recuadro `caja` (x, y, ancho, alto, en px de la imagen) de la imagen en uso (o de la versión
    `base_archivo`), con una instrucción y, si se da, una imagen de referencia (`referencia`: su nombre en
    refs/zonas/ del episodio). Sale una corrección (…_v1_c1) y se pone en uso. Sin juez: la miras tú."""
    fila = ep.fila(id_)
    estilo = cargar_estilo(ep.carpeta)
    if not (instruccion or "").strip():
        raise ValueError("Escribe qué hay que arreglar en la zona.")
    base = ep.imagenes / base_archivo if base_archivo else ep.actual(fila.id)
    if base is None or not base.is_file():
        raise ValueError(f"{fila.id} no tiene imagen que arreglar.")
    ruta_ref = None
    if referencia:
        ruta_ref = ep.carpeta / CARPETA_REFS_ZONA / Path(referencia).name
        if not ruta_ref.is_file():
            raise ValueError(f"No encuentro la imagen de referencia {Path(referencia).name}.")
    with Image.open(base) as im:
        im = im.convert("RGB")
    (x, y, w, h), recorte = caja_de_zona(caja, im.width, im.height)
    trozo = im.crop(recorte)
    escala = LADO_ZONA / max(trozo.size)
    tw = max(64, int(round(trozo.width * escala / 16)) * 16)
    th = max(64, int(round(trozo.height * escala / 16)) * 16)
    buf = io.BytesIO()
    trozo.resize((tw, th), Image.LANCZOS).save(buf, "PNG")
    datos = buf.getvalue()
    texto = prompt_zona(instruccion, estilo, ruta_ref is not None)
    semilla = int(hashlib.sha1(f"{fila.id}|{base.name}|{time.time()}".encode()).hexdigest()[:8], 16) % 2_000_000_000
    sub = f"imagenes-lucian/{ep.nombre}"
    with CERROJO:
        comfy.vivo()
        refs = [comfy.subir(datos, f"{fila.id}_zona-{hashlib.sha1(datos).hexdigest()[:10]}.png", sub)]
        if ruta_ref is not None:
            refs.append(_subir(comfy, ruta_ref, sub))
        aviso(f"  {fila.id}: arreglo la zona {w}×{h} px en ({x}, {y})")
        hecha = comfy.generar_varias([dict(prompt=texto, referencias=refs, semilla=semilla, ancho=tw, alto=th,
                                           prefijo=f"{sub}/{fila.id}_zona", pasos=estilo.pasos, motor=estilo.modelo,
                                           acelerador=estilo.acelerador)])[0]
    with Image.open(io.BytesIO(hecha.datos)) as rehecho:
        out = pegar_zona(im, rehecho, recorte, (x, y, w, h))
    buf = io.BytesIO()
    out.save(buf, "PNG")
    hecha_final = Hecha(buf.getvalue(), hecha.salida, hecha.prompt_id, hecha.segundos, semilla)
    stem = siguiente_correccion(ep.imagenes, base)
    ruta = _guardar_version(ep, cfg, fila, estilo, hecha_final, {
        "tipo": "correccion", "metodo": "zona", "instruccion": instruccion.strip(), "prompt": texto,
        "basada_en": base.name, "caja": [x, y, w, h], "recorte": list(recorte),
        "referencias": [base.name] + ([ruta_ref.name] if ruta_ref else []), "semilla": semilla,
    }, stem=stem)
    ep.usar(fila.id, ruta.name)
    return ruta


def guardar_referencia_zona(ep, id_: str, datos: bytes) -> str:
    """Guarda en refs/zonas/ del episodio la imagen de referencia que da el creador para arreglar una zona (en PNG,
    con una huella en el nombre: nunca se sobrescribe otra). Devuelve su nombre."""
    with Image.open(io.BytesIO(datos)) as im:
        im = im.convert("RGB")
        im.thumbnail((1536, 1536))
        buf = io.BytesIO()
        im.save(buf, "PNG")
    png = buf.getvalue()
    nombre = f"{id_}_{hashlib.sha1(png).hexdigest()[:10]}.png"
    destino = ep.carpeta / CARPETA_REFS_ZONA / nombre
    if not destino.is_file():
        destino.parent.mkdir(parents=True, exist_ok=True)
        escribir_seguro(destino, png)
    return nombre


def usar_candidata(ep, cfg: Config, id_: str, archivo: str) -> Path:
    """Pone en uso una candidata que el juez descartó (o eligió): sale como versión nueva."""
    fila = ep.fila(id_)
    estilo = cargar_estilo(ep.carpeta)
    nombre = Path(archivo).name
    if not nombre.startswith(f"{fila.id}_r"):
        raise ValueError(f"{nombre} no es una candidata de {fila.id}.")
    ruta = _carpeta_candidatas(ep) / nombre
    if not ruta.is_file():
        raise ValueError(f"No encuentro la candidata {nombre}.")
    info, prompts = None, {}
    for tanda in reversed(leer_json(carpeta_juez(ep) / f"{fila.id}.json").get("tandas", [])):
        for r in tanda.get("rondas", []):
            for c in r.get("candidatas", []):
                # también la de la pose sin pintar (…_pose.png) de una candidata pintada (0.10.7)
                if nombre in (c.get("archivo"), c.get("archivo_pose")) and info is None:
                    info, prompts = c, r.get("prompts", {})
    hecha = Hecha(ruta.read_bytes(), None, "", (info or {}).get("segundos") or 0, (info or {}).get("semilla"))
    meta = {"tipo": "nueva", "origen": f"candidata:{nombre}", "semilla": (info or {}).get("semilla")}
    if info:
        meta.update(prompt=prompts.get("pose", ""), prompt_pintar=prompts.get("pintar"), juez={
            "nota": info["nota"], "veredicto": info["veredicto"], "pasa": info["pasa"], "candidata": nombre,
            "checks": info["checks"], "elegida_a_mano": True})
    destino = _guardar_version(ep, cfg, fila, estilo, hecha, meta)
    ep.usar(fila.id, destino.name)
    return destino


# --------------------------------------------------------------------------
# Informe del juez y veredictos del creador
# --------------------------------------------------------------------------
def _guardar_informe(ep, fila: Fila, esc: Escena, rondas: list[dict], version: str, juez: dict) -> None:
    ruta = carpeta_juez(ep) / f"{fila.id}.json"
    d = leer_json(ruta) or {"id": fila.id, "tandas": []}
    d.setdefault("tandas", []).append({
        "fecha": ahora(), "version": version, "vista": esc.vista, "ejercicio": esc.ejercicio, "fase": esc.fase,
        "zona": esc.zona, "musculo": esc.musculo.nombre if esc.musculo else "", "checks_pedidos": esc.checks,
        "rondas": rondas, "elegida": juez["candidata"], "revision_manual": juez["revision_manual"], "nota": juez["nota"],
    })
    escribir_json(ruta, d)
    escribir_informe_csv(ep)


def tandas(ep) -> dict[str, dict]:
    """{id: última tanda} de todas las escenas con informe."""
    salida = {}
    carpeta = carpeta_juez(ep)
    if carpeta.is_dir():
        for ruta in sorted(carpeta.glob("*.json")):
            if ruta.name == "veredictos.json":
                continue
            d = leer_json(ruta)
            if d.get("tandas"):
                salida[d.get("id", ruta.stem)] = d["tandas"][-1]
    return salida


def veredictos(ep) -> dict:
    return leer_json(carpeta_juez(ep) / "veredictos.json")


def poner_veredicto(ep, archivo: str, veredicto: str) -> dict:
    """El creador dice si una candidata es buena, regular o mala («» para quitarlo)."""
    if veredicto not in ("buena", "regular", "mala", ""):
        raise ValueError("El veredicto es buena, regular o mala.")
    nombre = Path(archivo).name
    juez = None
    for t in tandas(ep).values():
        for r in t.get("rondas", []):
            for c in r.get("candidatas", []):
                if c.get("archivo") == nombre:
                    juez = c.get("veredicto")
    if juez is None:
        raise ValueError(f"{nombre} no está en ningún informe del juez.")
    ruta = carpeta_juez(ep) / "veredictos.json"
    d = leer_json(ruta)
    if veredicto:
        d[nombre] = {"humano": veredicto, "juez": juez, "fecha": ahora()}
    else:
        d.pop(nombre, None)
    escribir_json(ruta, d)
    escribir_informe_csv(ep)
    return acuerdo(d)


def acuerdo(v: dict) -> dict:
    """Cuánto coincide el juez con el creador (en las candidatas que el creador ha marcado)."""
    n = len(v)
    iguales = sum(1 for x in v.values() if x.get("humano") == x.get("juez"))
    # «buena o regular» frente a «mala»: lo que importa para elegir.
    sirve = sum(1 for x in v.values() if (x.get("humano") == "mala") == (x.get("juez") == "mala"))
    return {"marcadas": n, "iguales": iguales, "pct": round(100 * iguales / n) if n else None,
            "pct_sirve": round(100 * sirve / n) if n else None}


def informe(ep) -> dict:
    """Lo que enseña la página del juez: por escena, su última tanda con todas las candidatas."""
    v = veredictos(ep)
    escenas = []
    for id_, t in tandas(ep).items():
        cands = []
        for r in t.get("rondas", []):
            for c in r.get("candidatas", []):
                cands.append({**c, "prompts": r.get("prompts", {}), "elegida": c.get("archivo") == t.get("elegida"),
                              "humano": (v.get(c.get("archivo")) or {}).get("humano", ""), "reescrito": r.get("reescrito", [])})
        escenas.append({"id": id_, "fecha": t.get("fecha"), "version": t.get("version"), "vista": t.get("vista"),
                        "ejercicio": t.get("ejercicio"), "fase": t.get("fase"), "musculo": t.get("musculo"), "zona": t.get("zona"),
                        "checks_pedidos": t.get("checks_pedidos", {}), "revision_manual": t.get("revision_manual"),
                        "nota": t.get("nota"), "rondas": len(t.get("rondas", [])), "candidatas": cands})
    orden = {f.id: i for i, f in enumerate(ep.filas)}
    escenas.sort(key=lambda e: orden.get(e["id"], 10**6))
    return {"escenas": escenas, "acuerdo": acuerdo(v)}


def escribir_informe_csv(ep) -> Path:
    """juez/informe.csv: una línea por candidata (para analizarlo en Excel). Se rehace entero."""
    v = veredictos(ep)
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";")
    w.writerow(["id", "fecha", "ronda", "semilla", "candidata", "elegida", "nota", "veredicto_juez", "veredicto_creador",
                "fallos", "prompt_pose", "prompt_pintar"])
    for e in informe(ep)["escenas"]:
        for c in e["candidatas"]:
            fallos = "; ".join(f"{x['id']}: {x['motivo']}" for x in c.get("checks", []) if not x.get("ok"))
            w.writerow([e["id"], e["fecha"], c.get("ronda"), c.get("semilla"), c.get("archivo"), "sí" if c["elegida"] else "",
                        c.get("nota"), c.get("veredicto"), (v.get(c.get("archivo")) or {}).get("humano", ""), fallos,
                        c["prompts"].get("pose", ""), c["prompts"].get("pintar") or ""])
    ruta = carpeta_juez(ep) / "informe.csv"
    escribir_seguro(ruta, ("﻿" + salida.getvalue()).encode("utf-8"))  # con BOM: Excel lo abre bien
    return ruta


# --------------------------------------------------------------------------
# Plan del episodio (lo que enseña la web en Prompts y Revisión)
# --------------------------------------------------------------------------
def plan_ejercicios(ep, cfg: Config) -> list[dict]:
    from .generar import _version  # mismo formato de versiones que los episodios de Gemini

    estilo = cargar_estilo(ep.carpeta)
    musculos = cargar_musculos(cfg.raiz / "musculos.toml")
    checks_ep = checks_del_episodio(ep.carpeta)
    base = base_de(cfg)
    estado = ep.leer_estado()
    ultimas = tandas(ep)
    filas = []
    for fila in ep.filas:
        d = {
            "id": fila.id, "seccion": fila.seccion, "modo": fila.modo, "fondo_hex": fila.fondo_hex, "seg": fila.seg,
            "escena_en": fila.escena_en, "en_edicion": fila.en_edicion, "repite": fila.repite, "depende_de": None,
            "generable": fila.es_generable, "prompt": "", "bloques": [], "referencias": [], "avisos": [], "instruccion": "",
            "estado": "no_se_genera", "actual": None, "aprobada": None, "versiones": [], "prompt_cambiado": False,
            "entorno": "", "es_entorno": False, "usan_entorno": [], "elementos": [], "es_elemento": False,
            "es_referencia": False, "usan_elemento": [], "tipo_elemento": None, "espera_a": None, "esperas": [],
            "cuenta": {}, "redo": False, "es_plano_escala": False, "plano_escala": "", "usan_plano": [],
            "motor": "comfyui", "prompt_pintar": None, "vista": "", "ejercicio": fila.ejercicio, "fase": fila.fase,
            "zona_roja": fila.zona_roja, "juez": None,
        }
        if fila.es_generable:
            esc = escena_de(ep, cfg, estilo, musculos, fila, checks_ep, base)
            p = prompts_de(esc, estilo)
            d["prompt"], d["prompt_pintar"], d["vista"] = p["pose"], p["pintar"], esc.vista
            d["avisos"] = esc.avisos
            d["referencias"] = [esc.ref_personaje.name] + (
                [f"{esc.biblioteca.name} (biblioteca de poses)"] if esc.biblioteca else
                [f"{esc.coleccion.name} (colección del canal"
                 + {"exacta": "", "suelta": ": otra vista o fase; la pose, del texto",
                    "parecida": f": {esc.coleccion_de}, un ejercicio parecido; solo el personaje y el dibujo",
                    "externa": ": referencia externa, solo la pose",
                    "simplyfitness": ": ilustración de Simply Fitness, solo la pose"}.get(
                     esc.coleccion_modo, "") + ")"] if esc.coleccion else
                [f"{esc.ejercicio}_{esc.fase}.jpg (Free Exercise DB)"] if esc.ejercicio and not estilo.simple else
                ["ninguna: la pose sale solo del texto"] if esc.ejercicio else [])
            if esc.gesto:  # 0.15.0
                d["referencias"].insert(1, f"{esc.gesto.name} (colección: gesto "
                                        + {"parecida": "parecido, como guía"}.get(esc.gesto_modo, "igual, se copia la postura")
                                        + f": «{esc.gesto_desc}»)")
            for tipo, ruta in extras_de(esc, estilo):  # 0.13.6 y 0.14.0
                d["referencias"].append(f"{ruta.name} (muestra de {tipo})")
            d["bloques"] = [f"vista: {esc.vista}"] + ([f"pose: {esc.ejercicio} ({'final' if esc.fase else 'inicio'})"
                                                     + (" · de la biblioteca" if esc.biblioteca else
                                                        " · de la colección" if esc.coleccion else "")]
                                                    if esc.ejercicio else [])
            d["pintado"] = p.get("pintado") or ("flux" if p["pintar"] else None)
            d["bloques"] += [f"rojo: {esc.musculo.nombre if esc.musculo else 'zona escrita'}"
                             + (" · lo pinta el programa" if p.get("pintado") == "puntos" else " · 2 pasadas" if p["pintar"] else "")
                             ] if esc.zona else ["sin rojo"]
            d["checks"] = esc.checks
            d["versiones"] = [_version(x) for x in ep.versiones(fila.id)]
            for v, x in zip(d["versiones"], ep.versiones(fila.id)):
                meta = leer_json(registro_de(x))
                v["juez"] = meta.get("juez")
                v["prompt_pintar"] = meta.get("prompt_pintar")
            actual = ep.actual(fila.id, estado)
            aprobada = ep.aprobada(fila.id, estado)
            d["actual"] = actual.name if actual else None
            d["aprobada"] = aprobada.name if aprobada else None
            d["redo"] = bool(not aprobada and ep.en_redo(fila.id, estado))
            d["estado"] = "aprobada" if aprobada else "pendiente" if actual else "sin_imagen"
            if actual is not None:
                meta = leer_json(registro_de(actual))
                d["juez"] = meta.get("juez")
                if meta.get("tipo") == "nueva" and meta.get("prompt") and not meta.get("prompt_editado") and not meta.get("origen"):
                    ahora_p = prompts_de(esc, estilo, meta.get("extra", ""))["pose"]
                    d["prompt_cambiado"] = " ".join(ahora_p.split()) != " ".join(meta["prompt"].split()) and \
                        not set(meta["prompt"].split()) >= set(ahora_p.split())  # una ronda reescrita no cuenta
            t = ultimas.get(fila.id)
            if t and d["juez"] is None:
                d["juez"] = {"nota": t.get("nota"), "revision_manual": t.get("revision_manual")}
        elif fila.modo == "solo_texto":
            d["estado"] = "solo_texto"
        elif fila.repite:
            d["estado"] = "repetir"
        filas.append(d)
    return filas


def estilo_para_la_web(ep, cfg: Config) -> dict:
    """La pestaña Estilo de un episodio de ejercicios."""
    e = cargar_estilo(ep.carpeta)
    musculos = cargar_musculos(cfg.raiz / "musculos.toml")
    return {
        "ejercicios": True, "fecha": e.fecha, "canal": e.canal, "personaje": e.personaje, "estilo": e.estilo,
        "referencias": [{"vista": v, "archivo": r.name, "existe": r.is_file()} for v, r in e.referencias.items()],
        "plantillas": {"ejercicio": e.plantilla_ejercicio, "personaje": e.plantilla_personaje, "pintar": e.plantilla_pintar,
                       "rojo_una_pasada": e.plantilla_rojo_una_pasada, "material": e.plantilla_material,
                       "sin_material": e.plantilla_sin_material},
        "generacion": {"ancho": e.ancho, "alto": e.alto, "pasos": e.pasos, "dos_pasadas": e.dos_pasadas, "pintado": e.pintado,
                       "semillas": e.semillas, "rondas": e.rondas, "juez_visual": e.juez_visual},
        "musculos": [{"clave": m.clave, "nombre": m.nombre, "vistas": sorted(m.zonas), "fuentes": m.fuentes} for m in musculos.values()],
        "archivo": str(ep.carpeta / ARCHIVO_ESTILO),
    }


def segundos_por_imagen(estilo: Estilo) -> int:
    """Lo que tarda una imagen: FLUX.2 klein, ~14 s en el portátil (medido el 16/11/2026). Qwen-Image-Edit en la A40
    alquilada: 31 s con el acelerador de 8 pasos (medido en bg10, 21/11/2026); ~19 s con el de 4 (0.13.5, sin medir);
    ~150 s con 40 pasos (y cfg 4, que hace cada paso dos veces; sin medir)."""
    if estilo.modelo == "qwen":
        if not estilo.acelerador:
            return 150
        return 19 if estilo.pasos <= 4 else 31
    return 14


def minutos_por_escena(estilo: Estilo, con_rojo: bool) -> float:
    """Estimación: segundos_por_imagen por candidata y ~4 s por juicio, más los cambios de modelo."""
    flux_pinta = con_rojo and estilo.dos_pasadas and estilo.pintado == "flux"
    imagenes = estilo.semillas * (2 if flux_pinta else 1)
    poses = estilo.semillas * 3 if con_rojo and estilo.dos_pasadas and not flux_pinta else 0  # DWPose y pintar: ~3 s
    return round((imagenes * segundos_por_imagen(estilo) + poses + (estilo.semillas * 4 if estilo.juez_visual else 0)
                  + 20) / 60, 1)


# --------------------------------------------------------------------------
# Biblioteca de poses del canal (0.10.2)
# --------------------------------------------------------------------------
# Cada imagen que el creador aprueba de un ejercicio se guarda SIN el rojo (la pasada de la pose) en
# biblioteca-poses/<canal>/<ejercicio>_<fase>_<vista>.png. La próxima vez que salga ese ejercicio, en esa fase
# y esa vista, es la «image 2» en vez de la foto de Free Exercise DB: el modelo copia mucho mejor la pose, las
# manos y las mancuernas de un dibujo de su mismo estilo que de una foto. La primera aprobada se queda; para
# cambiarla, se borra el archivo (o se aprueba otra con «usar como pose de la biblioteca»).
CARPETA_BIBLIOTECA = "biblioteca-poses"


def _slug(texto: str) -> str:
    s = "".join(c.lower() if c.isalnum() else "-" for c in (texto or "").strip())
    while "--" in s:
        s = s.replace("--", "-")
    return s.strip("-") or "canal"


def carpeta_biblioteca(cfg: Config, estilo: Estilo) -> Path:
    return cfg.raiz / CARPETA_BIBLIOTECA / _slug(estilo.canal)


def nombre_biblioteca(ejercicio: str, fase: int, vista: str) -> str:
    return f"{ejercicio}_{int(fase)}_{vista}.png"


def pose_de_biblioteca(cfg: Config, estilo: Estilo, ejercicio: str, fase: int, vista: str) -> Path | None:
    ruta = carpeta_biblioteca(cfg, estilo) / nombre_biblioteca(ejercicio, fase, vista)
    return ruta if ruta.is_file() else None


# --------------------------------------------------------------------------
# La colección del canal como referencia de pose (0.10.6)
# --------------------------------------------------------------------------
# Con una imagen del canal (el mismo personaje y estilo) como «image 2», FLUX copia la pose sin copiar a una persona
# real: con la foto de Free Exercise DB salían pelo, sombras y la pose «típica» (flexiones de bg05, 19/11/2026). Las
# copias renombradas de herramientas/renombrar_coleccion.py se llaman <Ejercicio>_<vista>_<fase>[_rojo-…][_tecnica-mal]
# __<original>. Una sola referencia: con dos salían dos personajes o brazos de más (prueba de 10, 19/11/2026).
# Tres maneras de usarla (el creador, 19/11/2026: «si hay alguna parecida, usándola pero cambiando la pose con el
# prompt, pero que sea todo fiel»):
#   «exacta»   el mismo ejercicio, la misma vista y una fase que no choca: se copia la pose (plantilla biblioteca);
#   «suelta»   el mismo ejercicio en otra vista o fase: el personaje, el material y el agarre; pose y cámara, del texto;
#   «parecida» otro ejercicio parecido (no hay ninguna del mismo): solo el personaje y el dibujo; todo lo demás, del texto.
CARPETA_COLECCION = "coleccion"
VISTAS_CERCANAS = {"frontal": ("tres_cuartos",), "lateral": ("tres_cuartos",), "tres_cuartos": ("frontal", "lateral"),
                   "espalda": ()}
FASES_COLECCION = {0: "inicio", 1: "fin"}
# Palabras de los nombres que no dicen qué movimiento es (para buscar un ejercicio parecido)
PALABRAS_MATERIAL = {"dumbbell", "barbell", "cable", "kettlebell", "machine", "band", "bodyweight", "smith", "ez",
                     "plate", "towel", "weighted", "bar"}
PALABRAS_SUELTAS = {"with", "the", "on", "one", "arm", "single", "to", "a", "of", "and", "standing", "seated", "lying",
                    "incline", "decline", "wide", "close", "grip", "reverse", "hold", "isometric", "alternate",
                    "alternating", "two", "front", "side", "back", "overhead", "bent", "over", "high", "low"}
_CACHE_COLECCION: dict[tuple[str, int], list[str]] = {}


@dataclass
class RefColeccion:
    ruta: Path
    modo: str  # «exacta», «suelta» o «parecida»
    ejercicio: str  # la carpeta de la colección (en «parecida», otro ejercicio)
    mismo_material: bool = True  # lleva el material de la escena (según lo que apuntó el juez al clasificarla)


# El material de la escena (Free Exercise DB) → la palabra que lo delata en lo que apuntó el juez de cada imagen
PALABRA_MATERIAL = {"dumbbell": "dumbbell", "barbell": "barbell", "kettlebells": "kettlebell", "cable": "cable",
                    "machine": "machine", "e-z curl bar": "bar", "bands": "band"}
_CACHE_MATERIALES: dict[tuple[str, int], dict[str, list[str]]] = {}


def _materiales_de(coleccion: Path) -> dict[str, list[str]]:
    """{nombre original en minúsculas: material que vio el juez} de coleccion/<nombre>/juez.jsonl (recordado mientras
    no cambie)."""
    ruta = coleccion / "juez.jsonl"
    try:
        clave = (str(ruta), ruta.stat().st_mtime_ns)
    except OSError:
        return {}
    if clave not in _CACHE_MATERIALES:
        res = {}
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            try:
                f = json.loads(linea)
                res[str(f["archivo"]).lower()] = [str(x).lower() for x in (f.get("respuesta") or {}).get("equipment") or []]
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        _CACHE_MATERIALES[clave] = res
    return _CACHE_MATERIALES[clave]


def mismo_material(nombre: str, equipo: str, materiales: dict[str, list[str]]) -> bool:
    """¿La imagen de la colección (nombre de la copia) lleva el material de la escena? Si no se sabe, sí."""
    original = nombre.split("__", 1)[1].lower() if "__" in nombre else ""
    visto = materiales.get(original)
    equipo = (equipo or "").strip().lower()
    if visto is None or not equipo:
        return True
    if equipo in ("body only", "none"):
        return not any(p in v for v in visto for p in PALABRA_MATERIAL.values())
    palabra = PALABRA_MATERIAL.get(equipo)
    return True if not palabra else any(palabra in v for v in visto)


def _archivos_de(carpeta: Path) -> list[str]:
    """Los nombres de las imágenes de una carpeta, recordados mientras no cambie (la web lo pide en cada sondeo)."""
    try:
        clave = (str(carpeta), carpeta.stat().st_mtime_ns)
    except OSError:
        return []
    if clave not in _CACHE_COLECCION:
        _CACHE_COLECCION[clave] = sorted(p.name for p in carpeta.iterdir()
                                         if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    return _CACHE_COLECCION[clave]


def datos_de_coleccion(nombre: str, ejercicio: str) -> dict:
    """Vista, fase, si lleva rojo y si es «técnica mal», sacados del nombre de una copia de la colección."""
    resto = "_" + nombre.split("__", 1)[0][len(ejercicio):].strip("_") + "_"
    return {"vista": next((v for v in ("tres_cuartos", "frontal", "lateral", "espalda") if f"_{v}_" in resto), ""),
            "fase": next((f for f in ("inicio", "fin", "medio", "estatica") if f"_{f}_" in resto), ""),
            "rojo": "_rojo-" in resto, "tecnica_mal": "_tecnica-mal_" in resto}


def _palabras(ejercicio: str) -> set[str]:
    """Las palabras de movimiento de un id («Barbell_Curl» → {"curl"}; «Leg_Extensions» → {"leg", "extension"})."""
    res = set()
    for w in ejercicio.lower().replace("-", "_").split("_"):
        if len(w) > 5 and w.endswith(("ches", "shes", "sses", "xes")):
            w = w[:-2]  # «crunches» → «crunch» (con quitar la s quedaba «crunche» y no casaba con «Crunch»)
        elif len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        if w and w not in PALABRAS_MATERIAL and w not in PALABRAS_SUELTAS:
            res.add(w)
    return res


def _material_de(ejercicio: str, datos: dict | None) -> str:
    if datos and datos.get("equipment"):
        return str(datos["equipment"]).lower()
    palabras = ejercicio.lower().replace("-", "_").split("_")
    return next((m for m in ("dumbbell", "barbell", "cable", "kettlebell", "machine", "band", "towel", "plate")
                 if m in palabras),
                "body only" if "bodyweight" in palabras else "")


# 0.10.11: la fase que apuntó el juez al clasificar casi siempre es «medio», pero el nombre original de la imagen la
# dice («squat_bot», «lunge_top», «sqbot»). Se compara con lo que pide el texto de la escena.
def posicion_del_texto(texto: str) -> str:
    """«bot» (abajo) o «top» (arriba) según el texto de la escena, o «»."""
    t = (texto or "").lower()
    if any(s in t for s in ("bottom", "deep ", "knee just above the floor", "thighs parallel", "arms straight down",
                            "pushed straight down")):
        return "bot"
    if any(s in t for s in ("at the top", "top of the movement", "curled up", "fully extended above",
                            "chin above the bar", "chin over the bar")):
        return "top"
    return ""


def posicion_del_nombre(nombre: str) -> str:
    """«bot» o «top» según el nombre original de la imagen (lo que va tras «__»), o «»."""
    original = (nombre.split("__", 1)[1] if "__" in nombre else nombre).lower()
    trozos = [x for x in re.split(r"[^a-z]+", original) if x]
    if any(x in ("bot", "bottom") or x.endswith("bot") for x in trozos):
        return "bot"
    if any(x == "top" or x.endswith("top") for x in trozos):
        return "top"
    return ""


def _mejor_imagen(carpeta: Path, ejercicio: str, fase: int, vista: str, equipo: str = "",
                  materiales: dict | None = None, texto: str = "", sin_rojo: bool = False
                  ) -> tuple[tuple, Path, bool, bool] | None:
    """(clave, la imagen, si es «exacta», si lleva el material de la escena) de la mejor imagen de una carpeta de la
    colección para esa vista y fase. Desempatan, por este orden: la vista, la posición que pide el texto (abajo o
    arriba, según el nombre original), la fase apuntada, el material y que no lleve rojo."""
    mejor = None
    pedida = posicion_del_texto(texto)
    for nombre in _archivos_de(carpeta):
        d = datos_de_coleccion(nombre, ejercicio)
        if d["tecnica_mal"] or (sin_rojo and d["rojo"]):
            continue
        puntos_vista = (3 if d["vista"] == vista else 2 if d["vista"] in VISTAS_CERCANAS.get(vista, ()) else
                        1 if not d["vista"] else 0)
        tiene = posicion_del_nombre(nombre)
        pista = 1 if not pedida or not tiene else 2 if tiene == pedida else 0
        querida = FASES_COLECCION.get(fase, "")
        puntos_fase = 2 if d["fase"] == querida else 1 if d["fase"] in ("medio", "") else 0
        igual = mismo_material(nombre, equipo, materiales or {})
        clave = (puntos_vista, pista, puntos_fase, igual, not d["rojo"])
        if mejor is None or clave > mejor[0]:
            mejor = (clave, carpeta / nombre, d["vista"] == vista and puntos_fase > 0 and pista > 0, igual)
    return mejor


CARPETA_REFERENCIAS = "referencias"


def carpeta_referencias(cfg: Config, estilo: Estilo) -> Path:
    return cfg.raiz / CARPETA_REFERENCIAS / _slug(estilo.canal)


def referencia_externa(cfg: Config, estilo: Estilo, ejercicio: str, fase: int, vista: str) -> Path | None:
    """Una ilustración de fuera del ejercicio (0.10.11), en referencias/<canal>/: <Ejercicio>_<fase>_<vista>,
    <Ejercicio>_<fase>, <Ejercicio>_<vista> o <Ejercicio> (.png, .jpg, .jpeg o .webp). Se usa como la foto de Free
    Exercise DB: copia la pose, no a la persona, su ropa ni su dibujo. Una sola persona por imagen: con dos fases en
    la misma ilustración saldrían dos personajes."""
    carpeta = carpeta_referencias(cfg, estilo)
    nombres = set(_archivos_de(carpeta))
    for base in (f"{ejercicio}_{fase}_{vista}", f"{ejercicio}_{fase}", f"{ejercicio}_{vista}", ejercicio):
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            if base + ext in nombres:
                return carpeta / (base + ext)
    return None


_VISTA_ES = {"frontal": "de frente", "lateral": "de lado", "espalda": "de espaldas", "tres_cuartos": "de tres cuartos"}


def _limpia(cfg: Config, col: RefColeccion, ejercicio: str, fase: int, vista: str) -> bool:
    """Si una imagen de la colección muestra el ejercicio como lo pide la escena: la misma vista, la misma fase (en
    los estáticos, cualquiera) y sin rojo (lo que pide el banco de imágenes)."""
    d = datos_de_coleccion(col.ruta.name, col.ejercicio)
    entrada = catalogo.entrada(cfg.raiz, ejercicio)
    fase_bien = d["fase"] == FASES_COLECCION.get(int(fase), "") or bool(entrada and entrada.estatico)
    return not d["rojo"] and not d["tecnica_mal"] and d["vista"] == vista and fase_bien


def _ilustracion_vale(cfg: Config, estilo: Estilo, ejercicio: str) -> bool:
    """En el flujo simple (0.12), la ilustración de Simply Fitness solo vale si sale una persona del mismo sexo que el
    personaje: con la de una mujer, el modelo copiaba su cuerpo aunque el prompt dijera lo contrario (BG08-013)."""
    if not estilo.simple or not estilo.sexo:
        return True
    entrada = catalogo.entrada(cfg.raiz, ejercicio)
    return bool(entrada and entrada.sf_persona == estilo.sexo)


AZUL_PERSONAJE = (50, 180, 242)  # el azul de la referencia de Blue Gains
GRIS_PANTALON = (70, 70, 76)


def sf_en_azul(ruta: Path) -> Path:
    """0.15.5: la ilustración de Simply Fitness con la piel blanca pintada del azul del personaje, el pelo también azul
    (cabeza lisa) y la ropa azul marino de gris oscuro, para que Qwen no copie la piel blanca (salían abdominales
    blancos), el pelo ni la ropa (BG11-022, 033). El fondo blanco, los huecos entre el cuerpo y el banco (tocan el
    gris del banco o de la sombra) y las líneas se quedan. Se guarda en referencias/simplyfitness/azul/."""
    destino = ruta.parent.parent / "azul" / ruta.name
    if destino.is_file() and destino.stat().st_mtime >= ruta.stat().st_mtime:
        return destino
    with Image.open(ruta) as original:
        im = original.convert("RGB")
    w, h = im.size
    marca = (255, 0, 255)
    fondo = im.copy()
    for xy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if min(fondo.getpixel(xy)) > 235:
            ImageDraw.floodfill(fondo, xy, marca, thresh=90)  # el fondo y la sombra gris claro del suelo
    pf = fondo.load()
    px = im.load()

    def blanco(c):
        return min(c) > 225

    def marino(c):
        return abs(c[0] - 15) < 20 and abs(c[1] - 39) < 20 and abs(c[2] - 82) < 25

    # el gris del banco (204), sin el tinte azul del borde de las líneas, y lo que está a menos de 6 px de él (el
    # banco lleva su propia línea negra alrededor)
    r_, g_, b_ = im.split()
    gris = ImageChops.multiply(r_.point(lambda v: 255 if 199 <= v <= 209 else 0),
                               ImageChops.difference(r_, g_).point(lambda v: 255 if v <= 2 else 0))
    gris = ImageChops.multiply(gris, ImageChops.difference(r_, b_).point(lambda v: 255 if v <= 2 else 0))
    cerca_banco = gris.filter(ImageFilter.MaxFilter(13)).load()

    visto = bytearray(w * h)

    def componente(x0, y0, es):
        pila, puntos, borde = [(x0, y0)], [], []  # borde: los vecinos que no son de la mancha
        visto[y0 * w + x0] = 1
        while pila:
            x, y = pila.pop()
            puntos.append((x, y))
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    if es(px[nx, ny]) and pf[nx, ny] != marca:
                        if not visto[ny * w + nx]:
                            visto[ny * w + nx] = 1
                            pila.append((nx, ny))
                    else:
                        borde.append((nx, ny))
                else:
                    borde.append(None)  # toca el borde de la imagen: es el fondo
        return puntos, borde

    for y in range(h):
        for x in range(w):
            if visto[y * w + x] or pf[x, y] == marca or not blanco(px[x, y]):
                continue
            puntos, borde = componente(x, y, blanco)
            banco = sum(1 for q in borde if q is not None and cerca_banco[q])
            if banco < 0.3 * len(borde):  # rodeado de líneas: es piel (un hueco entre las patas del banco, blanco)
                for q in puntos:
                    px[q] = AZUL_PERSONAJE
    # el pelo oscuro (del color de las líneas) es una mancha gruesa: lo que queda tras quitar lo fino
    r_, g_, b_ = im.split()
    oscuro = ImageChops.multiply(r_.point(lambda v: 255 if v < 40 else 0), g_.point(lambda v: 255 if v < 30 else 0))
    oscuro = ImageChops.multiply(oscuro, ImageChops.subtract(b_, r_).point(lambda v: 255 if v > 20 else 0))
    grueso = oscuro.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7)).load()
    for y in range(int(h * 0.45)):  # solo en la mitad de arriba: la cabeza
        for x in range(w):
            if grueso[x, y]:
                px[x, y] = AZUL_PERSONAJE
    marinos = []
    for y in range(h):
        for x in range(w):
            if not visto[y * w + x] and pf[x, y] != marca and marino(px[x, y]):
                marinos.append(componente(x, y, marino)[0])
    if marinos:
        # el pelo: las manchas azul marino de la quinta parte de arriba de la figura (viene en trozos, entre líneas)
        figura = [y for y in range(h) for x in range(0, w, 3) if pf[x, y] != marca and min(px[x, y]) < 235]
        y_arriba, alto_fig = (min(figura), max(figura) - min(figura)) if figura else (0, h)
        for m in marinos:
            centro = sum(q[1] for q in m) / len(m)
            pelo = centro < y_arriba + 0.2 * alto_fig
            for q in m:
                px[q] = AZUL_PERSONAJE if pelo else GRIS_PANTALON
    destino.parent.mkdir(parents=True, exist_ok=True)
    im.save(destino)
    return destino


def referencia_simplyfitness(cfg: Config, ejercicio: str, fase: int) -> Path | None:
    """La posición que toca (0.11) de la ilustración de Simply Fitness del ejercicio, según el catálogo: recortada,
    sin rojo y sobre blanco (catalogo.posicion_sf). None si no hay."""
    try:
        return catalogo.posicion_sf(cfg.raiz, ejercicio, fase)
    except (OSError, ValueError):
        return None


# --------------------------------------------------------------------------
# El banco de imágenes del canal (0.11)
# --------------------------------------------------------------------------
# El creador, 21/11/2026: al añadir un episodio, cada escena dice en el CSV qué hay que mostrar (ejercicio, vista y
# fase); si el banco de imágenes del canal ya tiene una que lo muestra, se usa esa, sin generar. Si no, se genera con
# la ilustración de Simply Fitness del ejercicio como «image 2». El banco: la biblioteca de poses (las aprobadas) y la
# colección del canal (las carpetas del ejercicio según el catálogo), solo de la misma vista y la misma fase (en los
# ejercicios estáticos, cualquier fase), sin rojo y sin «técnica mal».
def _vista_de(fila: Fila) -> str:
    vista = (fila.vista or "frontal").strip().lower().replace(" ", "_").replace("-", "_")
    return vista if vista in VISTAS else "frontal"


def _fase_de(fila: Fila) -> int:
    try:
        return int(str(fila.fase or "1").strip() or 1)
    except ValueError:
        return 1


def imagenes_del_banco(cfg: Config, estilo: Estilo, ejercicio: str, fase: int, vista: str,
                       texto: str = "", suelta: bool = False) -> list[tuple[str, Path]]:
    """Las imágenes del banco que ya muestran el ejercicio en esa vista y fase, de mejor a peor: [(origen, ruta)], con
    origen «biblioteca» o «coleccion». Entre las de la colección van antes las que tienen en el nombre original la
    posición que pide el texto (abajo o arriba) y las de la fase apuntada (las estáticas, después)."""
    if not ejercicio:
        return []
    salida: list[tuple[str, Path]] = []
    bib = pose_de_biblioteca(cfg, estilo, ejercicio, fase, vista)
    if bib:
        salida.append(("biblioteca", bib))
    if not (estilo.usar_coleccion or estilo.coleccion_igual):  # 0.16.3: tal cual, aunque no guíe el dibujo
        return salida
    try:
        colecciones = sorted(p / "ordenadas" / "ejercicios" for p in (cfg.raiz / CARPETA_COLECCION).iterdir()
                             if p.is_dir() and (not estilo.coleccion or p.name == estilo.coleccion))
    except OSError:
        return salida
    entrada = catalogo.entrada(cfg.raiz, ejercicio)
    estatico = bool(entrada and entrada.estatico)
    querida = FASES_COLECCION.get(int(fase), "")
    pedida = posicion_del_texto(texto)
    candidatas = []
    for col in colecciones:
        for carpeta in catalogo.carpetas_de(cfg.raiz, ejercicio):
            for nombre in _archivos_de(col / carpeta):
                d = datos_de_coleccion(nombre, carpeta)
                if suelta:
                    # 0.16.6 (el creador: «siempre busca en la colección si hay algo que haga el ejercicio; si no, se
                    # genera»): cualquier imagen del ejercicio (sin técnica mal), la más parecida primero
                    if d["tecnica_mal"]:
                        continue
                    # el momento del movimiento pesa más que la vista: para «arriba», mejor un curl arriba de lado que
                    # uno de frente con los brazos abajo; el rojo resta un poco
                    fase_pts = 2 if d["fase"] == querida else (1 if d["fase"] in ("medio", "estatica") else 0)
                    pista = 2 if pedida and posicion_del_nombre(nombre) == pedida else 0
                    puntos = fase_pts + pista + (1 if d["vista"] == vista else 0) - (0.5 if d["rojo"] else 0)
                    clave_orden = (-puntos, nombre)
                    candidatas.append((clave_orden, col / carpeta / nombre))
                    continue
                if d["rojo"] or d["tecnica_mal"] or d["vista"] != vista:
                    continue
                if estatico:
                    puntos_fase = 2 if d["fase"] in (querida, "estatica") else 1
                elif d["fase"] == querida:
                    puntos_fase = 2
                else:
                    continue
                tiene = posicion_del_nombre(nombre)
                if pedida and tiene and tiene != pedida:
                    continue  # el texto pide abajo y la imagen es de arriba (o al revés)
                pista = 1 if pedida and tiene == pedida else 0
                candidatas.append(((-pista, -puntos_fase, nombre), col / carpeta / nombre))
    salida += [("coleccion", ruta) for _, ruta in sorted(candidatas)]
    return salida


def _encajar(ruta: Path, ancho: int, alto: int) -> bytes:
    """La imagen a ancho × alto, llenando el cuadro (lo que sobra se recorta por igual a los dos lados), en PNG."""
    with Image.open(ruta) as im:
        im = im.convert("RGB")
        escala = max(ancho / im.width, alto / im.height)
        nuevo = im.resize((max(ancho, round(im.width * escala)), max(alto, round(im.height * escala))), Image.LANCZOS)
        x, y = (nuevo.width - ancho) // 2, (nuevo.height - alto) // 2
        buf = io.BytesIO()
        nuevo.crop((x, y, x + ancho, y + alto)).save(buf, "PNG")
        return buf.getvalue()


def rojo_a_azul(datos: bytes) -> bytes:
    """0.16.7: el músculo rojo de una imagen de la colección, pintado del azul del personaje (para ponerla en un plano
    sin rojo). Cada píxel se mueve lo rojo que es (t) desde el rojo más común hacia el azul más común: los bordes con
    la línea negra quedan mezclados con el azul igual que lo estaban con el rojo."""
    with Image.open(io.BytesIO(datos)) as im:
        im = im.convert("RGB")
    px = im.tobytes()
    rojos: dict[tuple, int] = {}
    azules: dict[tuple, int] = {}
    for i in range(0, len(px), 3):
        r, g, b = px[i], px[i + 1], px[i + 2]
        if r - max(g, b) > 80:
            rojos[(r, g, b)] = rojos.get((r, g, b), 0) + 1
        elif b - r > 80 and g > 120:
            azules[(r, g, b)] = azules.get((r, g, b), 0) + 1
    if sum(rojos.values()) < 50:
        return datos
    r0 = max(rojos, key=rojos.get)
    b0 = max(azules, key=azules.get) if azules else (71, 180, 247)
    base = 24  # el crema y la piel tienen algo de rojo (r - max(g, b) hasta ~15): eso no se toca
    fuerza = r0[0] - max(r0[1], r0[2]) - base
    salto = [b0[k] - r0[k] for k in range(3)]
    sal = bytearray(px)
    for i in range(0, len(px), 3):
        r, g, b = px[i], px[i + 1], px[i + 2]
        t = (r - max(g, b) - base) / fuerza
        if t <= 0:
            continue
        t = min(t, 1.0)
        for k in range(3):
            sal[i + k] = max(0, min(255, round(px[i + k] + t * salto[k])))
    buf = io.BytesIO()
    Image.frombytes("RGB", im.size, bytes(sal)).save(buf, "PNG")
    return buf.getvalue()


def poner_del_banco(ep, cfg: Config, ids: list[str] | None = None) -> list[dict]:
    """Pone en cada escena de ejercicio sin imagen (o solo en las de «ids») la imagen del banco que muestra lo mismo,
    como versión nueva sin aprobar (tipo «banco»). Dentro del episodio no repite una imagen mientras haya otra.
    Devuelve [{"id", "archivo", "origen", "banco"}]."""
    if not es_de_ejercicios(ep.carpeta):
        return []
    estilo = cargar_estilo(ep.carpeta)
    pedidos = {i.upper() for i in ids} if ids else None
    usadas: set[Path] = set()
    hechas = []
    _, pesos = reutilizar.indice_coleccion(cfg.raiz)
    for fila in ep.filas:
        if not fila.es_generable or fila.modo not in ("ejercicio", "personaje"):
            continue
        if pedidos is not None and fila.id.upper() not in pedidos:
            continue
        if ep.versiones(fila.id) and pedidos is None:  # 0.16.6: pedida a mano, aunque ya tenga imagen (una versión más)
            continue
        ejercicio = (fila.ejercicio or "").strip() if fila.modo == "ejercicio" else ""
        fase, vista = _fase_de(fila), _vista_de(fila)
        fondo, rojo = fondo_clave(fila, estilo), rojo_clave(fila, estilo)
        opciones: list[tuple[str, Path]] = []
        # 0.15.0: 1) una aprobada igual (con su fondo y su rojo); 2) de ejercicio, la biblioteca o la colección, que son
        # sobre crema y sin rojo; 3) sin ejercicio, una imagen de la colección igual hasta en el fondo y el rojo
        igual = reutilizar.aprobada_igual(carpeta_biblioteca(cfg, estilo), fila.escena_en, vista, fondo, rojo,
                                          "ejercicio" if ejercicio else "personaje", ejercicio, fase, pesos)
        if igual:
            opciones.append(("aprobada", igual.ruta))
        if ejercicio and fondo == "crema" and not rojo:
            opciones += imagenes_del_banco(cfg, estilo, ejercicio, fase, vista, fila.escena_en)
            if not opciones and estilo.coleccion_cualquiera:  # 0.16.6: algo de la colección que haga el ejercicio
                opciones += imagenes_del_banco(cfg, estilo, ejercicio, fase, vista, fila.escena_en, suelta=True)
        if not ejercicio and not opciones and (estilo.usar_coleccion or estilo.coleccion_igual):
            h = reutilizar.de_la_coleccion(cfg.raiz, fila.escena_en, vista, fondo, rojo)
            if h and h.modo == "tal_cual":
                opciones.append(("coleccion", h.ruta))
        libres = [o for o in opciones if o[1] not in usadas] or opciones
        if not libres:
            continue
        origen, ruta = libres[0]
        usadas.add(ruta)
        datos = _encajar(ruta, estilo.ancho, estilo.alto)
        sin_rojo = bool(not rojo and "rojo" in ruta.name.lower())
        if sin_rojo:  # 0.16.7: el plano no lleva rojo y la imagen de la colección sí: se pinta de azul
            datos = rojo_a_azul(datos)
        hecha = Hecha(datos, None, "", 0, None)
        relativa = ruta.relative_to(cfg.raiz).as_posix() if ruta.is_relative_to(cfg.raiz) else str(ruta)
        meta = {"tipo": "banco", "origen": f"banco:{relativa}", "motor": "banco",
                "modelo": "Banco de imágenes del canal (sin generar)", "prompt": "",
                "banco": {"origen": origen, "archivo": relativa, "ejercicio": ejercicio, "fase": fase, "vista": vista,
                          "fondo": fondo, "zona_roja": rojo, "rojo_quitado": sin_rojo}}
        destino = _guardar_version(ep, cfg, fila, estilo, hecha, meta)
        ep.usar(fila.id, destino.name)
        hechas.append({"id": fila.id, "archivo": destino.name, "origen": origen, "banco": ruta.name})
    return hechas


def referencia_elegida(cfg: Config, estilo: Estilo, nombre: str, ejercicio: str, fase: int, vista: str, equipo: str = "",
                       modo: str = "") -> RefColeccion | None:
    """La imagen de la colección que dice «referencia» en los checks de la escena (el nombre del archivo, o
    «carpeta/archivo»), buscada en coleccion/*/ordenadas/<ejercicios|variantes|otras|descartadas>/<carpeta>/. Modo:
    el pedido; si no, «exacta» si es del mismo ejercicio, la misma vista y una fase que no choca, y si no, «suelta»
    (el personaje, el material y el agarre de la imagen; la pose y la cámara, del texto)."""
    nombre = nombre.replace("\\", "/").strip("/")
    carpeta_pedida, archivo = (nombre.rsplit("/", 1) if "/" in nombre else ("", nombre))
    try:
        colecciones = sorted(p for p in (cfg.raiz / CARPETA_COLECCION).iterdir()
                             if p.is_dir() and (not estilo.coleccion or p.name == estilo.coleccion))
    except OSError:
        colecciones = []  # sin colección: puede ser un archivo de referencias/
    for col in colecciones:
        for grupo in ("ejercicios", "variantes", "otras", "descartadas"):
            try:
                carpetas = sorted(p for p in (col / "ordenadas" / grupo).iterdir() if p.is_dir())
            except OSError:
                continue
            for carpeta in carpetas:
                if carpeta_pedida and carpeta.name != carpeta_pedida.rsplit("/", 1)[-1]:
                    continue
                if archivo not in _archivos_de(carpeta):
                    continue
                d = datos_de_coleccion(archivo, carpeta.name)
                querida = FASES_COLECCION.get(fase, "")
                exacta = (carpeta.name in catalogo.carpetas_de(cfg.raiz, ejercicio) and d["vista"] == vista
                          and d["fase"] in (querida, "medio", ""))
                elegido = modo if modo in ("exacta", "suelta", "parecida") else ("exacta" if exacta else "suelta")
                return RefColeccion(carpeta / archivo, elegido, carpeta.name,
                                    mismo_material(archivo, equipo, _materiales_de(col)))
    # 0.10.11: un archivo de referencias/<canal>/ o una ruta de la carpeta del programa (una ilustración de fuera)
    for ruta in (carpeta_referencias(cfg, estilo) / nombre, cfg.raiz / nombre):
        if ruta.is_file():
            return RefColeccion(ruta, modo if modo in ("exacta", "suelta", "parecida") else "externa", ejercicio)
    return None


def referencia_de_coleccion(cfg: Config, estilo: Estilo, ejercicio: str, fase: int, vista: str,
                            base: BaseEjercicios | None = None, equipo: str = "", texto: str = "",
                            solo_mismo: bool = False) -> RefColeccion | None:
    """La imagen de la colección del canal que mejor sirve de «image 2», o None (entonces, la foto). Mira
    coleccion/<nombre>/ordenadas/ejercicios/ (todas las colecciones, o la que diga «coleccion» en el estilo):
    1. el mismo ejercicio: la de la misma vista (si no, una cercana, una sin vista apuntada y, al final, cualquiera),
       luego la misma fase (si no, «medio»; las estáticas, al final) y sin rojo. Nunca las de «técnica mal».
       «exacta» si la vista es la misma y la fase no choca; si no, «suelta». Desempata también que lleve el mismo
       material que la escena (lo que apuntó el juez en juez.jsonl); si no lo lleva, el material sale del texto.
    2. si no hay ninguna del mismo ejercicio, uno parecido («parecida»): comparte palabras de movimiento («curl»,
       «squat», «press»…); desempatan el mismo músculo principal y el mismo material (o ninguno) de Free Exercise
       DB. La fase de los nombres la apuntó el juez al clasificar y a veces se equivoca."""
    if not (estilo.usar_coleccion and ejercicio):
        return None
    try:
        colecciones = sorted(p / "ordenadas" / "ejercicios" for p in (cfg.raiz / CARPETA_COLECCION).iterdir()
                             if p.is_dir() and (not estilo.coleccion or p.name == estilo.coleccion))
    except OSError:
        return None
    mejor = None
    for col in colecciones:
        for carpeta in catalogo.carpetas_de(cfg.raiz, ejercicio):  # 0.11: con las carpetas que dice el catálogo
            m = _mejor_imagen(col / carpeta, carpeta, fase, vista, equipo, _materiales_de(col.parent.parent), texto,
                              sin_rojo=solo_mismo)
            if m and (mejor is None or m[0] > mejor[0]):
                mejor = m + (carpeta,)
    if mejor:
        return RefColeccion(mejor[1], "exacta" if mejor[2] else "suelta", mejor[4], mejor[3])
    if solo_mismo:  # flujo simple (0.12): nada de ejercicios «parecidos»
        return None
    mias = _palabras(ejercicio)
    if not mias:
        return None
    indice: dict[str, dict] = {}
    if base is not None and base.hay_lista():
        try:
            indice = {e.get("id"): e for e in base.lista()}
        except ErrorEjercicios:
            indice = {}
    yo = indice.get(ejercicio) or {}
    musculos = set(yo.get("primaryMuscles") or [])
    material = _material_de(ejercicio, yo)
    # 1b (0.10.11). El mismo ejercicio con otro nombre en la colección: todas las palabras de movimiento de la carpeta
    # están en las del ejercicio («Crunch» por «Crunches», «Dumbbell_Hammer_Curl» por «Hammer_Curls») y el material
    # es el mismo o ninguno. Se usa como el mismo ejercicio (exacta o suelta), no como uno parecido.
    mismo = None
    # Con catálogo (0.11), las carpetas que son este ejercicio ya las dice él: el parecido por el nombre sobra (al
    # «Barbell_Curl» le daba la de «Reverse_Barbell_Curl»)
    for col in ([] if catalogo.cargar(cfg.raiz) else colecciones):
        try:
            carpetas = [p for p in col.iterdir() if p.is_dir()]
        except OSError:
            continue
        for carpeta in carpetas:
            suyas = _palabras(carpeta.name)
            if not suyas or not suyas <= mias:
                continue
            su_material = _material_de(carpeta.name, indice.get(carpeta.name) or {})
            if material and material not in ("body only", "none") and su_material not in (material, "", "body only"):
                continue
            m = _mejor_imagen(carpeta, carpeta.name, fase, vista, equipo, _materiales_de(col.parent.parent), texto)
            if m and (mismo is None or (len(suyas), m[0]) > mismo[0]):
                mismo = ((len(suyas), m[0]), m, carpeta.name)
    if mismo:
        _, m, nombre = mismo
        return RefColeccion(m[1], "exacta" if m[2] else "suelta", nombre, m[3])
    # 2. un ejercicio parecido
    candidatos = []
    for col in colecciones:
        try:
            carpetas = [p for p in col.iterdir() if p.is_dir()]
        except OSError:
            continue
        for carpeta in carpetas:
            comunes = mias & _palabras(carpeta.name)
            if not comunes:
                continue
            otro = indice.get(carpeta.name) or {}
            mismo_musculo = bool(musculos & set(otro.get("primaryMuscles") or []))
            su_material = _material_de(carpeta.name, otro)
            puntos_material = 2 if su_material == material else 1 if su_material in ("", "body only") else 0
            if material and material not in ("body only", "none") and puntos_material == 0:
                continue  # otro material: FLUX lo copia (el curl con mancuernas de bg06 salió con barra, 20/11/2026)
            img = _mejor_imagen(carpeta, carpeta.name, fase, vista)
            if img:
                candidatos.append(((puntos_material, len(comunes), mismo_musculo, img[0]), carpeta.name, img[1]))
    if not candidatos:
        return None
    clave, nombre, ruta = max(candidatos, key=lambda x: (x[0], [-ord(ch) for ch in x[1]]))
    return RefColeccion(ruta, "parecida", nombre)


def _pose_sin_rojo(ep, version: Path) -> Path | None:
    """La imagen de la pose (sin rojo) de una versión: la candidata «…_pose.png» de la que salió o, si la
    escena no lleva rojo, la propia versión."""
    meta = leer_json(registro_de(version))
    pose_manos = (meta.get("manos") or {}).get("pose")
    if pose_manos and (ep.carpeta / "imagenes" / "candidatas" / pose_manos).is_file():
        return ep.carpeta / "imagenes" / "candidatas" / pose_manos  # con las manos rehechas (0.10.3)
    cand = ((meta.get("juez") or {}).get("candidata") or "")
    if not cand and str(meta.get("origen", "")).startswith("candidata:"):
        cand = str(meta["origen"]).split(":", 1)[1]
    if cand:
        pose = ep.carpeta / "imagenes" / "candidatas" / cand.replace("_rojo.png", "_pose.png")
        if pose.is_file():
            return pose
        if not cand.endswith("_rojo.png"):
            directa = ep.carpeta / "imagenes" / "candidatas" / cand
            if directa.is_file():
                return directa
    if not meta.get("zona_roja") and not meta.get("prompt_pintar") and not meta.get("pintado"):
        return version
    return None


def guardar_aprobada(ep, cfg: Config, id_: str) -> Path | None:
    """0.15.0: la versión aprobada de la escena, tal cual (con su fondo y su rojo), al banco de aprobadas del canal
    (biblioteca-poses/<canal>/aprobadas/), para ponerla sin dibujar cuando otra escena pida lo mismo."""
    fila = ep.fila(id_)
    if not fila.es_generable or fila.modo not in ("ejercicio", "personaje"):
        return None
    estado = ep.leer_estado()
    version = ep.aprobada(fila.id, estado)
    if version is None:
        return None
    estilo = cargar_estilo(ep.carpeta)
    datos = {"episodio": ep.nombre, "id": fila.id, "version": version.name, "modo": fila.modo,
             "escena_en": fila.escena_en, "vista": _vista_de(fila), "fondo": fondo_clave(fila, estilo),
             "zona_roja": rojo_clave(fila, estilo), "encuadre": reutilizar.encuadre_de_texto(fila.escena_en),
             "ejercicio": (fila.ejercicio or "").strip() if fila.modo == "ejercicio" else "",
             "fase": _fase_de(fila), "posicion": (fila.posicion or "").strip()}
    return reutilizar.guardar_aprobada(carpeta_biblioteca(cfg, estilo), version, datos)


def quitar_aprobada(ep, cfg: Config, id_: str) -> list[Path]:
    """0.15.4: «Quitar aprobación» saca la imagen de la escena del banco de aprobadas (a aprobadas/quitadas/)."""
    return reutilizar.quitar_aprobada(carpeta_biblioteca(cfg, cargar_estilo(ep.carpeta)), ep.nombre, ep.fila(id_).id)


def guardar_en_biblioteca(ep, cfg: Config, id_: str, sustituir: bool = False) -> dict:
    """Guarda en la biblioteca del canal la pose de la versión aprobada (o en uso) de la escena.
    Devuelve {"guardada": nombre | None, "motivo": texto}."""
    fila = ep.fila(id_)
    if not fila.ejercicio:
        return {"guardada": None, "motivo": "la escena no es de un ejercicio de Free Exercise DB"}
    estilo = cargar_estilo(ep.carpeta)
    esc = escena_de(ep, cfg, estilo, cargar_musculos(cfg.raiz / "musculos.toml"), fila)
    destino = carpeta_biblioteca(cfg, estilo) / nombre_biblioteca(esc.ejercicio, esc.fase, esc.vista)
    if destino.is_file() and not sustituir:
        return {"guardada": None, "motivo": f"ya hay una pose en la biblioteca: {destino.name}"}
    estado = ep.leer_estado()
    version = ep.aprobada(fila.id, estado) or ep.actual(fila.id, estado)
    if version is None:
        return {"guardada": None, "motivo": "la escena no tiene imagen"}
    meta = leer_json(registro_de(version))
    if fondo_clave(fila, estilo) != "crema":  # 0.15.0: la biblioteca de poses es sobre crema
        return {"guardada": None, "motivo": "tiene fondo: la biblioteca de poses es solo de imágenes sobre crema"}
    if meta.get("zona_roja") and not meta.get("pintado") and not meta.get("prompt_pintar"):
        return {"guardada": None, "motivo": "el rojo se pintó en la misma imagen: no hay pose sin rojo"}
    pose = _pose_sin_rojo(ep, version)
    if pose is None:
        return {"guardada": None, "motivo": "no encuentro la imagen sin rojo de esta versión"}
    destino.parent.mkdir(parents=True, exist_ok=True)
    escribir_seguro(destino, pose.read_bytes())
    escribir_json(registro_de(destino), {"ejercicio": esc.ejercicio, "fase": esc.fase, "vista": esc.vista,
                                         "episodio": ep.nombre, "escena": fila.id, "version": version.name,
                                         "origen": pose.name, "fecha": ahora()})
    return {"guardada": destino.name, "motivo": "guardada en la biblioteca de poses"}

