"""Generar, regenerar y corregir imágenes (una por escena) y preparar los prompts."""

from __future__ import annotations

import io
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import VERSION
from .archivos import (
    EXTENSIONES_IMAGEN,
    ahora,
    analizar_nombre,
    escribir_json,
    escribir_seguro,
    existe,
    leer_json,
    registro_de,
    siguiente_correccion,
    siguiente_variante,
)
from .config import Config
from .episodios import Episodio
from .escenas import MODO_PLANO_ESCALA, MODOS_BIBLIOTECA, MODOS_CON_ENTORNO, MODOS_GENERABLES, MODOS_REFERENCIA, Fila
from .gemini import ErrorFatal, ErrorPeticion, Resultado, llamar, parte_imagen, parte_texto
from .precios import precio_imagen
from .prompts import Bloques, cargar, construir_prompt, nombre_elemento_video, tipo_elemento_video

_RE_ID = re.compile(r"\b[A-Z]{1,4}\d{0,3}-\d{3}\b")
_RE_MEDIDA = re.compile(r"\b\d+(?:[.,]\d+)?\s?(?:cm|m)\b", re.IGNORECASE)  # «75 cm», «2 m»
# Formato de imagen de cada modo (el resto, el de Ajustes: 16:9). Los elementos son
# fichas de referencia, como la mochila o el móvil.
FORMATO_POR_MODO = {"elemento": "1:1"}
# Imágenes de referencia que admite el modelo en una petición: (personajes, objetos, total).
# gemini-nano-banana-2.1: hasta 4 de personajes y 10 de objetos, 14 en total.
LIMITES_REFERENCIAS = {"gemini-nano-banana-2.1": (4, 10, 14)}
LIMITES_POR_DEFECTO = (4, 10, 14)


def formato_de(cfg: Config, modo: str) -> str:
    return FORMATO_POR_MODO.get(modo, cfg.formato)


def bloques_de(cfg: Config) -> Bloques:
    return cargar(cfg.ruta_bloques)


# --------------------------------------------------------------------------
# Referencias adjuntas
# --------------------------------------------------------------------------
def imagenes_de_estilo(cfg: Config) -> list[Path]:
    carpeta = cfg.carpeta_estilo
    if not existe(carpeta):
        return []
    archivos = sorted(p for p in carpeta.iterdir() if p.suffix.lower() in EXTENSIONES_IMAGEN)
    return archivos[: cfg.max_referencias_estilo]


def referencias_y_estilo(cfg: Config, modo: str, escena_en: str, bloques: Bloques | None = None) -> tuple[list[Path], list[str], bool]:
    """(imágenes que se adjuntan, avisos, si alguna va solo como ejemplo de estilo en una escena sin Gus)."""
    b = bloques or bloques_de(cfg)
    if not existe(cfg.gus_maestra):
        raise ErrorFatal(f"Falta la imagen maestra de Gus: {cfg.gus_maestra}")
    if modo == "hoja_fernando":
        if existe(cfg.fernando):
            return [cfg.fernando], [], False
        return [cfg.gus_maestra], ["aún no hay referencia de Fernando: se adjunta la imagen maestra de Gus para el estilo"], False
    if modo in MODOS_BIBLIOTECA:
        return [cfg.gus_maestra], [], False
    refs: list[Path] = []
    avisos: list[str] = []
    solo_estilo = False
    presentes = b.salen(modo, escena_en)
    gus = "gus" in presentes
    if gus:
        refs.append(cfg.gus_maestra)
        if cfg.adjuntar_hoja_de_vistas and existe(cfg.gus_hoja):
            refs.append(cfg.gus_hoja)
    if "fernando" in presentes:
        if existe(cfg.fernando):
            refs.append(cfg.fernando)
        else:
            avisos.append("aún no hay referencia de Fernando (refs/fernando.png)")
    if not gus:
        estilo = imagenes_de_estilo(cfg)
        if estilo:
            refs.extend(estilo)
            solo_estilo = True
        elif not refs:
            refs.append(cfg.gus_maestra)
            solo_estilo = True
            avisos.append("sin escena de referencia de estilo: se adjunta la imagen maestra de Gus solo para el estilo")
    return refs, avisos, solo_estilo


def referencias(cfg: Config, modo: str, escena_en: str, bloques: Bloques | None = None) -> tuple[list[Path], list[str]]:
    """Imágenes que se adjuntan a la petición y avisos."""
    refs, avisos, _ = referencias_y_estilo(cfg, modo, escena_en, bloques)
    return refs, avisos


@dataclass
class Entorno:
    """El entorno que pide la columna «entorno» de una escena, ya resuelto."""

    id: str
    nombre: str
    imagen: Path | None  # None: todavía no hay imagen (o no está aprobada)
    del_episodio: bool


@dataclass
class ElementoVideo:
    """Un elemento del episodio (fila de modo «elemento») que cita una escena, ya resuelto."""

    id: str
    titulo: str  # en_edicion, en español («Gus con el traje polar»)
    tipo: str  # ropa | personaje | objeto
    nombre: str  # en inglés, para la frase del prompt («The small plane»)
    imagen: Path | None  # la aprobada (o, en el Laboratorio, la última prueba); None: todavía no hay


