"""Comprueba, sin generar nada, que el ComfyUI abierto puede usar Qwen-Image-Edit-2511 (0.13): que tiene todos los
nodos del flujo (comfy.flujo_qwen), que cada nodo recibe lo que pide y que encuentra los archivos de los modelos.
Desde la 0.13.1 mira también el juez (Qwen3-VL: sin él no se puede generar) y FLUX.2 klein (para comparar).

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

from programa.comfy import MODELOS_IMAGEN, MODELOS_JUEZ, MODELOS_QWEN, flujo_imagen, flujo_juez, flujo_qwen  # noqa: E402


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
            if spec is None and "." in nombre:
                # entradas que crecen («images.image1» del juez): vale si existe el grupo («images»)
                grupo = req.get(nombre.split(".", 1)[0]) or opc.get(nombre.split(".", 1)[0])
                if grupo is not None and str(grupo[0]).startswith("COMFY_"):
                    continue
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
    flujos = [  # (nombre, flujo, archivos, ¿hace falta?)
        ("Qwen-Image-Edit", flujo_qwen("prueba", ["personaje.png", "pose.png"], 1, 1344, 768, "imagenes-lucian/prueba"),
         [MODELOS_QWEN[k] for k in ("unet", "clip", "vae", "lora")], True),
        ("Qwen rápido (acelerador de 4 pasos)",
         flujo_qwen("prueba", ["personaje.png", "pose.png"], 1, 1344, 768, "imagenes-lucian/prueba", pasos=4),
         [MODELOS_QWEN["lora_4"]], False),
        ("El juez (Qwen3-VL)", flujo_juez("imagen.png", "¿qué ves?"), [MODELOS_JUEZ["clip"]], True),
        ("FLUX.2 klein (para comparar)", flujo_imagen("prueba", ["personaje.png"], 1, 1344, 768, "imagenes-lucian/prueba"),
         [MODELOS_IMAGEN[k] for k in ("unet", "clip", "vae")], False),
    ]
    mal = False
    for nombre, flujo, archivos, necesario in flujos:
        fallos = problemas(flujo, info)
        if fallos:
            mal = mal or necesario
            print(f"{nombre}: NO está listo{'' if necesario else ' (no hace falta para generar con Qwen de 8 pasos)'}:")
            for f in fallos:
                print("   -", f)
        else:
            print(f"{nombre}: listo ({len(flujo)} nodos bien; {', '.join(archivos)}).")
    print()
    print("Falta algo: mira lo de arriba." if mal else f"Todo listo para generar con Qwen en {url}.")
    return 1 if mal else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
