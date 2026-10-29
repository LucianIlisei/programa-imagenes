"""Llamadas a la API de Gemini (Interactions API), con conexión directa por HTTPS.

Comprobado en la documentación oficial el 21/10/2026:
https://ai.google.dev/gemini-api/docs/image-generation
https://ai.google.dev/gemini-api/docs/interactions

Todo lo que depende de la forma exacta de la API está en este archivo. Si
Google la cambia, normalmente solo hay que tocar aquí.
"""

from __future__ import annotations

import base64
import json
import os
import random
import time
from dataclasses import dataclass, field
from pathlib import Path

MIME_POR_EXTENSION = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
EXTENSION_POR_MIME = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}

# Se activa si la API rechaza el mime_type pedido. Con image/jpeg (el de la documentación) no hace falta;
# el 21/10/2026 la API rechazó image/png en el ordenador del creador.
_OMITIR_MIME = False


class ErrorFatal(Exception):
    """Para toda la tanda: clave mala, modelo inexistente, sin saldo…"""


class ErrorImagen(Exception):
    """Falla esta imagen; la tanda sigue."""


class ErrorPeticion(ErrorImagen):
    def __init__(self, mensaje: str, codigo: int | None = None):
        super().__init__(mensaje)
        self.codigo = codigo


@dataclass
class Resultado:
    datos: bytes
    mime: str
    interaction_id: str | None
    texto: str = ""
    uso: dict | None = None
    intentos: int = 1
    segundos: float = 0.0
    extra: dict = field(default_factory=dict)

    @property
    def extension(self) -> str:
        return EXTENSION_POR_MIME.get(self.mime, ".png")


# --------------------------------------------------------------------------
# Cliente: conexión directa con la API REST de Gemini
# --------------------------------------------------------------------------
# No se usa el SDK de Google (google-genai): su componente compilado
# (pydantic_core) lo bloquea el Control inteligente de aplicaciones de Windows
# en el ordenador del creador. Se envía exactamente lo mismo que el SDK y que
# los ejemplos REST de la documentación oficial:
#   POST https://generativelanguage.googleapis.com/v1beta/interactions
#   cabecera x-goog-api-key, cuerpo JSON {model, input, response_format, ...}
URL_API = "https://generativelanguage.googleapis.com/v1beta"


class ErrorAPI(Exception):
    """Respuesta de error de la API, con su código HTTP en .code."""

    def __init__(self, codigo: int, estado: str = "", mensaje: str = ""):
        super().__init__(f"{codigo} {estado}: {mensaje}".replace("  ", " ").strip(" :"))
        self.code = codigo
        self.estado = estado


class _Interacciones:
    def __init__(self, cliente: "ClienteREST"):
        self._cliente = cliente

    def create(self, **kwargs):
        return self._cliente.crear_interaccion(**kwargs)


