"""Montaje de prompts con los bloques de bloques-prompt.toml.

Los textos no están en el código: viven en bloques-prompt.toml, copia exacta
de la Guía visual (claude/03-guia-visual.md). El archivo se vuelve a leer
cuando cambia, así que un cambio se aplica sin reiniciar el programa.
"""

from __future__ import annotations

import re
import threading
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .config import RAIZ
from .escenas import MODO_PLANO_ESCALA

RUTA_POR_DEFECTO = RAIZ / "bloques-prompt.toml"
MODOS_CON_PLANTILLA = ("escena", "primer_plano", "objeto", "fondo", "entorno")
MODOS_PLANTILLA_OPCIONAL = ("elemento",)  # los bloques de antes de la 0.5 no la traen
TIPOS_ELEMENTO = ("objeto", "entorno")
# En qué modos se adjunta cada tipo de elemento fijo.
MODOS_POR_TIPO = {"objeto": ("escena", "primer_plano", "objeto", "elemento"), "entorno": ("escena", "fondo", "objeto")}
QUIENES = ("gus", "fernando", "humans")
# Modos cuya plantilla dice «no characters»: ahí no se busca a Gus ni a las siluetas,
# aunque la descripción diga «Gus's station bedroom» o «Gus's phone». Fernando sí,
# porque en un objeto puede ser el protagonista.
MODOS_SIN_PERSONAJES = ("objeto", "fondo", "entorno")
# Elementos del episodio (filas de modo «elemento» del CSV): cómo se llama la frase de cada tipo.
BLOQUE_ELEMENTO_VIDEO = {"ropa": "ropa_gus", "personaje": "elemento_video", "objeto": "elemento_video"}


def nombre_bloque(clave: str) -> str:
    """Nombre que se enseña (y que se busca en la Guía visual) para cada bloque.
    «gus_escena» es un bloque que solo se añade en el modo escena cuando sale Gus."""
    if clave == "background_sin_objetos":
        return "BACKGROUND sin objetos"
    if clave == "background_entorno":
        return "BACKGROUND con entorno"
    if clave == "solo_estilo":
        return "SOLO ESTILO"
    if clave == "gus_fernando":
        return "GUS y FERNANDO"
    if clave == "gus_escena_entorno":
        return "GUS en escena con entorno"
    if clave == "plano_escala":
        return "PLANO DE ESCALA"
    if clave == "elemento_video":
        return "ELEMENTO DEL VÍDEO"
    if clave == "ropa_gus":
        return "ROPA DE GUS"
    quien, _, modo = clave.partition("_")
    if quien in QUIENES and modo in MODOS_CON_PLANTILLA + MODOS_PLANTILLA_OPCIONAL:
        return f"{quien.upper()} en {modo}"
    return clave.upper()


class ErrorBloques(Exception):
    pass


def _patron(palabras: list[str]):
    if not palabras:
        return None
    return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in palabras) + r")(?:e?s)?\b", re.IGNORECASE)


@dataclass
class Elemento:
    """Elemento fijo del canal (la mochila, el salón…): su imagen se adjunta cuando
    la escena lo nombra (o, si es un entorno, cuando la escena lo pide en la columna entorno)."""

    id: str
    nombre: str
    tipo: str
    palabras: list[str]
    texto: str
    prompt: str
    formato: str = "1:1"

    def sale(self, texto: str) -> bool:
        rx = _patron(self.palabras)
        return bool(rx and rx.search(texto or ""))