@dataclass
class Montaje:
    prompt: str
    bloques: list[str]
    refs: list[Path]
    avisos: list[str] = field(default_factory=list)
    previstas: list[str] = field(default_factory=list)  # lo que se adjuntará, para enseñarlo en la web
    cuenta: dict = field(default_factory=dict)  # imágenes de personajes y de objetos que se adjuntan


def _es_de_personaje(cfg: Config, ruta: Path) -> bool:
    return ruta in (cfg.gus_maestra, cfg.gus_hoja)


def _montar_plano_escala(cfg: Config, fondo_hex: str, extra: str, b: Bloques, entorno: Entorno | None) -> Montaje:
    """El plano de escala edita la imagen aprobada del entorno (la primera adjunta) y añade a Gus."""
    if not existe(cfg.gus_maestra):
        raise ErrorFatal(f"Falta la imagen maestra de Gus: {cfg.gus_maestra}")
    gus = [cfg.gus_maestra] + ([cfg.gus_hoja] if cfg.adjuntar_hoja_de_vistas and existe(cfg.gus_hoja) else [])
    refs = ([entorno.imagen] if entorno and entorno.imagen else []) + gus
    previstas = [r.name for r in refs]
    if entorno and not entorno.imagen:
        previstas.insert(0, f"entorno {entorno.id} (cuando lo apruebes)")
    prompt, usados = construir_prompt(MODO_PLANO_ESCALA, "", fondo_hex, extra, b)
    return Montaje(prompt, usados, refs, [], previstas, {"personajes": len(gus), "objetos": 1, "total": len(previstas)})


def montar(cfg: Config, modo: str, escena_en: str, fondo_hex: str, extra: str = "", bloques: Bloques | None = None,
           entorno: Entorno | None = None, elementos: list[ElementoVideo] | tuple = (),
           plano: tuple[str, Path | None] | None = None) -> Montaje:
    """Prompt completo e imágenes que se adjuntan (personajes, elementos fijos, elementos
    del episodio, entorno y su plano de escala). Un elemento, entorno o plano del episodio sin
    imagen todavía cuenta en el prompt («cuando lo apruebes»): así la web enseña el prompt con
    el que se generará. `plano` = (id del plano de escala, su imagen)."""
    b = bloques or bloques_de(cfg)
    if modo == MODO_PLANO_ESCALA:
        return _montar_plano_escala(cfg, fondo_hex, extra, b, entorno)
    refs, avisos, solo_estilo = referencias_y_estilo(cfg, modo, escena_en, b)
    if modo in MODOS_REFERENCIA:
        elementos = ()
    pegado = bloque_pegado(escena_en, b)
    if pegado:
        avisos.append(f"la descripción ya trae texto del prompt ({pegado}): escribe solo lo que pasa en la escena; "
                      "el programa añade los bloques")
    objetos = []
    for el in b.elementos_en(modo, escena_en, "objeto"):
        imagen = cfg.imagen_elemento(el.id)
        if imagen is None:
            avisos.append(f"aún no hay imagen de «{el.nombre}»: créala en Estilo → Elementos fijos")
        elif len(refs) < 14:
            refs.append(imagen)
            objetos.append(el.id)
    elementos_video = []
    de_personaje = sum(1 for r in refs if _es_de_personaje(cfg, r))
    nuevas: list[tuple[Path | None, str]] = []
    ropas = [e for e in elementos if e.tipo == "ropa"]
    if ropas and not b.sale("gus", escena_en):
        avisos.append(f"cita {ropas[0].id} ({ropas[0].titulo}), que es ropa de Gus, pero la descripción no dice «Gus»")
    if len(ropas) > 1:
        avisos.append(f"cita dos ropas de Gus a la vez ({', '.join(e.id for e in ropas)}): Gemini puede mezclarlas")
    for el in elementos:
        if el.tipo in ("ropa", "personaje"):
            de_personaje += 1
        nuevas.append((el.imagen, el.id))
        elementos_video.append((el.id, el.tipo, el.nombre))
    limite_personajes, limite_objetos, limite_total = LIMITES_REFERENCIAS.get(cfg.modelo, LIMITES_POR_DEFECTO)
    if de_personaje > limite_personajes and cfg.gus_hoja in refs:
        refs.remove(cfg.gus_hoja)
        de_personaje -= 1
        avisos.append(f"se quita la hoja de vistas de Gus para no pasar de {limite_personajes} imágenes de personajes")
    previstas = [r.name for r in refs]
    for imagen, id_ in nuevas:
        if imagen is not None:
            refs.append(imagen)
            previstas.append(f"{id_}: {imagen.name}")
        else:
            previstas.append(f"elemento {id_} (cuando lo apruebes)")
    con_entorno = False
    if modo in MODOS_CON_ENTORNO:
        if entorno is None:  # sin columna entorno: un entorno fijo que la escena nombre («living room»)
            for el in b.elementos_en(modo, escena_en, "entorno")[:1]:
                entorno = Entorno(el.id, el.nombre, cfg.imagen_elemento(el.id), False)
        if entorno is not None:
            if entorno.imagen is not None:
                refs.append(entorno.imagen)
                previstas.append(entorno.imagen.name)
                con_entorno = True
            elif entorno.del_episodio:
                previstas.append(f"entorno {entorno.id} (cuando lo apruebes)")
                con_entorno = True  # el prompt ya cuenta con él: se genera cuando esté aprobado
            else:
                avisos.append(f"aún no hay imagen de «{entorno.nombre}»: créala en Estilo → Elementos fijos")
    escala = False
    if plano is not None and con_entorno:
        escala = True
        if plano[1] is not None:
            refs.append(plano[1])
            previstas.append(f"{plano[0]}: {plano[1].name}")
        else:
            previstas.append(f"plano de escala {plano[0]} (cuando lo apruebes)")
    total = len(previstas)
    de_objeto = total - de_personaje
    if de_personaje > limite_personajes:
        avisos.append(f"adjunta {de_personaje} imágenes de personajes y el modelo admite {limite_personajes}: "
                      "puede que no respete a todos")
    if de_objeto > limite_objetos:
        avisos.append(f"adjunta {de_objeto} imágenes de objetos y lugares y el modelo admite {limite_objetos}")
    if total > limite_total:
        avisos.append(f"adjunta {total} imágenes y la API admite {limite_total} por petición: quita alguna")
    prompt, usados = construir_prompt(modo, escena_en, fondo_hex, extra, b, elementos=objetos, entorno=con_entorno,
                                      solo_estilo=solo_estilo, elementos_video=elementos_video, escala=escala)
    return Montaje(prompt, usados, refs, avisos, previstas, {"personajes": de_personaje, "objetos": de_objeto, "total": total})


