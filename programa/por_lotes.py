"""Generar por lotes con la Batch API de Gemini: la mitad de precio, a cambio de esperar (hasta 24 h).

Comprobado en la documentación oficial el 29/10/2026:
https://ai.google.dev/gemini-api/docs/batch-api
https://ai.google.dev/gemini-api/docs/generate-content/image-generation
https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-2.1 (admite la Batch API)

La Batch API solo funciona con generateContent, no con la Interactions API que usa el resto
del programa: aquí las peticiones tienen esa otra forma (contents/parts, generationConfig).
Las imágenes de referencia se suben una vez a la Files API (gratis; Google las borra a las
48 h) y cada petición las cita; las peticiones van en un archivo JSONL y los resultados
vuelven en otro.

Lo enviado se apunta en episodios/<ep>/lotes-google.json, así que se sigue aunque se cierre
el programa. Estados de un lote: «preparando» (subiendo), «enviado» (en Google), «terminado»,
«fallido», «cancelado», «caducado» (Google no lo acabó en 48 h) y «error_envio» (no llegó a
crearse: no cuesta nada). Mirar cómo va un lote es gratis.
"""

from __future__ import annotations

import base64
import io
import json
import threading
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from .archivos import ahora, escribir_json, leer_json, siguiente_variante
from .config import Config
from .episodios import Episodio
from .gemini import MIME_POR_EXTENSION, ErrorFatal, ErrorImagen, Resultado, clasificar, mime_de_bytes
from .generar import Peticion, con_nombre, guardar
from .precios import DESCUENTO_LOTES

ARCHIVO = "lotes-google.json"
PENDIENTES = ("preparando", "enviado")
TERMINADO_POR_ESTADO = {"SUCCEEDED": "terminado", "FAILED": "fallido", "CANCELLED": "cancelado", "EXPIRED": "caducado"}
SIN_RESULTADO = {
    "SUCCEEDED": "Google no ha devuelto nada para esta escena.",
    "FAILED": "El lote ha fallado en Google.",
    "CANCELLED": "Cancelaste el lote antes de que se hiciera.",
    "EXPIRED": "Google no la hizo a tiempo: el lote caduca a las 48 h. No se cobra.",
}
# Tokens de salida de una imagen de Nano Banana 2.1 (documentación, 29/10/2026), por si la
# respuesta no los separa por tipo: sin ellos, la imagen se contaría a precio de texto.
TOKENS_IMAGEN = {"1K": 1120, "2K": 1680, "4K": 2520}
_cerrojo = threading.RLock()


# --------------------------------------------------------------------------
# lotes-google.json
# --------------------------------------------------------------------------
def _ruta(ep: Episodio) -> Path:
    return ep.carpeta / ARCHIVO


def leer(ep: Episodio) -> list[dict]:
    return list(leer_json(_ruta(ep)).get("lotes") or [])


def buscar(ep: Episodio, id_lote: str) -> dict:
    for lote in leer(ep):
        if lote.get("id") == id_lote:
            return lote
    raise ValueError(f"No encuentro el lote {id_lote}.")


def _cambiar(ep: Episodio, id_lote: str, **cambios) -> dict:
    with _cerrojo:
        lotes = leer(ep)
        for lote in lotes:
            if lote.get("id") == id_lote:
                lote.update(cambios)
                escribir_json(_ruta(ep), {"lotes": lotes})
                return lote
    raise ValueError(f"No encuentro el lote {id_lote}.")


def pendientes(ep: Episodio, lotes: list[dict] | None = None) -> list[dict]:
    return [x for x in (leer(ep) if lotes is None else lotes) if x.get("estado") in PENDIENTES]


def hay_pendientes(carpeta: Path) -> bool:
    """Si la carpeta de un episodio tiene lotes en marcha (vale aunque su CSV esté roto)."""
    return any(x.get("estado") in PENDIENTES for x in leer_json(carpeta / ARCHIVO).get("lotes") or [])


def en_lote(ep: Episodio, lotes: list[dict] | None = None) -> dict[str, dict]:
    """Escenas que esperan a un lote: {id: lote}."""
    salida = {}
    for lote in pendientes(ep, lotes):
        hechas = set(lote.get("guardadas") or {}) | set(lote.get("fallos") or {})
        for id_ in lote.get("ids") or []:
            if id_ not in hechas:
                salida[id_] = lote
    return salida