@dataclass
class Bloques:
    ruta: Path
    fecha_guia: str
    bloques: dict[str, str]
    plantillas: dict[str, str]
    fondo_por_modo: dict[str, str]
    biblioteca: dict[str, str]
    deteccion: dict[str, list[str]]
    extra: str
    correcciones: list[str]
    paleta: list[dict]
    propuestas: list[str] = field(default_factory=list)
    elementos: list[Elemento] = field(default_factory=list)
    crear: dict[str, str] = field(default_factory=dict)
    _regex: dict = field(default_factory=dict, repr=False)

    def salen(self, modo: str, texto: str) -> list[str]:
        """Quiénes salen en una imagen de ese modo (en objeto, fondo y entorno, solo Fernando)."""
        return [q for q in QUIENES if self.sale(q, texto) and (q == "fernando" or modo not in MODOS_SIN_PERSONAJES)]

    def sale(self, quien: str, texto: str) -> bool:
        if quien not in self._regex:
            palabras = self.deteccion.get(quien) or []
            self._regex[quien] = _patron(palabras)
        rx = self._regex[quien]
        return bool(rx and rx.search(texto or ""))

    def elemento(self, id_: str) -> Elemento | None:
        return next((e for e in self.elementos if e.id == id_), None)

    def elementos_en(self, modo: str, texto: str, tipo: str) -> list[Elemento]:
        """Elementos de ese tipo que nombra la descripción, si se adjuntan en ese modo."""
        if modo not in MODOS_POR_TIPO.get(tipo, ()):
            return []
        return [e for e in self.elementos if e.tipo == tipo and e.sale(texto)]


def _texto(valor) -> str:
    return " ".join(str(valor).split()) if valor is not None else ""


_cache: dict[Path, tuple[float, Bloques]] = {}
_cerrojo = threading.Lock()


def cargar(ruta: Path | None = None) -> Bloques:
    ruta = Path(ruta or RUTA_POR_DEFECTO)
    try:
        mtime = ruta.stat().st_mtime
    except FileNotFoundError:
        raise ErrorBloques(f"Falta el archivo de bloques de prompt: {ruta}")
    with _cerrojo:
        en_cache = _cache.get(ruta)
        if en_cache and en_cache[0] == mtime:
            return en_cache[1]
        try:
            with open(ruta, "rb") as f:
                d = tomllib.load(f)
        except tomllib.TOMLDecodeError as exc:
            raise ErrorBloques(f"{ruta.name} tiene un error de formato: {exc}")
        b = Bloques(
            ruta=ruta,
            fecha_guia=str(d.get("fecha_guia", "")),
            bloques={k: _texto(v) for k, v in (d.get("bloques") or {}).items()},
            plantillas={k: _texto(v) for k, v in (d.get("plantillas") or {}).items()},
            fondo_por_modo=dict(d.get("fondo_por_modo") or {}),
            biblioteca={k: _texto(v) for k, v in (d.get("biblioteca") or {}).items()},
            deteccion={k: list(v) for k, v in (d.get("deteccion") or {}).items()},
            extra=_texto((d.get("extra") or {}).get("plantilla", "Additional direction for this image: {extra}.")),
            correcciones=[_texto(c) for c in (d.get("correcciones") or {}).get("lista", [])],
            paleta=list(d.get("paleta") or []),
            propuestas=list(d.get("propuestas") or []),
            elementos=[_elemento(e) for e in (d.get("elemento") or [])],
            crear={k: _texto(v) for k, v in (d.get("crear") or {}).items()},
        )
        faltan = [k for k in ("style", "gus", "fernando", "humans", "background") if k not in b.bloques]
        faltan += [f"plantilla {m}" for m in MODOS_CON_PLANTILLA if m not in b.plantillas]
        if faltan:
            raise ErrorBloques(f"{ruta.name}: faltan bloques: {', '.join(faltan)}")
        _cache[ruta] = (mtime, b)
        return b