def bloque_pegado(escena_en: str, b: Bloques) -> str | None:
    """Si alguien pega un prompt entero en la descripción, se duplican los bloques
    (y pueden colarse versiones antiguas). Devuelve el nombre del primer bloque que aparece."""
    texto = " ".join((escena_en or "").split()).lower()
    if len(texto) < 60:
        return None
    candidatos = [(k.upper(), v) for k, v in b.bloques.items()] + [(f"plantilla {k}", v) for k, v in b.plantillas.items()]
    for nombre, v in candidatos:
        trozo = " ".join(v.split("{")[0].split()[:7]).lower()
        if len(trozo) >= 25 and trozo in texto:
            return nombre
    for marca in ("draw it in the same crude meme-comic style", "gus is the capybara in the attached reference",
                  "the background is one flat solid color", "using the attached images as the exact reference"):
        if marca in texto:
            return "un bloque de una versión anterior"
    return None


def entorno_de(ep: Episodio, cfg: Config, fila: Fila, b: Bloques, estado: dict | None = None) -> tuple[Entorno | None, str | None]:
    """(entorno de la escena, aviso). Un entorno del episodio solo trae imagen cuando está aprobado."""
    eid = fila.entorno
    if not eid or not (fila.modo in MODOS_CON_ENTORNO or fila.es_plano_escala):
        return None, None
    if eid in ep.ids:
        return Entorno(eid, ep.fila(eid).en_edicion or eid, ep.aprobada(eid, estado), True), None
    el = b.elemento(eid)
    if el is not None and el.tipo == "entorno":
        return Entorno(el.id, el.nombre, cfg.imagen_elemento(el.id), False), None
    return None, f"el entorno «{eid}» no existe (ni en este CSV ni en los elementos fijos): se genera sin entorno"


def plano_de(ep: Episodio, fila: Fila, estado: dict | None = None, imagen_de=None) -> tuple[str, Path | None] | None:
    """(id del plano de escala que lleva la escena, su imagen; por defecto, la aprobada)."""
    if not fila.plano_escala:
        return None
    imagen_de = imagen_de or (lambda x: ep.aprobada(x, estado))
    return fila.plano_escala, imagen_de(fila.plano_escala)


def elementos_de(ep: Episodio, cfg: Config, fila: Fila, b: Bloques, estado: dict | None = None,
                 imagen_de=None) -> list[ElementoVideo]:
    """Elementos del episodio que cita la escena en la columna «elementos».
    `imagen_de(id)`: de dónde sale la imagen de cada uno (por defecto, la aprobada)."""
    if fila.es_referencia:
        return []
    imagen_de = imagen_de or (lambda x: ep.aprobada(x, estado))
    salida = []
    for eid in fila.elementos:
        if eid not in ep.ids:
            continue
        otra = ep.fila(eid)
        salida.append(ElementoVideo(
            id=eid, titulo=otra.en_edicion or eid, tipo=tipo_elemento_video(otra.escena_en, b),
            nombre=nombre_elemento_video(otra.escena_en), imagen=imagen_de(eid),
        ))
    return salida


# --------------------------------------------------------------------------
# Guardar
# --------------------------------------------------------------------------
def _meta_base(cfg: Config, ep_nombre: str, fila: Fila | None, stem: str, tamano: str, formato: str | None = None) -> dict:
    info = analizar_nombre(stem) or (stem, 0, 0)
    meta = {
        "id": info[0],
        "episodio": ep_nombre,
        "variante": info[1],
        "correccion": info[2],
        "fecha": ahora(),
        "modelo": cfg.modelo,
        "formato_respuesta": cfg.formato_respuesta(tamano, formato),
        "razonamiento": cfg.razonamiento or "por defecto del modelo",
        "coste_estimado_usd": precio_imagen(cfg.modelo, tamano),
        "programa": VERSION,
    }
    if fila is not None:
        meta.update(
            modo=fila.modo, seccion=fila.seccion, fondo_hex=fila.fondo_hex, seg=fila.seg,
            escena_en=fila.escena_en, en_edicion=fila.en_edicion,
        )
    return meta


