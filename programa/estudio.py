"""Estudio: crear y editar imágenes con libertad, como en Higgsfield.

Es común a toda la web y no se aplican las reglas de ningún episodio (salvo que se pida
el bloque STYLE de uno): el prompt se envía tal cual, con las imágenes que adjuntes. Sirve
para hacer referencias, piezas sueltas o arreglar una imagen. Las referencias se guardan
en el episodio que elijas (`cfg` de guardar_como y destinos es el de ese episodio).

    estudio/
      entradas/            imágenes que subes (o pegas) para adjuntar
      S-20261021-213000_v1.jpg + .json   resultados
"""

from __future__ import annotations

import base64
import binascii
import io
import shutil
import time
from datetime import datetime
from pathlib import Path

from .archivos import EXTENSIONES_IMAGEN, ahora, escribir_json, escribir_seguro, leer_json, registro_de
from .config import Config
from .gemini import ErrorPeticion, llamar, mime_de_bytes, parte_imagen, parte_texto
from .precios import precio_imagen
from .prompts import cargar

FORMATOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")
TAMANOS = ("1K", "2K", "4K")
MAX_SUBIDA = 25 * 1024 * 1024
MAX_ADJUNTOS = 14
EXT_POR_MIME = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
DESTINOS = {
    "gus_maestra": ("refs/gus-master.jpg", "Imagen maestra de Gus"),
    "gus_hoja": ("refs/gus-turnaround.jpg", "Hoja de vistas de Gus"),
    "fernando": ("refs/fernando.png", "Referencia de Fernando"),
}
TEXTO_EDITAR = "Edit the first attached image."
TEXTO_MANTENER = "Keep everything else exactly the same."


def destinos(cfg: Config) -> dict[str, str]:
    """Dónde se puede guardar una imagen como referencia del programa: clave -> nombre."""
    salida = {k: v[1] for k, v in DESTINOS.items()}
    try:
        for el in cargar(cfg.ruta_bloques).elementos:
            salida[f"elemento:{el.id}"] = f"{el.nombre} (elemento fijo)"
    except Exception:  # noqa: BLE001 — si los bloques fallan, la página Estilo ya lo dice
        pass
    salida["estilo"] = "Referencia de estilo"
    return salida


def carpeta_entradas(cfg: Config) -> Path:
    return cfg.carpeta_estudio / "entradas"


def _limpio(nombre: str) -> str:
    stem = Path(nombre or "imagen").stem
    stem = "".join(c if c.isalnum() or c in "-_" else "-" for c in stem).strip("-_")
    return (stem or "imagen")[:40]


# --------------------------------------------------------------------------
def subir(cfg: Config, nombre: str, datos_b64: str) -> Path:
    """Guarda una imagen subida desde la web en estudio/entradas/."""
    datos, mime = leer_subida(datos_b64)
    destino = carpeta_entradas(cfg) / f"{_limpio(nombre)}-{datetime.now():%Y%m%d-%H%M%S}{EXT_POR_MIME[mime]}"
    n = 1
    while destino.exists():
        n += 1
        destino = destino.with_name(f"{destino.stem}-{n}{destino.suffix}")
    escribir_seguro(destino, datos)
    return destino


def leer_subida(datos_b64: str) -> tuple[bytes, str]:
    """Imagen que llega de la web (base64 o data:…): comprobada, y en PNG si no es PNG, JPG ni WebP."""
    if "," in datos_b64[:100] and datos_b64.lstrip().startswith("data:"):
        datos_b64 = datos_b64.split(",", 1)[1]
    try:
        datos = base64.b64decode(datos_b64, validate=False)
    except (binascii.Error, ValueError):
        raise ValueError("La imagen no ha llegado bien.")
    if not datos:
        raise ValueError("La imagen está vacía.")
    if len(datos) > MAX_SUBIDA:
        raise ValueError(f"La imagen pesa más de {MAX_SUBIDA // (1024 * 1024)} MB.")
    from PIL import Image

    try:
        with Image.open(io.BytesIO(datos)) as im:
            im.verify()
    except Exception:  # noqa: BLE001
        raise ValueError("Ese archivo no es una imagen que se pueda leer.")
    mime = mime_de_bytes(datos)
    if mime is None:  # otros formatos (GIF, BMP, TIFF…): se pasan a PNG
        with Image.open(io.BytesIO(datos)) as im:
            buffer = io.BytesIO()
            im.convert("RGBA").save(buffer, format="PNG")
        datos, mime = buffer.getvalue(), "image/png"
    return datos, mime