def _elemento(d: dict) -> Elemento:
    tipo = str(d.get("tipo", "objeto"))
    if tipo not in TIPOS_ELEMENTO:
        raise ErrorBloques(f"El elemento «{d.get('id')}» tiene un tipo desconocido: {tipo}")
    id_ = str(d.get("id", "")).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,30}", id_):
        raise ErrorBloques(f"Id de elemento no válido: «{id_}» (minúsculas, números y guiones)")
    return Elemento(
        id=id_, nombre=str(d.get("nombre", id_)), tipo=tipo, palabras=[str(p) for p in d.get("palabras") or []],
        texto=_texto(d.get("texto", "")), prompt=_texto(d.get("prompt", "")), formato=str(d.get("formato", "1:1")),
    )


def _limpiar(texto: str) -> str:
    return " ".join((texto or "").split()).rstrip(" .")


def tipo_elemento_video(escena_en: str, b: Bloques) -> str:
    """Un elemento del episodio es «ropa» si sale Gus (su traje, un disfraz…),
    «personaje» si es una silueta y «objeto» en el resto de casos."""
    if b.sale("gus", escena_en):
        return "ropa"
    if b.sale("humans", escena_en):
        return "personaje"
    return "objeto"


def nombre_elemento_video(escena_en: str) -> str:
    """Nombre en inglés para la frase del prompt, sacado de la descripción del elemento:
    «the small plane alone, side view: …» → «The small plane»."""
    texto = " ".join((escena_en or "").split())
    cabeza = texto.split(":", 1)[0]
    m = re.search(r"\s+alone\b", cabeza, re.IGNORECASE)
    cabeza = cabeza[: m.start()] if m else cabeza.split(",", 1)[0]
    cabeza = cabeza.strip(" ,.;")
    return (cabeza[:1].upper() + cabeza[1:]) or "This element"


def construir_prompt(
    modo: str, escena_en: str, fondo_hex: str, extra: str = "", bloques: Bloques | None = None,
    elementos: list[str] | tuple[str, ...] = (), entorno: bool = False, solo_estilo: bool = False,
    elementos_video: list[tuple[str, str, str]] | tuple = (), escala: bool = False,
) -> tuple[str, list[str]]:
    """Devuelve (prompt, nombres de los bloques usados).

    `elementos`: ids de los objetos fijos cuya imagen se adjunta (añaden su frase).
    `elementos_video`: (id, tipo, nombre) de los elementos del episodio que se adjuntan (añaden su frase).
    `entorno`: se adjunta la imagen de un entorno (añade el bloque ENTORNO y el fondo pasa a ser solo el color).
    `escala`: se adjunta también el plano de escala de ese entorno (añade el bloque ESCALA).
    `solo_estilo`: no sale Gus y su imagen (u otras escenas) va solo como ejemplo de estilo."""
    b = bloques or cargar()
    if modo in MODOS_PLANTILLA_OPCIONAL and modo not in b.plantillas:
        raise ErrorBloques(f"{b.ruta.name} no tiene la plantilla «{modo}»: actualiza los bloques de la Guía visual.")
    if modo in b.biblioteca:
        partes, usados = [b.biblioteca[modo]], [modo]
    elif modo == MODO_PLANO_ESCALA:
        if "plano_escala" not in b.bloques:
            raise ErrorBloques(f"{b.ruta.name} no tiene el bloque PLANO DE ESCALA: actualiza los bloques de la Guía visual.")
        partes, usados = [b.bloques["plano_escala"], b.bloques["style"]], [nombre_bloque("plano_escala"), "STYLE"]
    elif modo in b.plantillas:
        plantilla = modo
        if solo_estilo and f"{modo}_solo_estilo" in b.plantillas:  # sin «exact reference for character»
            plantilla = f"{modo}_solo_estilo"
        partes = [b.plantillas[plantilla].format(escena_en=_limpiar(escena_en)), b.bloques["style"]]
        usados = [f"plantilla {plantilla.replace('_solo_estilo', ' (solo estilo)')}", "STYLE"]
        if solo_estilo and "solo_estilo" in b.bloques:
            partes.append(b.bloques["solo_estilo"])
            usados.append("SOLO ESTILO")
        presentes = b.salen(modo, escena_en)
        for quien in presentes:
            partes.append(b.bloques[quien])
            usados.append(quien.upper())
            solo_en_modo = f"{quien}_{modo}"
            if entorno and f"{solo_en_modo}_entorno" in b.bloques:  # con entorno, el tamaño lo da el sitio
                solo_en_modo += "_entorno"
            if solo_en_modo in b.bloques:
                partes.append(b.bloques[solo_en_modo])
                usados.append(nombre_bloque(solo_en_modo))
            if quien == "fernando" and "gus" in presentes and "gus_fernando" in b.bloques:
                partes.append(b.bloques["gus_fernando"])  # tamaño de Fernando al lado de Gus
                usados.append("GUS y FERNANDO")
        for id_ in elementos:
            el = b.elemento(id_)
            if el and el.tipo == "objeto" and el.texto:
                partes.append(el.texto)
                usados.append(el.nombre)
        for id_, tipo, nombre in elementos_video:
            clave = BLOQUE_ELEMENTO_VIDEO.get(tipo, "elemento_video")
            if clave in b.bloques:
                partes.append(b.bloques[clave].format(nombre=nombre))
                usados.append(f"{nombre_bloque(clave)} ({id_})")
        if entorno and "entorno" in b.bloques:
            partes.append(b.bloques["entorno"])
            usados.append("ENTORNO")
            if escala and "escala" in b.bloques:
                partes.append(b.bloques["escala"])
                usados.append("ESCALA")
        fondo = b.fondo_por_modo.get(modo, "background")
        if entorno and "background_entorno" in b.bloques:
            fondo = "background_entorno"
        partes.append(b.bloques.get(fondo, b.bloques["background"]).format(bg_hex=fondo_hex))
        usados.append(nombre_bloque(fondo) if fondo in b.bloques else "BACKGROUND")
    else:
        raise ValueError(f"El modo «{modo}» no se genera.")
    if extra and extra.strip():
        partes.append(b.extra.format(extra=_limpiar(extra)))
        usados.append("indicación extra")
    return "\n\n".join(partes), usados