def guardar(carpeta: Path, stem: str, res: Resultado, meta: dict) -> Path:
    ruta = carpeta / f"{stem}{res.extension}"
    meta = dict(meta)
    meta.update(
        archivo=ruta.name, interaction_id=res.interaction_id, texto_modelo=res.texto,
        uso=res.uso, intentos=res.intentos, segundos=res.segundos,
    )
    escribir_seguro(ruta, res.datos)
    escribir_json(registro_de(ruta), meta)
    return ruta


# --------------------------------------------------------------------------
# Llamadas
# --------------------------------------------------------------------------
def _comunes(cfg: Config, tamano: str, aviso, dormir, formato: str | None = None) -> dict:
    return dict(
        modelo=cfg.modelo, formato_respuesta=cfg.formato_respuesta(tamano, formato), razonamiento=cfg.razonamiento,
        intentos=cfg.reintentos, dormir=dormir, aviso=aviso,
    )


def entrada_edicion(cfg: Config, base: Path, instruccion: str) -> tuple[list[Path], str]:
    """Editar adjuntando la imagen (sin la conversación): (imágenes que se adjuntan, texto)."""
    meta_base = leer_json(registro_de(base))
    b = bloques_de(cfg)
    refs = [base]
    if b.sale("gus", meta_base.get("escena_en", "")) or b.sale("gus", instruccion):
        refs.append(cfg.gus_maestra)
        if cfg.adjuntar_hoja_de_vistas and existe(cfg.gus_hoja):
            refs.append(cfg.gus_hoja)
    texto = (
        "The first attached image is the image to edit; any other attached images are character "
        f"references. {instruccion}"
    )
    return refs, texto


def editar(cliente, cfg: Config, base: Path, instruccion: str, tamano: str, aviso=print, dormir=time.sleep):
    """Edita una imagen: primero en la misma conversación; si ya no existe, adjuntándola."""
    meta_base = leer_json(registro_de(base))
    previo = meta_base.get("interaction_id")
    formato = (meta_base.get("formato_respuesta") or {}).get("aspect_ratio")  # una corrección mantiene el formato
    comunes = _comunes(cfg, tamano, aviso, dormir, formato)
    if previo:
        try:
            return llamar(cliente, entrada=instruccion, previo=previo, **comunes), "varios_turnos", []
        except ErrorPeticion as exc:
            aviso(f"    la conversación de {base.name} ya no está disponible ({exc.codigo}); edito adjuntando la imagen")
    refs, texto = entrada_edicion(cfg, base, instruccion)
    entrada = [parte_imagen(r) for r in refs] + [parte_texto(texto)]
    return llamar(cliente, entrada=entrada, **comunes), "imagen_adjunta", refs


def instruccion_derivada(fila: Fila) -> str:
    texto = _RE_ID.sub("the previous image", fila.escena_en).strip().rstrip(".")
    texto = texto[:1].upper() + texto[1:]
    return f"{texto}. Keep everything else exactly the same."


@dataclass
class Peticion:
    """Lo que se manda a Gemini para la imagen de una escena, ya montado (sin llamar todavía).
    Lo usan generar_escena (ahora) y por_lotes (la Batch API, a mitad de precio)."""

    fila: Fila
    tamano: str
    formato: str
    meta: dict  # lo que se guarda en su .json; el número de versión se pone al guardar (con_nombre)
    refs: list[Path]  # imágenes que se adjuntan
    texto: str
    base: Path | None = None  # escena que sale de otra: la imagen aprobada que se edita
    instruccion: str = ""


def con_nombre(meta: dict, stem: str) -> dict:
    """El .json con el id, la versión y la corrección del nombre del archivo («E01-006_v2»)."""
    info = analizar_nombre(stem) or (stem, 0, 0)
    return {**meta, "id": info[0], "variante": info[1], "correccion": info[2]}