def texto_a_enviar(cfg: Config, prompt: str, editar: bool, mantener: bool, estilo_canal: bool,
                   hay_adjuntos: bool, siguiendo: bool, ruta_estilo: Path | None = None) -> str:
    """`ruta_estilo`: los bloques del episodio cuyo STYLE se añade (si `estilo_canal`)."""
    partes = []
    if editar and hay_adjuntos and not siguiendo:
        partes.append(TEXTO_EDITAR)
    partes.append(" ".join((prompt or "").split()))
    if estilo_canal:
        partes.append(cargar(ruta_estilo or cfg.ruta_bloques).bloques["style"])
    if mantener and (editar or siguiendo):
        partes.append(TEXTO_MANTENER)
    return "\n\n".join(p for p in partes if p)


def formato_respuesta(cfg: Config, formato: str, tamano: str) -> dict:
    datos = {"type": "image", "mime_type": cfg.mime, "image_size": tamano}
    if formato != "auto":
        datos["aspect_ratio"] = formato
    return datos


def generar(
    cfg: Config, cliente, *, prompt: str, adjuntos: list[tuple[str, Path]], formato: str = "16:9",
    tamano: str = "1K", editar: bool = False, mantener: bool = True, estilo_canal: bool = False,
    siguiendo: Path | None = None, aviso=print, dormir=time.sleep, ruta_estilo: Path | None = None,
    estilo_de: str = "",
) -> Path:
    """Una imagen libre. `adjuntos` = [(grupo, ruta)]; `siguiendo` = resultado anterior para seguir editándolo.
    `ruta_estilo` y `estilo_de`: los bloques y el nombre del episodio cuyo STYLE se añade."""
    if not (prompt or "").strip():
        raise ValueError("Escribe qué quieres (mejor en inglés).")
    if formato not in FORMATOS and formato != "auto":
        raise ValueError(f"Formato «{formato}» no válido.")
    if tamano not in TAMANOS:
        raise ValueError("Resolución no válida.")
    if len(adjuntos) > MAX_ADJUNTOS:
        raise ValueError(f"Como mucho {MAX_ADJUNTOS} imágenes adjuntas.")
    texto = texto_a_enviar(cfg, prompt, editar, mantener, estilo_canal, bool(adjuntos), siguiendo is not None, ruta_estilo)
    comunes = dict(modelo=cfg.modelo, formato_respuesta=formato_respuesta(cfg, formato, tamano),
                   razonamiento=cfg.razonamiento, intentos=cfg.reintentos, dormir=dormir, aviso=aviso)
    metodo = "nueva"
    enviados = [(g, r) for g, r in adjuntos]
    res = None
    if siguiendo is not None:
        previo = leer_json(registro_de(siguiendo)).get("interaction_id")
        if previo and not adjuntos:
            try:
                res = llamar(cliente, entrada=texto, previo=previo, **comunes)
                metodo = "misma_conversacion"
            except ErrorPeticion as exc:
                aviso(f"    la conversación de {siguiendo.name} ya no está ({exc.codigo}); edito adjuntando la imagen")
        if res is None:
            enviados = [("estudio", siguiendo)] + enviados
            if not texto.startswith(TEXTO_EDITAR):
                texto = f"{TEXTO_EDITAR}\n\n{texto}"
            metodo = "imagen_adjunta"
    if res is None:
        entrada = [parte_imagen(r) for _, r in enviados] + [parte_texto(texto)]
        res = llamar(cliente, entrada=entrada, **comunes)

    carpeta = cfg.carpeta_estudio
    base = f"S-{datetime.now():%Y%m%d-%H%M%S}"
    stem, n = f"{base}_v1", 1
    while any((carpeta / f"{stem}{ext}").exists() for ext in EXTENSIONES_IMAGEN):
        n += 1
        stem = f"{base}{chr(96 + n)}_v1"
    ruta = carpeta / f"{stem}{res.extension}"
    escribir_seguro(ruta, res.datos)
    escribir_json(registro_de(ruta), {
        "tipo": "estudio", "fecha": ahora(), "prompt": prompt.strip(), "texto_enviado": texto,
        "adjuntos": [{"grupo": g, "archivo": r.name} for g, r in enviados],
        "formato": formato, "tamano": tamano, "editar": editar, "mantener": mantener, "estilo_canal": estilo_canal,
        "estilo_de": estilo_de if estilo_canal else "",
        "siguiendo": siguiendo.name if siguiendo else None, "metodo": metodo,
        "modelo": cfg.modelo, "formato_respuesta": comunes["formato_respuesta"],
        "coste_estimado_usd": precio_imagen(cfg.modelo, tamano),
        "archivo": ruta.name, "interaction_id": res.interaction_id, "texto_modelo": res.texto,
        "uso": res.uso, "intentos": res.intentos, "segundos": res.segundos,
    })
    return ruta