class ClienteREST:
    def __init__(self, clave: str, base_url: str = URL_API, tiempo_max_s: int = 300):
        self.clave = clave
        self.base_url = base_url.rstrip("/")
        self.tiempo_max_s = tiempo_max_s
        self.interactions = _Interacciones(self)

    def _http(self, metodo: str, url: str, datos: bytes | None = None, cabeceras: dict | None = None,
              destino: Path | None = None):
        """Una petición HTTPS. Devuelve (cabeceras, cuerpo); con «destino», el cuerpo se va
        escribiendo en ese archivo (las descargas de los lotes pueden ocupar cientos de MB)."""
        import shutil
        import socket
        import urllib.error
        import urllib.request

        from . import VERSION

        peticion = urllib.request.Request(
            url, data=datos, method=metodo,
            headers={"x-goog-api-key": self.clave, "User-Agent": f"21daysin-imagenes/{VERSION}", **(cabeceras or {})},
        )
        try:
            with urllib.request.urlopen(peticion, timeout=self.tiempo_max_s) as respuesta:
                if destino is None:
                    return respuesta.headers, respuesta.read()
                with open(destino, "wb") as f:
                    shutil.copyfileobj(respuesta, f, 1024 * 1024)
                return respuesta.headers, b""
        except urllib.error.HTTPError as exc:
            try:
                error = json.loads(exc.read() or b"{}").get("error") or {}
            except (ValueError, AttributeError):
                error = {}
            raise ErrorAPI(exc.code, error.get("status", ""), error.get("message") or str(exc.reason)) from None
        except (urllib.error.URLError, OSError) as exc:
            motivo = getattr(exc, "reason", exc)
            if isinstance(motivo, (TimeoutError, socket.timeout)) or isinstance(exc, (TimeoutError, socket.timeout)):
                raise TimeoutError(f"La API de Gemini no ha respondido en {self.tiempo_max_s} s") from None
            raise ConnectionError(f"No hay conexión con la API de Gemini: {motivo}") from None

    def _pedir(self, metodo: str, ruta: str, cuerpo: dict | None = None) -> dict:
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        _, texto = self._http(metodo, self.base_url + ruta, datos, {"Content-Type": "application/json"})
        try:
            return json.loads(texto)
        except ValueError:
            raise ErrorImagen("La API ha devuelto una respuesta que no se entiende (no es JSON).") from None

    def crear_interaccion(self, *, model: str, input, response_format: dict | None = None,
                          generation_config: dict | None = None, previous_interaction_id: str | None = None) -> dict:
        cuerpo = {"model": model, "input": input}
        if response_format:
            cuerpo["response_format"] = response_format
        if generation_config:
            cuerpo["generation_config"] = generation_config
        if previous_interaction_id:
            cuerpo["previous_interaction_id"] = previous_interaction_id
        return self._pedir("POST", "/interactions", cuerpo)

    def modelo(self, nombre: str) -> dict:
        """Consulta gratuita: comprueba la clave y que el modelo existe."""
        return self._pedir("GET", f"/models/{nombre}")

    # -- Batch API y Files API (generar por lotes; ver programa/por_lotes.py) ------------
    # Comprobado en https://ai.google.dev/gemini-api/docs/batch-api el 29/10/2026.
    def _raiz(self) -> tuple[str, str]:
        """(«https://generativelanguage.googleapis.com», «v1beta»): las subidas y descargas van por otra ruta."""
        raiz, _, version = self.base_url.rpartition("/")
        return raiz, version

    def subir_archivo(self, datos: bytes, mime: str, nombre: str) -> dict:
        """Sube un archivo a la Files API (gratis; Google lo borra a las 48 h). Devuelve su «file» (name, uri…)."""
        raiz, version = self._raiz()
        cabeceras, _ = self._http(
            "POST", f"{raiz}/upload/{version}/files", json.dumps({"file": {"display_name": nombre}}).encode("utf-8"),
            {"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
             "X-Goog-Upload-Header-Content-Length": str(len(datos)), "X-Goog-Upload-Header-Content-Type": mime,
             "Content-Type": "application/json"},
        )
        destino = cabeceras.get("X-Goog-Upload-URL")
        if not destino:
            raise ErrorImagen("La Files API no ha dicho dónde subir el archivo.")
        _, cuerpo = self._http("POST", destino, datos, {"Content-Length": str(len(datos)), "X-Goog-Upload-Offset": "0",
                                                        "X-Goog-Upload-Command": "upload, finalize"})
        try:
            return json.loads(cuerpo).get("file") or {}
        except ValueError:
            raise ErrorImagen("La Files API ha devuelto una respuesta que no se entiende.") from None

    def archivo(self, nombre: str) -> dict:
        """Datos de un archivo subido («files/abc»): su estado (PROCESSING, ACTIVE…)."""
        return self._pedir("GET", f"/{nombre}")

    def contar_tokens(self, modelo: str, peticion: dict) -> dict:
        """Gratis. Sirve para que Google revise la forma de una petición antes de mandar el lote."""
        return self._pedir("POST", f"/models/{modelo}:countTokens",
                           {"generateContentRequest": {"model": f"models/{modelo}", **peticion}})

    def crear_lote(self, modelo: str, archivo: str, nombre: str) -> dict:
        """Crea el lote con las peticiones del archivo JSONL ya subido. Ojo: no es idempotente."""
        return self._pedir("POST", f"/models/{modelo}:batchGenerateContent",
                           {"batch": {"display_name": nombre, "input_config": {"file_name": archivo}}})

    def leer_lote(self, nombre: str) -> dict:
        """Gratis: cómo va un lote («batches/abc»)."""
        return self._pedir("GET", f"/{nombre}")

    def listar_lotes(self) -> dict:
        return self._pedir("GET", "/batches?pageSize=50")

    def cancelar_lote(self, nombre: str) -> dict:
        return self._pedir("POST", f"/{nombre}:cancel", {})

    def descargar(self, nombre: str, destino: Path) -> Path:
        """Descarga un archivo de resultados («files/abc») a «destino»."""
        raiz, version = self._raiz()
        self._http("GET", f"{raiz}/download/{version}/{nombre}:download?alt=media", destino=destino)
        return destino


def comprobar_sdk() -> str:
    """Se conserva el nombre por compatibilidad: ya no hace falta el SDK."""
    return "no hace falta (conexión directa con la API)"


def crear_cliente(tiempo_max_s: int = 300, base_url: str = URL_API) -> ClienteREST:
    clave = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not clave:
        raise ErrorFatal("Falta la clave de la API de Gemini: ponla en la página Ajustes.")
    return ClienteREST(clave, base_url=base_url, tiempo_max_s=tiempo_max_s)