def para_la_web(ep: Episodio, lotes: list[dict] | None = None) -> list[dict]:
    """Los lotes que enseña la página del episodio: los que siguen en marcha y los
    terminados que aún no has marcado como vistos."""
    salida = []
    for lote in leer(ep) if lotes is None else lotes:
        if lote.get("estado") in PENDIENTES or not lote.get("visto"):
            fallos = lote.get("fallos") or {}
            salida.append({
                **{k: lote.get(k) for k in ("id", "estado", "creado", "enviado", "comprobado", "terminado",
                                            "estado_google", "cuenta", "error", "cancelando")},
                "total": len(lote.get("ids") or []), "hechas": len(lote.get("guardadas") or {}),
                "fallos": len(fallos), "con_error": sorted(fallos)[:30],
            })
    return salida


def fallos_sin_ver(ep: Episodio, lotes: list[dict] | None = None) -> dict[str, tuple[str, str]]:
    """{id: (error, fecha)} de los lotes terminados que aún no has marcado como vistos."""
    salida = {}
    for lote in leer(ep) if lotes is None else lotes:
        if lote.get("estado") not in PENDIENTES and not lote.get("visto"):
            for id_, error in (lote.get("fallos") or {}).items():
                salida[id_] = (error, lote.get("terminado") or "")
    return salida


def nuevo(ep: Episodio, cfg: Config, peticiones: list[Peticion]) -> dict:
    """Apunta un lote nuevo («preparando»): desde ya, esas escenas están «en lote»."""
    if not peticiones:
        raise ValueError("No hay escenas que mandar.")
    with _cerrojo:
        lotes = leer(ep)
        id_lote = f"{ep.nombre}-{datetime.now():%Y%m%d-%H%M%S}"
        while any(x.get("id") == id_lote for x in lotes):
            id_lote += "b"
        registro = {
            "id": id_lote, "estado": "preparando", "creado": ahora(), "modelo": cfg.modelo,
            "ids": [p.fila.id for p in peticiones],
            "peticiones": {p.fila.id: _apunte(p) for p in peticiones},
            "guardadas": {}, "fallos": {},
        }
        lotes.append(registro)
        escribir_json(_ruta(ep), {"lotes": lotes})
    return registro


def _apunte(p: Peticion) -> dict:
    meta = dict(p.meta, por_lotes=True)
    if meta.get("coste_estimado_usd"):
        meta["coste_estimado_usd"] = round(meta["coste_estimado_usd"] * DESCUENTO_LOTES, 4)
    return {"meta": meta, "refs": [str(r) for r in p.refs], "texto": p.texto, "formato": p.formato, "tamano": p.tamano}