def preparar_escena(ep: Episodio, cfg: Config, id_: str, extra: str = "", prompt: str | None = None) -> Peticion:
    """Monta la petición de una imagen nueva de la escena. Con «prompt» se envía ese texto tal
    cual en vez del montado con el CSV y los bloques (en una escena que sale de otra, sustituye a
    la instrucción). Falla si la escena espera a otra imagen que aún no está aprobada."""
    prompt = (prompt or "").strip() or None
    fila = ep.fila(id_)
    if not fila.es_generable:
        raise ValueError(f"{fila.id} no se genera (modo {fila.modo}).")
    tamano = cfg.tamano
    dep = ep.dependencia(fila)
    formato = formato_de(cfg, fila.modo)
    if dep and ep.aprobada(dep) is not None:
        formato = (leer_json(registro_de(ep.aprobada(dep))).get("formato_respuesta") or {}).get("aspect_ratio") or formato
    meta = _meta_base(cfg, ep.nombre, fila, f"{fila.id}_v1", tamano, formato)
    if dep:
        base = ep.aprobada(dep)
        if base is None:
            raise ValueError(f"{fila.id} se hace a partir de {dep}: aprueba antes {dep}.")
        instruccion = prompt or instruccion_derivada(fila)
        if extra.strip() and not prompt:
            instruccion += " " + bloques_de(cfg).extra.format(extra=extra.strip().rstrip("."))
        refs, texto = entrada_edicion(cfg, base, instruccion)
        meta.update(
            tipo="derivada", instruccion=instruccion, extra="" if prompt else extra.strip(), prompt_editado=bool(prompt),
            basada_en=f"{dep}: {base.name}",
            metodo="imagen_adjunta", previous_interaction_id=leer_json(registro_de(base)).get("interaction_id"),
            referencias=[r.name for r in refs],
        )
        return Peticion(fila, tamano, formato, meta, refs, texto, base, instruccion)
    b = bloques_de(cfg)
    entorno, _ = entorno_de(ep, cfg, fila, b)
    if entorno is not None and entorno.del_episodio and entorno.imagen is None:
        raise ValueError(f"{fila.id} pasa en el entorno {entorno.id}: aprueba antes {entorno.id}.")
    elementos = elementos_de(ep, cfg, fila, b)
    faltan = [e.id for e in elementos if e.imagen is None]
    if faltan:
        raise ValueError(f"{fila.id} usa {', '.join(faltan)}: apruébalo antes.")
    plano = plano_de(ep, fila)
    if plano is not None and plano[1] is None:
        raise ValueError(f"{fila.id} lleva el plano de escala {plano[0]}: apruébalo antes.")
    m = montar(cfg, fila.modo, fila.escena_en, fila.fondo_hex, "" if prompt else extra, b, entorno, elementos, plano)
    texto = prompt or m.prompt
    meta.update(
        tipo="nueva", prompt=texto, extra="" if prompt else extra.strip(), prompt_editado=bool(prompt),
        bloques=[] if prompt else m.bloques,
        referencias=[r.name for r in m.refs], fecha_guia=b.fecha_guia,
        entorno=(f"{entorno.id}: {entorno.imagen.name}" if entorno and entorno.imagen else None),
        elementos=[f"{e.id}: {e.imagen.name}" for e in elementos if e.imagen],
        plano_escala=f"{plano[0]}: {plano[1].name}" if plano else None,
    )
    return Peticion(fila, tamano, formato, meta, m.refs, texto)


def generar_escena(
    ep: Episodio, cfg: Config, cliente, id_: str, extra: str = "", aviso=print, dormir=time.sleep,
    prompt: str | None = None,
) -> Path:
    """Genera una imagen nueva de la escena (v1, o v2, v3… si ya había) y la pone en uso.
    «prompt»: ver preparar_escena. Solo para esta versión: no cambia el CSV. Las imágenes
    adjuntas son las mismas. Una escena que sale de otra se edita en la misma conversación."""
    pet = preparar_escena(ep, cfg, id_, extra, prompt)
    stem = f"{pet.fila.id}_v{siguiente_variante(ep.imagenes, pet.fila.id)}"
    meta = con_nombre(pet.meta, stem)
    if pet.base is not None:
        res, metodo, refs = editar(cliente, cfg, pet.base, pet.instruccion, pet.tamano, aviso, dormir)
        meta.update(metodo=metodo, referencias=[r.name for r in refs])
    else:
        entrada = [parte_imagen(r) for r in pet.refs] + [parte_texto(pet.texto)]
        res = llamar(cliente, entrada=entrada, **_comunes(cfg, pet.tamano, aviso, dormir, pet.formato))
    ruta = guardar(ep.imagenes, stem, res, meta)
    ep.usar(pet.fila.id, ruta.name)
    return ruta


def subir_escena(ep: Episodio, cfg: Config, id_: str, nombre: str, datos_b64: str) -> tuple[Path, str | None]:
    """Una imagen que subes tú sustituye a la que hay: se guarda como versión nueva (v2, v3…),
    se pone en uso y hay que aprobarla. La anterior se queda en el historial. No cuesta nada.
    Devuelve la ruta y un aviso si la forma no es la del episodio."""
    from PIL import Image

    from .estudio import EXT_POR_MIME, leer_subida

    fila = ep.fila(id_)
    if not fila.es_generable:
        raise ValueError(f"{fila.id} no lleva imagen (modo {fila.modo}).")
    datos, mime = leer_subida(datos_b64)
    with Image.open(io.BytesIO(datos)) as im:
        ancho, alto = im.size
    stem = f"{fila.id}_v{siguiente_variante(ep.imagenes, fila.id)}"
    ruta = ep.imagenes / f"{stem}{EXT_POR_MIME[mime]}"
    formato = formato_de(cfg, fila.modo)
    # escena_en: para que, si luego la corriges, se adjunte a Gus cuando sale en la escena
    meta = {"tipo": "subida", "fecha": ahora(), "episodio": ep.nombre, "id": fila.id, "escena_en": fila.escena_en,
            "archivo": ruta.name,
            "origen": f"subida:{Path(nombre or 'imagen').name}", "ancho": ancho, "alto": alto,
            "formato_respuesta": {"aspect_ratio": formato}, "coste_estimado_usd": 0}
    ep.imagenes.mkdir(parents=True, exist_ok=True)
    escribir_seguro(ruta, datos)
    escribir_json(registro_de(ruta), meta)
    ep.usar(fila.id, ruta.name)
    aviso = None
    try:
        a, b = (int(x) for x in formato.split(":"))
        if abs(ancho / alto - a / b) > 0.03:
            aviso = (f"la imagen mide {ancho}×{alto} y las de esta escena son {formato}: "
                     "en el montaje se verá recortada o con bandas")
    except (ValueError, ZeroDivisionError):
        pass
    return ruta, aviso


