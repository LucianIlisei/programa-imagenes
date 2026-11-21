"""Comprueba, sin generar nada, que el ComfyUI abierto puede usar Qwen-Image-Edit-2511 (0.13): que tiene todos los
nodos del flujo (comfy.flujo_qwen), que cada nodo recibe lo que pide y que encuentra los archivos de los modelos.

Uso (con ComfyUI abierto): .venv\\Scripts\\python herramientas\\comprobar_qwen.py [http://127.0.0.1:8188]
Sirve también para la gráfica alquilada: pásale su dirección de ComfyUI.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from programa.comfy import MODELOS_QWEN, flujo_qwen  # noqa: E402


def problemas(flujo: dict, info: dict) -> list[str]:
    """Lo que falla del flujo según /object_info de ComfyUI (vacío si está todo bien)."""
    salida = []
    for id_, nodo in flujo.items():
        tipo = nodo["class_type"]
        if tipo not in info:
            salida.append(f"falta el nodo {tipo} (nodo {id_})")
            continue
        req = info[tipo]["input"].get("required", {})
        opc = info[tipo]["input"].get("optional", {})
        for nombre, spec in req.items():
            if nombre not in nodo["inputs"]:
                salida.append(f"{tipo} (nodo {id_}): falta «{nombre}»")
        for nombre, valor in nodo["inputs"].items():
            spec = req.get(nombre) or opc.get(nombre)
            if spec is None:
                salida.append(f"{tipo} (nodo {id_}): «{nombre}» no existe en este ComfyUI")
                continue
            opciones = spec[0]
            if isinstance(opciones, list) and not isinstance(valor, list) and tipo != "LoadImage" and valor not in opciones:
                salida.append(f"{tipo} (nodo {id_}): «{valor}» no está entre las opciones de «{nombre}»"
                              + (" (¿falta descargar el archivo?)" if nombre.endswith("_name") else ""))
            elif isinstance(opciones, str) and opciones == "COMBO" and not isinstance(valor, list):
                lista = (spec[1] or {}).get("options") or []
                if lista and valor not in lista:
                    salida.append(f"{tipo} (nodo {id_}): «{valor}» no está entre las opciones de «{nombre}»")
    return salida


def main(argv: list[str]) -> int:
    url = (argv[0] if argv else "http://127.0.0.1:8188").rstrip("/")
    try:
        with urllib.request.urlopen(f"{url}/object_info", timeout=60) as r:
            info = json.loads(r.read())
    except Exception as exc:  # noqa: BLE001
        print(f"No puedo hablar con ComfyUI en {url}: {exc}")
        return 1
    flujo = flujo_qwen("prueba", ["personaje.png", "pose.png"], 1, 1344, 768, "imagenes-lucian/prueba")
    fallos = problemas(flujo, info)
    if fallos:
        print("Qwen-Image-Edit NO está listo:")
        for f in fallos:
            print(" -", f)
        return 1
    print(f"Qwen-Image-Edit está listo en {url}: {len(flujo)} nodos bien y los archivos {', '.join(MODELOS_QWEN[k] for k in ('unet', 'clip', 'vae', 'lora'))}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