# --------------------------------------------------------------------------
# Forma de las peticiones y de las respuestas (generateContent)
# --------------------------------------------------------------------------
def peticion_rest(texto: str, adjuntos: list[tuple[str, str]], formato: str, tamano: str, razonamiento: str = "") -> dict:
    """Una petición de generateContent, la forma que pide la Batch API. adjuntos = [(uri, mime)]:
    las imágenes ya subidas a la Files API, en el mismo orden que en el modo normal (y el texto al final)."""
    partes = [{"fileData": {"mimeType": mime, "fileUri": uri}} for uri, mime in adjuntos] + [{"text": texto}]
    config = {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": formato, "imageSize": tamano}}
    if razonamiento:
        config["thinkingConfig"] = {"thinkingLevel": razonamiento.capitalize()}
    return {"contents": [{"role": "user", "parts": partes}], "generationConfig": config}


def estado_de(lote: dict) -> str:
    """PENDING, RUNNING, SUCCEEDED, FAILED, CANCELLED o EXPIRED. La documentación lo pone en
    «state» o en «metadata.state», como JOB_STATE_… o BATCH_STATE_…: vale cualquiera."""
    for sitio in (lote, lote.get("metadata") or {}, lote.get("response") or {}):
        estado = sitio.get("state")
        if isinstance(estado, str) and estado:
            return estado.rsplit("STATE_", 1)[-1]
    if lote.get("done"):
        return "FAILED" if lote.get("error") else "SUCCEEDED"
    return "PENDING"


def cuenta_de(lote: dict) -> dict | None:
    """Cuántas peticiones lleva hechas, si Google lo dice (metadata.batchStats)."""
    for sitio in (lote.get("metadata") or {}, lote):
        stats = sitio.get("batchStats") or sitio.get("batch_stats")
        if isinstance(stats, dict):
            def numero(clave):
                try:
                    return int(stats.get(clave) or 0)  # los int64 vienen como texto
                except (TypeError, ValueError):
                    return 0
            return {"total": numero("requestCount"), "hechas": numero("successfulRequestCount"),
                    "fallos": numero("failedRequestCount"), "pendientes": numero("pendingRequestCount")}
    return None


def _en(d: dict, *camino):
    for clave in camino:
        if not isinstance(d, dict):
            return None
        d = d.get(clave)
    return d


def archivo_resultados(lote: dict) -> str | None:
    """El archivo con las respuestas («files/abc»). La documentación da dos caminos distintos."""
    for camino in (("response", "responsesFile"), ("dest", "fileName"), ("metadata", "output", "responsesFile"),
                   ("output", "responsesFile"), ("response", "output", "responsesFile"), ("metadata", "dest", "fileName")):
        valor = _en(lote, *camino)
        if isinstance(valor, str) and valor:
            return valor
    return None


def _en_linea(lote: dict) -> list[dict]:
    """Respuestas que vienen dentro del propio lote (inlinedResponses), si las hay."""
    for camino in (("response", "inlinedResponses"), ("dest", "inlinedResponses"), ("metadata", "output", "inlinedResponses"),
                   ("output", "inlinedResponses")):
        valor = _en(lote, *camino)
        if isinstance(valor, dict):
            valor = valor.get("inlinedResponses")
        if isinstance(valor, list):
            return valor
    return []


def error_de(lote: dict) -> str:
    error = lote.get("error") or _en(lote, "metadata", "error") or {}
    return str(error.get("message") or error) if error else ""


def uso_de(metadatos: dict | None, tamano: str) -> dict | None:
    """Los tokens de generateContent (usageMetadata) con los nombres de la Interactions API,
    que son los que usa precios.coste_de."""
    if not metadatos:
        return None
    salida = [{"modality": str(d.get("modality", "")).lower(), "tokens": int(d.get("tokenCount") or 0)}
              for d in metadatos.get("candidatesTokensDetails") or []]
    candidatos = int(metadatos.get("candidatesTokenCount") or 0)
    if not any(d["modality"] == "image" for d in salida) and candidatos:
        salida.append({"modality": "image", "tokens": min(candidatos, TOKENS_IMAGEN.get(tamano, candidatos))})
    return {
        "total_input_tokens": int(metadatos.get("promptTokenCount") or 0),
        "total_output_tokens": candidatos,
        "total_thought_tokens": int(metadatos.get("thoughtsTokenCount") or 0),
        "output_tokens_by_modality": salida,
        "total_tokens": int(metadatos.get("totalTokenCount") or 0),
        "fuente": "generateContent (por lotes)",
    }


def leer_resultado(linea: dict, tamano: str) -> Resultado:
    """La imagen de una línea del archivo de resultados ({"key", "response"} o {"key", "error"})."""
    error = linea.get("error") or (linea.get("status") if isinstance(linea.get("status"), dict) else None)
    if error and not linea.get("response"):
        raise ErrorImagen(f"Google no la ha hecho: {error.get('message') or error}")
    respuesta = linea.get("response") or {}
    candidatos = respuesta.get("candidates") or []
    partes = _en(candidatos[0], "content", "parts") or [] if candidatos else []
    imagen, textos = None, []
    for parte in partes:
        if parte.get("thought"):  # borradores del razonamiento: no son la imagen final
            continue
        datos = parte.get("inlineData") or parte.get("inline_data")
        if datos and datos.get("data"):
            imagen = datos
        elif parte.get("text"):
            textos.append(parte["text"])
    texto = " ".join(textos).strip()
    if imagen is None:
        motivo = candidatos[0].get("finishReason") if candidatos else _en(respuesta, "promptFeedback", "blockReason")
        raise ErrorImagen("El modelo no ha devuelto imagen" + (f" ({motivo})" if motivo else "") + "."
                          + (f" Dice: {texto[:300]}" if texto else ""))
    datos = base64.b64decode(imagen["data"])
    mime = mime_de_bytes(datos) or imagen.get("mimeType") or imagen.get("mime_type") or "image/png"
    return Resultado(datos=datos, mime=mime, interaction_id=None, texto=texto,
                     uso=uso_de(respuesta.get("usageMetadata"), tamano), extra={"response_id": respuesta.get("responseId")})


def a_jpeg(res: Resultado) -> Resultado:
    """generateContent no deja pedir JPEG: si llega PNG, se guarda en JPEG como las demás."""
    from PIL import Image

    with Image.open(io.BytesIO(res.datos)) as im:
        salida = io.BytesIO()
        im.convert("RGB").save(salida, format="JPEG", quality=95)
    return replace(res, datos=salida.getvalue(), mime="image/jpeg")


def explicar(exc: Exception) -> str:
    tipo = clasificar(exc)
    if tipo == "clave":
        return f"La API rechaza la clave (401/403): revísala en Ajustes. Detalle: {exc}"
    if tipo == "ritmo":
        return f"Google dice que se ha superado un límite (429): prueba más tarde. Detalle: {exc}"
    if tipo == "red":
        return f"No hay conexión con Google: {exc}"
    return str(exc) or type(exc).__name__


# --------------------------------------------------------------------------
# Enviar, comprobar, recoger y cancelar
# --------------------------------------------------------------------------
def _subir(cliente, datos: bytes, mime: str, nombre: str, dormir=time.sleep) -> dict:
    archivo = cliente.subir_archivo(datos, mime, nombre)
    for _ in range(30):
        if archivo.get("state") in (None, "", "ACTIVE"):
            break
        if archivo.get("state") == "FAILED":
            raise ErrorImagen(f"Google no ha podido procesar {nombre}.")
        dormir(1)
        archivo = cliente.archivo(archivo["name"])
    else:
        raise ErrorImagen(f"Google sigue procesando {nombre}: vuelve a mandar el lote dentro de un rato.")
    if not archivo.get("name") or not archivo.get("uri"):
        raise ErrorImagen(f"La Files API no ha devuelto el nombre de {nombre}.")
    return archivo


def _revisar_forma(cliente, modelo: str, peticion: dict, aviso) -> None:
    """countTokens es gratis: si Google no entiende la forma de las peticiones (un campo con
    otro nombre, un valor que no existe), lo dice aquí y no se crea el lote."""
    try:
        cliente.contar_tokens(modelo, peticion)
    except Exception as exc:  # noqa: BLE001
        texto = str(exc)
        if clasificar(exc) == "peticion" and any(
                p in texto for p in ("Invalid JSON payload", "Unknown name", "Invalid value", "Cannot find field")):
            raise ErrorImagen(f"Google no entiende la forma de las peticiones (no se ha mandado nada ni cobrado): {exc}") from exc
        aviso(f"    aviso: no he podido revisar la petición con countTokens ({texto[:160]}); sigo")


def _buscar_en_google(cliente, nombre: str) -> dict | None:
    """Un lote ya creado en Google con ese nombre visible (por si la respuesta de crearlo se perdió)."""
    try:
        datos = cliente.listar_lotes()
    except Exception:  # noqa: BLE001
        return None
    for valor in datos.values() if isinstance(datos, dict) else []:
        for lote in valor if isinstance(valor, list) else []:
            meta = lote.get("metadata") or {}
            if nombre in (meta.get("displayName"), meta.get("display_name"), lote.get("displayName"), lote.get("display_name")):
                return lote
    return None


def enviar(ep: Episodio, cfg: Config, cliente, id_lote: str, aviso=print, dormir=time.sleep) -> dict:
    """Sube las referencias y las peticiones y crea el lote en Google («enviado»). Si algo falla
    antes de crearlo, el lote queda en «error_envio» (no cuesta nada) y las escenas, libres."""
    registro = buscar(ep, id_lote)
    try:
        adjuntos: dict[str, tuple[str, str]] = {}
        for p in registro["peticiones"].values():
            for ref in p["refs"]:
                if ref in adjuntos:
                    continue
                ruta = Path(ref)
                datos = ruta.read_bytes()
                mime = mime_de_bytes(datos) or MIME_POR_EXTENSION.get(ruta.suffix.lower())
                if not mime:
                    raise ErrorFatal(f"Formato de imagen no admitido: {ruta.name} (usa PNG, JPG o WEBP)")
                archivo = _subir(cliente, datos, mime, ruta.name, dormir)
                adjuntos[ref] = (archivo["uri"], archivo.get("mimeType") or mime)
        lineas, primera = [], None
        for id_, p in registro["peticiones"].items():
            peticion = peticion_rest(p["texto"], [adjuntos[r] for r in p["refs"]], p["formato"], p["tamano"], cfg.razonamiento)
            primera = primera or peticion
            lineas.append(json.dumps({"key": id_, "request": peticion}, ensure_ascii=False))
        _revisar_forma(cliente, cfg.modelo, primera, aviso)
        entrada = _subir(cliente, ("\n".join(lineas) + "\n").encode("utf-8"), "application/jsonl", f"{id_lote}.jsonl", dormir)
        if buscar(ep, id_lote).get("cancelando"):
            return _cambiar(ep, id_lote, estado="cancelado", terminado=ahora(), visto=True,
                            fallos={i: SIN_RESULTADO["CANCELLED"] for i in registro["ids"]}, peticiones={})
        _cambiar(ep, id_lote, archivo_entrada=entrada["name"])
        try:
            lote = cliente.crear_lote(cfg.modelo, entrada["name"], id_lote)
        except (TimeoutError, ConnectionError):
            # Crear un lote no es idempotente: antes de dar el error, mira si Google llegó a crearlo.
            lote = _buscar_en_google(cliente, id_lote)
            if lote is None:
                raise
        if not str(lote.get("name") or "").startswith("batches/"):
            raise ErrorImagen(f"Google no ha devuelto el nombre del lote: {str(lote)[:200]}")
        aviso(f"{ep.nombre}: lote enviado a Google ({len(lineas)} imágenes, a mitad de precio)")
        return _cambiar(ep, id_lote, estado="enviado", nombre=lote["name"], enviado=ahora(), comprobado=ahora(),
                        estado_google=estado_de(lote), cuenta=cuenta_de(lote))
    except Exception as exc:  # noqa: BLE001 — el lote no llegó a Google: queda apuntado con el motivo
        aviso(f"{ep.nombre}: no he podido enviar el lote: {exc}")
        return _cambiar(ep, id_lote, estado="error_envio", error=explicar(exc), terminado=ahora(), peticiones={})


def rescatar(ep: Episodio, cliente, id_lote: str, aviso=print) -> dict:
    """Un lote que se quedó «preparando» porque se cerró el programa mientras se enviaba: si
    Google llegó a crearlo, se sigue; si no, queda en «error_envio» (sin coste)."""
    registro = buscar(ep, id_lote)
    if registro.get("estado") != "preparando":
        return registro
    lote = _buscar_en_google(cliente, id_lote) if registro.get("archivo_entrada") else None
    if lote is not None and str(lote.get("name") or "").startswith("batches/"):
        aviso(f"{ep.nombre}: el lote {id_lote} sí llegó a Google; lo sigo")
        return _cambiar(ep, id_lote, estado="enviado", nombre=lote["name"], enviado=registro.get("creado"),
                        comprobado=ahora(), estado_google=estado_de(lote), cuenta=cuenta_de(lote))
    return _cambiar(ep, id_lote, estado="error_envio", terminado=ahora(), peticiones={},
                    error="Se cerró el programa mientras se enviaba el lote. No ha llegado a Google ni se ha cobrado: vuelve a mandarlo.")


def comprobar(ep: Episodio, cfg: Config, cliente, id_lote: str, aviso=print) -> dict:
    """Mira (gratis) cómo va un lote enviado; si ha terminado, recoge las imágenes."""
    registro = buscar(ep, id_lote)
    if registro.get("estado") != "enviado":
        return registro
    lote = cliente.leer_lote(registro["nombre"])
    estado = estado_de(lote)
    registro = _cambiar(ep, id_lote, estado_google=estado, comprobado=ahora(), cuenta=cuenta_de(lote) or registro.get("cuenta"))
    if estado not in TERMINADO_POR_ESTADO:
        return registro
    return recoger(ep, cfg, cliente, registro, lote, aviso)


def _resultados(cliente, lote: dict, temporal: Path):
    """(clave, línea) de cada respuesta: del archivo de resultados o de dentro del lote."""
    def clave(d):
        return str(d.get("key") or _en(d, "metadata", "key") or "")

    nombre = archivo_resultados(lote)
    if nombre:
        cliente.descargar(nombre, temporal)
        with open(temporal, encoding="utf-8") as f:
            for texto in f:
                texto = texto.strip()
                if texto:
                    try:
                        d = json.loads(texto)
                    except ValueError:
                        continue
                    yield clave(d), d
        return
    for d in _en_linea(lote):
        yield clave(d), d


def _segundos_desde(iso: str | None) -> float:
    try:
        return round((datetime.now().astimezone() - datetime.fromisoformat(iso)).total_seconds())
    except (TypeError, ValueError):
        return 0.0


def _guardar_imagen(ep: Episodio, cfg: Config, registro: dict, id_: str, res: Resultado) -> Path:
    p = registro["peticiones"][id_]
    if res.mime == "image/png" and cfg.mime == "image/jpeg":
        res = a_jpeg(res)
    res = replace(res, segundos=_segundos_desde(registro.get("enviado")))
    stem = f"{id_}_v{siguiente_variante(ep.imagenes, id_)}"
    meta = con_nombre(p["meta"], stem)
    meta.update(fecha=ahora(), lote=registro.get("nombre"), lote_id=registro["id"], response_id=res.extra.get("response_id"))
    ruta = guardar(ep.imagenes, stem, res, meta)
    ep.usar(id_, ruta.name)
    return ruta


def recoger(ep: Episodio, cfg: Config, cliente, registro: dict, lote: dict, aviso=print) -> dict:
    """Guarda las imágenes de un lote terminado como versiones nuevas (y las pone en uso).
    Si se corta a medias, la próxima vez sigue donde lo dejó: no repite las ya guardadas."""
    estado = estado_de(lote)
    id_lote = registro["id"]
    guardadas = dict(registro.get("guardadas") or {})
    fallos = dict(registro.get("fallos") or {})
    temporal = ep.carpeta / f".{id_lote}-resultados.jsonl"
    try:
        for clave, linea in _resultados(cliente, lote, temporal):
            if clave not in registro["peticiones"] or clave in guardadas:
                continue
            try:
                res = leer_resultado(linea, registro["peticiones"][clave]["tamano"])
                guardadas[clave] = _guardar_imagen(ep, cfg, registro, clave, res).name
                fallos.pop(clave, None)
                aviso(f"{ep.nombre} {clave}: hecha (por lotes)")
            except ErrorImagen as exc:
                fallos[clave] = str(exc)
                aviso(f"{ep.nombre} {clave}: FALLA (por lotes): {str(exc)[:200]}")
            _cambiar(ep, id_lote, guardadas=guardadas, fallos=fallos)
    finally:
        temporal.unlink(missing_ok=True)
    error = error_de(lote) if estado == "FAILED" else ""
    for id_ in registro.get("ids") or []:
        if id_ not in guardadas and id_ not in fallos:
            fallos[id_] = SIN_RESULTADO[estado] + (f" {error}" if error else "")
    aviso(f"{ep.nombre}: lote {id_lote} recogido: {len(guardadas)} imágenes, {len(fallos)} con error")
    # Los prompts ya están en el .json de cada imagen: no hace falta guardarlos dos veces.
    return _cambiar(ep, id_lote, estado=TERMINADO_POR_ESTADO[estado], terminado=ahora(), guardadas=guardadas,
                    fallos=fallos, error=error or None, peticiones={})


def cancelar(ep: Episodio, cliente, id_lote: str) -> dict:
    """Cancela un lote: Google deja de hacer las que faltan (las ya hechas se recogen y se cobran)."""
    registro = buscar(ep, id_lote)
    if registro.get("estado") == "preparando":
        return _cambiar(ep, id_lote, cancelando=True)  # enviar() lo ve antes de crearlo en Google
    if registro.get("estado") != "enviado":
        raise ValueError("Ese lote ya no está en marcha.")
    cliente.cancelar_lote(registro["nombre"])
    return _cambiar(ep, id_lote, cancelando=True)


def marcar_visto(ep: Episodio, id_lote: str) -> dict:
    if buscar(ep, id_lote).get("estado") in PENDIENTES:
        raise ValueError("Ese lote sigue en marcha.")
    return _cambiar(ep, id_lote, visto=True)