def listar(cfg: Config, limite: int = 60) -> tuple[list[dict], list[dict]]:
    def imagenes(carpeta: Path):
        if not carpeta.exists():
            return []
        return sorted((p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONES_IMAGEN
                       and not p.stem.endswith("_sinfondo")), key=lambda p: p.stat().st_mtime, reverse=True)

    resultados = []
    for p in imagenes(cfg.carpeta_estudio)[:limite]:
        meta = leer_json(registro_de(p))
        resultados.append({
            "archivo": p.name, "fecha": meta.get("fecha", ""), "prompt": meta.get("prompt", ""),
            "texto_enviado": meta.get("texto_enviado", ""), "adjuntos": meta.get("adjuntos", []),
            "formato": meta.get("formato", ""), "tamano": meta.get("tamano", ""), "editar": meta.get("editar", False),
            "siguiendo": meta.get("siguiendo"), "metodo": meta.get("metodo", ""), "modelo": meta.get("modelo", ""),
            "segundos": meta.get("segundos"), "texto_modelo": meta.get("texto_modelo", ""),
        })
    entradas = [{"archivo": p.name, "fecha": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")}
                for p in imagenes(carpeta_entradas(cfg))[:40]]
    return resultados, entradas


def guardar_como(cfg: Config, origen: Path, destino: str) -> Path:
    """Copia una imagen como referencia de un episodio (`cfg` es el de ese episodio).
    La anterior se guarda en su refs/anteriores/."""
    datos = origen.read_bytes()
    mime = mime_de_bytes(datos)
    if mime is None:
        raise ValueError("Esa imagen no es PNG, JPG ni WEBP.")
    ext = EXT_POR_MIME[mime]
    if destino == "estilo":
        carpeta = cfg.carpeta_estilo
        carpeta.mkdir(parents=True, exist_ok=True)
        final = carpeta / f"estudio-{origen.stem}{ext}"
        escribir_seguro(final, datos)
        return final
    if destino.startswith("elemento:"):
        id_ = destino.split(":", 1)[1]
        if cargar(cfg.ruta_bloques).elemento(id_) is None:
            raise ValueError("Ese elemento fijo no existe.")
        configurada = cfg.carpeta_elementos / f"{id_}.png"
        anteriores = cfg.gus_maestra.parent / "anteriores"
    elif destino in DESTINOS:
        defecto, _ = DESTINOS[destino]
        configurada = cfg.ruta(destino, defecto)
        anteriores = configurada.parent / "anteriores"
    else:
        raise ValueError("Destino no válido.")
    sello = datetime.now().strftime("%Y%m%d-%H%M%S")
    for vieja in [configurada.with_suffix(e) for e in (".png", ".jpg", ".jpeg", ".webp")]:
        if vieja.exists():
            anteriores.mkdir(parents=True, exist_ok=True)
            shutil.move(str(vieja), str(anteriores / f"{vieja.stem}-{sello}{vieja.suffix}"))
    final = configurada.with_suffix(ext)
    escribir_seguro(final, datos)
    return final