def corregir_escena(
    ep: Episodio, cfg: Config, cliente, id_: str, instruccion: str, base_nombre: str | None = None,
    aviso=print, dormir=time.sleep,
) -> Path:
    """Corrige la versión en uso (o la indicada) y pone la corrección en uso."""
    instruccion = (instruccion or "").strip()
    if not instruccion:
        raise ValueError("Escribe qué hay que cambiar.")
    fila = ep.fila(id_)
    base = (ep.imagenes / Path(base_nombre).name) if base_nombre else ep.actual(fila.id)
    if base is None or not base.exists():
        raise ValueError(f"{fila.id} no tiene imagen que corregir.")
    info = analizar_nombre(base.name)
    if not info or info[0] != fila.id:
        raise ValueError(f"{base.name} no es una imagen de {fila.id}.")
    meta_base = leer_json(registro_de(base))
    tamano = (meta_base.get("formato_respuesta") or {}).get("image_size") or cfg.tamano
    stem = siguiente_correccion(ep.imagenes, base)
    res, metodo, refs = editar(cliente, cfg, base, instruccion, tamano, aviso, dormir)
    meta = _meta_base(cfg, ep.nombre, fila, stem, tamano, (meta_base.get("formato_respuesta") or {}).get("aspect_ratio"))
    meta.update(
        tipo="correccion", instruccion=instruccion, basada_en=base.name, metodo=metodo,
        previous_interaction_id=meta_base.get("interaction_id"), referencias=[r.name for r in refs],
    )
    ruta = guardar(ep.imagenes, stem, res, meta)
    ep.usar(fila.id, ruta.name)
    return ruta