def sale_gus(texto: str, bloques: Bloques | None = None) -> bool:
    return (bloques or cargar()).sale("gus", texto)


def sale_fernando(texto: str, bloques: Bloques | None = None) -> bool:
    return (bloques or cargar()).sale("fernando", texto)


def salen_humanos(texto: str, bloques: Bloques | None = None) -> bool:
    return (bloques or cargar()).sale("humans", texto)


def textos_a_comprobar(b: Bloques) -> dict[str, str]:
    """nombre -> texto que debe aparecer literal en la Guía visual."""
    textos = {nombre_bloque(k): v for k, v in b.bloques.items()}
    textos.update({f"plantilla {k}": v for k, v in b.plantillas.items()})
    textos.update({f"biblioteca: {k}": v for k, v in b.biblioteca.items()})
    textos.update({f"corrección {i + 1}": c for i, c in enumerate(b.correcciones)})
    for e in b.elementos:
        if e.texto:
            textos[f"elemento {e.id}: frase"] = e.texto
        if e.prompt:
            textos[f"elemento {e.id}: prompt para crearlo"] = e.prompt
    textos.update({f"crear {k}": v for k, v in b.crear.items()})
    return textos


def comprobar_guia(texto_guia: str, bloques: Bloques | None = None) -> list[tuple[str, str]]:
    """[(nombre, "ok" | "distinto" | "propuesta")]"""
    b = bloques or cargar()
    normal = " ".join(texto_guia.split())
    propuestas = {nombre_bloque(p) for p in b.propuestas}
    resultado = []
    for nombre, texto in textos_a_comprobar(b).items():
        if " ".join(texto.split()) in normal:
            resultado.append((nombre, "ok"))
        else:
            resultado.append((nombre, "propuesta" if nombre in propuestas else "distinto"))
    return resultado