# --------------------------------------------------------------------------
# Partes de la entrada
# --------------------------------------------------------------------------
def mime_de_bytes(datos: bytes) -> str | None:
    """Formato real del archivo, mirando su contenido (no la extensión)."""
    if datos[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if datos[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return "image/webp"
    return None


def parte_imagen(ruta: Path) -> dict:
    datos = ruta.read_bytes()
    # Un PNG guardado con extensión .jpg (pasa al descargar de algunas webs) se manda como PNG.
    mime = mime_de_bytes(datos) or MIME_POR_EXTENSION.get(ruta.suffix.lower())
    if not mime:
        raise ErrorFatal(f"Formato de imagen no admitido: {ruta.name} (usa PNG, JPG o WEBP)")
    return {"type": "image", "data": base64.b64encode(datos).decode("utf-8"), "mime_type": mime}


def parte_texto(texto: str) -> dict:
    return {"type": "text", "text": texto}


# --------------------------------------------------------------------------
# Respuesta
# --------------------------------------------------------------------------
def _get(obj, clave):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(clave)
    return getattr(obj, clave, None)


def _a_bytes(datos) -> bytes:
    if isinstance(datos, (bytes, bytearray)):
        datos = bytes(datos)
        if datos[:8] == b"\x89PNG\r\n\x1a\n" or datos[:3] == b"\xff\xd8\xff" or datos[:4] == b"RIFF":
            return datos
        return base64.b64decode(datos)
    return base64.b64decode(datos)


def _a_json(obj):
    if obj is None:
        return None
    volcado = getattr(obj, "model_dump", None)
    if callable(volcado):
        try:
            return json.loads(json.dumps(volcado(exclude_none=True), default=str))
        except Exception:  # noqa: BLE001
            pass
    for metodo in ("to_dict", "dict"):
        f = getattr(obj, metodo, None)
        if callable(f):
            try:
                return json.loads(json.dumps(f(), default=str))
            except Exception:  # noqa: BLE001
                pass
    try:
        return json.loads(json.dumps(obj, default=lambda o: getattr(o, "__dict__", str(o))))
    except Exception:
        return str(obj)


def _bloques_de_salida(interaccion) -> list:
    """Bloques generados por el modelo: pasos «model_output» (o «outputs» de la versión beta)."""
    bloques = []
    for paso in _get(interaccion, "steps") or []:
        if _get(paso, "type") == "model_output":
            bloques.extend(_get(paso, "content") or [])
    if not bloques:
        bloques = list(_get(interaccion, "outputs") or [])
    return bloques


def texto_de(interaccion) -> str:
    texto = _get(interaccion, "output_text")
    if texto:
        return texto
    return " ".join(_get(b, "text") or "" for b in _bloques_de_salida(interaccion) if _get(b, "type") == "text").strip()


def extraer_imagen(interaccion) -> tuple[bytes, str]:
    imagen = _get(interaccion, "output_image")
    if imagen is not None and _get(imagen, "data"):
        return _a_bytes(_get(imagen, "data")), _get(imagen, "mime_type") or "image/png"
    ultima = None
    for bloque in _bloques_de_salida(interaccion):
        if _get(bloque, "type") == "image" and _get(bloque, "data"):
            ultima = bloque
    if ultima is not None:
        return _a_bytes(_get(ultima, "data")), _get(ultima, "mime_type") or "image/png"
    texto = texto_de(interaccion)
    raise ErrorImagen("El modelo no ha devuelto imagen." + (f" Dice: {texto[:300]}" if texto else ""))


# --------------------------------------------------------------------------
# Errores y reintentos
# --------------------------------------------------------------------------
def _codigo(exc) -> int | None:
    for nombre in ("code", "status_code", "status"):
        valor = getattr(exc, nombre, None)
        if isinstance(valor, int):
            return valor
        if isinstance(valor, str) and valor.isdigit():
            return int(valor)
    respuesta = getattr(exc, "response", None)
    valor = getattr(respuesta, "status_code", None)
    return valor if isinstance(valor, int) else None


def clasificar(exc: Exception) -> str:
    if isinstance(exc, ErrorImagen) and not isinstance(exc, ErrorPeticion):
        return "sin_imagen"
    codigo = _codigo(exc)
    texto = str(exc)
    nombre = type(exc).__name__.lower()
    if codigo is None and (isinstance(exc, (TypeError, ValueError)) or "validationerror" in nombre):
        return "programa"
    if codigo in (401, 403) or "API_KEY_INVALID" in texto or "PERMISSION_DENIED" in texto:
        return "clave"
    if codigo == 429 or "RESOURCE_EXHAUSTED" in texto:
        return "ritmo"
    if codigo in (500, 502, 503, 504) or "UNAVAILABLE" in texto or "INTERNAL" in texto:
        return "servidor"
    if codigo == 404 or "NOT_FOUND" in texto:
        return "no_encontrado"
    if codigo == 400 or "INVALID_ARGUMENT" in texto or "FAILED_PRECONDITION" in texto:
        return "peticion"
    if isinstance(exc, (TimeoutError, ConnectionError)) or any(
        p in nombre for p in ("timeout", "connect", "protocol", "network", "readerror")
    ):
        return "red"
    return "desconocido"


def esperas(intentos: int, base: float = 6.0, maximo: float = 120.0):
    for i in range(intentos - 1):
        yield min(maximo, base * (2.5**i)) * random.uniform(0.85, 1.15)


def llamar(
    cliente,
    *,
    modelo: str,
    entrada: list[dict] | str,
    formato_respuesta: dict,
    razonamiento: str = "",
    previo: str | None = None,
    intentos: int = 5,
    dormir=time.sleep,
    aviso=print,
) -> Resultado:
    """Una imagen, con reintentos ante límites de ritmo y fallos del servidor."""
    global _OMITIR_MIME
    formato = dict(formato_respuesta)
    if _OMITIR_MIME:
        formato.pop("mime_type", None)
    kwargs = {"model": modelo, "input": entrada, "response_format": formato}
    if razonamiento:
        kwargs["generation_config"] = {"thinking_level": razonamiento}
    if previo:
        kwargs["previous_interaction_id"] = previo

    pausas = list(esperas(intentos))
    sin_imagen = 0
    inicio = time.monotonic()
    intento = 0
    while intento < intentos:
        intento += 1
        try:
            interaccion = cliente.interactions.create(**kwargs)
            datos, mime = extraer_imagen(interaccion)
            return Resultado(
                datos=datos,
                mime=mime,
                interaction_id=_get(interaccion, "id"),
                texto=texto_de(interaccion),
                uso=_a_json(_get(interaccion, "usage")),
                intentos=intento,
                segundos=round(time.monotonic() - inicio, 1),
            )
        except Exception as exc:  # noqa: BLE001 — clasificamos todo
            tipo = clasificar(exc)
            texto_error = str(exc)
            if tipo == "ritmo" and ("limit: 0" in texto_error or "free tier" in texto_error.lower()):
                raise ErrorFatal(
                    "Tu clave está en el nivel gratuito de Gemini, que no permite generar imágenes (cuota 0). "
                    "Activa la facturación del proyecto en Google AI Studio (página Proyectos → «Set up billing») "
                    "y vuelve a probar. No se ha cobrado nada."
                ) from exc
            if tipo == "clave":
                raise ErrorFatal(
                    "La API rechaza la clave (401/403). Revisa GEMINI_API_KEY en .env y que la clave "
                    f"tenga la API de Gemini activada.\n  Detalle: {exc}"
                ) from exc
            if tipo == "programa":
                raise ErrorFatal(
                    "La petición o la respuesta de la API no tienen la forma esperada: puede que Google haya "
                    "cambiado la API y haya que revisar programa/gemini.py.\n"
                    f"  Detalle: {type(exc).__name__}: {exc}"
                ) from exc
            if tipo == "no_encontrado" and not previo:
                raise ErrorFatal(
                    f"La API no encuentra el modelo «{modelo}» (404). Revisa el nombre en config.toml "
                    f"y en https://ai.google.dev/gemini-api/docs/image-generation\n  Detalle: {exc}"
                ) from exc
            if tipo == "peticion" and "mime" in str(exc).lower() and "mime_type" in formato:
                # La API no acepta el formato pedido (p. ej. PNG): se pide sin mime_type
                # y se guarda lo que devuelva. Se recuerda para el resto de la tanda.
                _OMITIR_MIME = True
                formato.pop("mime_type")
                aviso(f"    aviso: la API no acepta {formato_respuesta.get('mime_type')}; sigo con su formato por defecto")
                intento -= 1
                continue
            if tipo in ("no_encontrado", "peticion"):
                raise ErrorPeticion(f"Petición rechazada: {exc}", _codigo(exc)) from exc
            if tipo == "sin_imagen":
                sin_imagen += 1
                if sin_imagen >= 2:
                    raise
            if intento >= intentos:
                if tipo == "ritmo":
                    raise ErrorFatal(
                        "La API sigue diciendo que se ha superado el límite (429) tras varios intentos. "
                        "Puede ser el cupo del día o que la clave no tenga la facturación activada "
                        "(Nano Banana no tiene nivel gratuito). Espera un rato o baja «paralelo».\n"
                        f"  Detalle: {exc}"
                    ) from exc
                raise ErrorImagen(f"Falló tras {intentos} intentos: {exc}") from exc
            pausa = pausas[intento - 1]
            aviso(f"    aviso: {tipo} ({str(exc)[:120]}); reintento en {pausa:.0f} s")
            dormir(pausa)
    raise ErrorImagen("Sin resultado")  # pragma: no cover