@dataclass
class ContextoLab:
    """Una fila de un episodio cargada en el Laboratorio: su entorno y sus elementos
    se adjuntan como en el episodio (la imagen aprobada o, si no, la última prueba del Laboratorio)."""

    episodio: str
    id: str
    entorno: Entorno | None = None
    elementos: list[ElementoVideo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    plano: tuple[str, Path | None] | None = None

    @property
    def clave(self) -> str:
        return f"{self.episodio}/{self.id}"


def ultima_prueba_de(cfg: Config, episodio: str, id_: str) -> Path | None:
    """La prueba más reciente del Laboratorio hecha desde esa fila del episodio."""
    carpeta = cfg.carpeta_pruebas
    if not carpeta.exists():
        return None
    clave = f"{episodio}/{id_}"
    for p in sorted((p for p in carpeta.iterdir() if p.suffix.lower() in EXTENSIONES_IMAGEN and not p.stem.endswith("_sinfondo")),
                    key=lambda p: p.stat().st_mtime, reverse=True):
        if leer_json(registro_de(p)).get("fila") == clave:
            return p
    return None


def contexto_lab(ep: Episodio, cfg: Config, id_: str, b: Bloques | None = None) -> ContextoLab:
    b = b or bloques_de(cfg)
    fila = ep.fila(id_)
    dep = ep.dependencia(fila)
    if dep:
        raise ValueError(f"{fila.id} es una corrección de {dep} («same shot as…»): se prueba en el episodio, "
                         f"corrigiendo la imagen aprobada de {dep}.")
    if not fila.es_generable:
        raise ValueError(f"{fila.id} no se genera (modo {fila.modo}).")
    estado = ep.leer_estado()
    ctx = ContextoLab(ep.nombre, fila.id)

    def imagen(x: str) -> Path | None:
        return ep.aprobada(x, estado) or ultima_prueba_de(cfg, ep.nombre, x)

    entorno, aviso = entorno_de(ep, cfg, fila, b, estado)
    if aviso:
        ctx.avisos.append(aviso)
    if entorno is not None and entorno.del_episodio:
        entorno.imagen = imagen(entorno.id)
        if entorno.imagen is None:
            if fila.es_plano_escala:
                raise ValueError(f"{fila.id} edita la imagen de {entorno.id} ({entorno.nombre}): genérala antes aquí.")
            ctx.avisos.append(f"aún no hay imagen de {entorno.id} ({entorno.nombre}): genérala antes aquí; "
                              "de momento la prueba va sin entorno")
            entorno = None
    ctx.entorno = entorno
    plano = plano_de(ep, fila, estado, imagen_de=imagen)
    if plano is not None and plano[1] is None:
        ctx.avisos.append(f"aún no hay imagen del plano de escala {plano[0]}: genérala antes aquí; de momento la prueba va sin ella")
        plano = None
    ctx.plano = plano
    for el in elementos_de(ep, cfg, fila, b, estado, imagen_de=imagen):
        if el.imagen is None:
            ctx.avisos.append(f"aún no hay imagen de {el.id} ({el.titulo}): genérala antes aquí; de momento la prueba va sin él")
        else:
            ctx.elementos.append(el)
    return ctx


def montar_lab(cfg: Config, modo: str, escena_en: str, fondo_hex: str, extra: str, b: Bloques,
               ctx: ContextoLab | None = None) -> Montaje:
    if ctx is None:
        return montar(cfg, modo, escena_en, fondo_hex, extra, b)
    m = montar(cfg, modo, escena_en, fondo_hex, extra, b, ctx.entorno, ctx.elementos, ctx.plano)
    m.avisos = ctx.avisos + m.avisos
    return m


def generar_prueba(
    cfg: Config, cliente, modo: str, fondo_hex: str, escena_en: str, extra: str = "", tamano: str = "1K",
    aviso=print, dormir=time.sleep, ctx: ContextoLab | None = None,
) -> Path:
    """Laboratorio: una imagen suelta, fuera de cualquier episodio (o una fila de un episodio, con `ctx`)."""
    if modo not in MODOS_GENERABLES and modo not in MODOS_BIBLIOTECA and not (modo == MODO_PLANO_ESCALA and ctx is not None):
        raise ValueError(f"Modo «{modo}» no válido.")
    if modo in MODOS_GENERABLES and not (escena_en or "").strip():
        raise ValueError("Escribe la descripción de la escena (en inglés).")
    b = bloques_de(cfg)
    m = montar_lab(cfg, modo, escena_en, fondo_hex, extra, b, ctx)
    prompt, usados, refs = m.prompt, m.bloques, m.refs
    formato = formato_de(cfg, modo)
    res = llamar(cliente, entrada=[parte_imagen(r) for r in refs] + [parte_texto(prompt)],
                 **_comunes(cfg, tamano, aviso, dormir, formato))
    base = f"P-{datetime.now():%Y%m%d-%H%M%S}"
    stem, n = f"{base}_v1", 1
    while any((cfg.carpeta_pruebas / f"{stem}{ext}").exists() for ext in EXTENSIONES_IMAGEN):
        n += 1
        stem = f"{base}{chr(96 + n)}_v1"
    fila = Fila(id=stem[:-3], seccion="laboratorio", modo=modo, fondo_hex=fondo_hex, seg="", escena_en=escena_en, en_edicion="")
    meta = _meta_base(cfg, "laboratorio", fila, stem, tamano, formato)
    meta.update(tipo="prueba", prompt=prompt, extra=(extra or "").strip(), bloques=usados,
                referencias=[r.name for r in refs], fecha_guia=b.fecha_guia)
    if ctx is not None:
        meta.update(fila=ctx.clave, entorno=(f"{ctx.entorno.id}: {ctx.entorno.imagen.name}" if ctx.entorno and ctx.entorno.imagen else None),
                    elementos=[f"{e.id}: {e.imagen.name}" for e in ctx.elementos],
                    plano_escala=f"{ctx.plano[0]}: {ctx.plano[1].name}" if ctx.plano else None)
    return guardar(cfg.carpeta_pruebas, stem, res, meta)


# --------------------------------------------------------------------------
# Plan del episodio (lo que enseña la web)
# --------------------------------------------------------------------------
def _version(p: Path) -> dict:
    meta = leer_json(registro_de(p))
    info = analizar_nombre(p.name) or ("", 0, 0)
    return {
        "archivo": p.name,
        "v": info[1],
        "c": info[2],
        "tipo": meta.get("tipo", ""),
        "instruccion": meta.get("instruccion", ""),
        "extra": meta.get("extra", ""),
        "basada_en": meta.get("basada_en", ""),
        "metodo": meta.get("metodo", ""),
        "prompt": meta.get("prompt", ""),
        "prompt_editado": bool(meta.get("prompt_editado")),
        "subida": str(meta.get("origen", ""))[len("subida:"):] if meta.get("tipo") == "subida" else "",
        "banco": str(meta.get("origen", ""))[len("banco:"):] if meta.get("tipo") == "banco" else "",
        "referencias": meta.get("referencias", []),
        "fecha": meta.get("fecha", ""),
        "segundos": meta.get("segundos"),
        "modelo": meta.get("modelo", ""),
        "tamano": (meta.get("formato_respuesta") or {}).get("image_size", ""),
        "texto_modelo": meta.get("texto_modelo", ""),
        "sin_fondo": p.with_name(f"{p.stem}_sinfondo.png").exists(),
    }


def _avisos_de_continuidad(fila: Fila, b: Bloques, con_fernando: set[str]) -> list[str]:
    """Lo que debería decir una escena en un entorno (solo con los bloques del plano de escala):
    una medida de Gus con algo del sitio y, si Fernando vive allí, dónde está."""
    if "plano_escala" not in b.bloques or fila.modo != "escena" or not fila.plano_escala:
        return []
    avisos = []
    if not _RE_MEDIDA.search(fila.escena_en):
        avisos.append("no da ninguna medida de Gus con algo del sitio (por ejemplo, mesa de 75 cm o puerta de 2 m)")
    if fila.entorno in con_fernando and not b.sale("fernando", fila.escena_en):
        avisos.append("no dice dónde está Fernando, y otras escenas de este sitio sí lo nombran: si no se nombra, no sale")
    return avisos


def plan(ep: Episodio, cfg: Config) -> list[dict]:
    if ep.es_ejercicios:  # canal de ejercicios (ComfyUI, 0.10)
        from .canal_ejercicios import plan_ejercicios
        return plan_ejercicios(ep, cfg)
    b = bloques_de(cfg)
    estado = ep.leer_estado()
    usan: dict[str, list[str]] = {}
    con_fernando: set[str] = set()  # entornos donde alguna escena nombra a Fernando
    for fila in ep.filas:
        if fila.es_plano_escala:
            continue
        for x in [fila.entorno, fila.plano_escala, *fila.elementos]:
            if x:
                usan.setdefault(x, []).append(fila.id)
        if fila.entorno and b.sale("fernando", fila.escena_en):
            con_fernando.add(fila.entorno)
    filas = []
    for fila in ep.filas:
        d = {
            "id": fila.id, "seccion": fila.seccion, "modo": fila.modo, "fondo_hex": fila.fondo_hex,
            "seg": fila.seg, "escena_en": fila.escena_en, "en_edicion": fila.en_edicion,
            "repite": fila.repite, "depende_de": None, "generable": fila.es_generable,
            "prompt": "", "bloques": [], "referencias": [], "avisos": [], "instruccion": "",
            "estado": "no_se_genera", "actual": None, "aprobada": None, "versiones": [], "prompt_cambiado": False,
            "entorno": fila.entorno, "es_entorno": fila.es_entorno, "usan_entorno": usan.get(fila.id, []) if fila.es_entorno else [],
            "elementos": fila.elementos, "es_elemento": fila.es_elemento, "es_referencia": fila.es_referencia,
            "usan_elemento": usan.get(fila.id, []) if fila.es_elemento else [],
            "tipo_elemento": tipo_elemento_video(fila.escena_en, b) if fila.es_elemento else None,
            "espera_a": None, "esperas": [], "cuenta": {}, "redo": False,
            "es_plano_escala": fila.es_plano_escala, "plano_escala": fila.plano_escala,
            "usan_plano": usan.get(fila.id, []) if fila.es_plano_escala else [],
        }
        entorno = None
        plano = None
        elementos: list[ElementoVideo] = []
        if fila.es_generable:
            dep = ep.dependencia(fila)
            d["depende_de"] = dep
            if dep:
                d["instruccion"] = instruccion_derivada(fila)
            else:
                entorno, aviso_entorno = entorno_de(ep, cfg, fila, b, estado)
                elementos = elementos_de(ep, cfg, fila, b, estado)
                plano = plano_de(ep, fila, estado)
                m = montar(cfg, fila.modo, fila.escena_en, fila.fondo_hex, "", b, entorno, elementos, plano)
                d["prompt"], d["bloques"], d["cuenta"] = m.prompt, m.bloques, m.cuenta
                d["referencias"], d["avisos"] = m.previstas, m.avisos + ([aviso_entorno] if aviso_entorno else [])
                d["avisos"] += _avisos_de_continuidad(fila, b, con_fernando)
            faltan = [x for x in ep.esperas(fila) if ep.aprobada(x, estado) is None]
            d["espera_a"] = faltan[0] if faltan else None
            d["esperas"] = faltan
            versiones = ep.versiones(fila.id)
            d["versiones"] = [_version(p) for p in versiones]
            actual = ep.actual(fila.id, estado)
            aprobada = ep.aprobada(fila.id, estado)
            d["actual"] = actual.name if actual else None
            d["aprobada"] = aprobada.name if aprobada else None
            d["redo"] = bool(not aprobada and ep.en_redo(fila.id, estado))
            if aprobada:
                d["estado"] = "aprobada"
            elif actual:
                d["estado"] = "pendiente"
            elif d["espera_a"]:
                d["estado"] = "espera"
            else:
                d["estado"] = "sin_imagen"
            if actual is not None:
                meta = leer_json(registro_de(actual))
                if meta.get("tipo") == "nueva" and meta.get("prompt") and not meta.get("prompt_editado"):
                    ahora_prompt = montar(cfg, fila.modo, fila.escena_en, fila.fondo_hex, meta.get("extra", ""), b, entorno,
                                          elementos, plano).prompt
                    d["prompt_cambiado"] = " ".join(ahora_prompt.split()) != " ".join(meta["prompt"].split())
        elif fila.modo == "solo_texto":
            d["estado"] = "solo_texto"
        elif fila.repite:
            d["estado"] = "repetir"
        filas.append(d)
    return filas


def estados_de(ep: Episodio, cfg: Config) -> list[dict]:
    """Solo el estado de cada fila (lo que necesita la lista de episodios), sin montar los
    prompts como plan(): así la lista no tarda más por tener más episodios o más escenas.
    Avisa de los mismos fallos del estilo que plan()."""
    if ep.es_ejercicios:  # canal de ejercicios (ComfyUI): sin bloques ni Gus
        from .canal_ejercicios import cargar_estilo
        cargar_estilo(ep.carpeta)
    else:
        bloques_de(cfg)
    estado = ep.leer_estado()
    filas = []
    for fila in ep.filas:
        if not fila.es_generable:
            filas.append({"generable": False, "estado": "no_se_genera", "redo": False})
            continue
        if not ep.es_ejercicios and not existe(cfg.gus_maestra):
            raise ErrorFatal(f"Falta la imagen maestra de Gus: {cfg.gus_maestra}")
        aprobada = ep.aprobada(fila.id, estado)
        if aprobada:
            valor = "aprobada"
        elif ep.actual(fila.id, estado):
            valor = "pendiente"
        elif any(ep.aprobada(x, estado) is None for x in ep.esperas(fila)):
            valor = "espera"
        else:
            valor = "sin_imagen"
        filas.append({"generable": True, "estado": valor, "redo": bool(not aprobada and ep.en_redo(fila.id, estado))})
    return filas


def por_generar(filas: list[dict]) -> tuple[list[str], list[str]]:
    """(ids que se pueden generar ya, ids que esperan a que se apruebe otra escena)."""
    listos = [f["id"] for f in filas if f["estado"] == "sin_imagen"]
    espera = [f["id"] for f in filas if f["estado"] == "espera"]
    return listos, espera
