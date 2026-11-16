"""Lo que ComfyUI guarda dentro de cada PNG: el flujo con el que se hizo (chunk tEXt «prompt»).

El flujo es un JSON por nodos ({"4": {"class_type": "CLIPTextEncode", "inputs": {...}}, ...}).
De ahí salen el prompt (CLIPTextEncode.inputs.text), la semilla (RandomNoise.inputs.noise_seed)
y las imágenes adjuntas (LoadImage.inputs.image).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image


def _orden(clave: str):
    """Los nodos por número («4» antes que «20»), y los que no son números al final."""
    return (0, int(clave), "") if clave.isdigit() else (1, 0, clave)


def flujo_de(im: Image.Image) -> dict:
    """El flujo guardado en la imagen, o {} si no lo tiene o está roto."""
    try:
        flujo = json.loads(im.info.get("prompt") or "{}")
    except (TypeError, ValueError):
        return {}
    return flujo if isinstance(flujo, dict) else {}


def leer_metadatos(ruta: str | Path) -> dict:
    """Prompt, semilla, referencias y tamaño de un PNG de ComfyUI.

    Si hay varios CLIPTextEncode (positivo y negativo), el prompt es el primero por número de nodo,
    que en nuestros flujos es el positivo. Las referencias van en el orden de los nodos.
    """
    ruta = Path(ruta)
    with Image.open(ruta) as im:
        flujo = flujo_de(im)
        ancho, alto = im.size
    prompt = semilla = None
    referencias: list[str] = []
    for clave in sorted(flujo, key=_orden):
        nodo = flujo[clave]
        if not isinstance(nodo, dict):
            continue
        tipo, ent = nodo.get("class_type"), nodo.get("inputs") or {}
        if tipo == "CLIPTextEncode" and prompt is None and isinstance(ent.get("text"), str):
            prompt = ent["text"]
        elif tipo == "RandomNoise" and semilla is None:
            semilla = ent.get("noise_seed")
        elif tipo == "LoadImage" and isinstance(ent.get("image"), str):
            referencias.append(ent["image"])
    return {
        "archivo": ruta.name, "prompt": prompt, "semilla": semilla, "referencias": referencias,
        "ancho": ancho, "alto": alto, "con_flujo": bool(flujo),
    }
