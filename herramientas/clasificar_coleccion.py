"""Clasificar una colección de imágenes del canal con el juez visual (Qwen3-VL en ComfyUI, gratis).

De cada imagen apunta qué muestra (ejercicio, pose, escena u objeto), qué ejercicio es, la vista, la fase, el
material, el músculo en rojo y los fallos de dibujo que ve, y decide: buena, revisar o mala. Los resultados van
a coleccion/<colección>/juez.jsonl, una línea por imagen: si se corta, al volver a lanzarlo sigue por donde iba.
Las imágenes originales no se tocan.

Uso (con ComfyUI abierto):
  .venv\\Scripts\\python herramientas\\clasificar_coleccion.py coleccion\\bg_coleccion_1131 --muestra 40
  .venv\\Scripts\\python herramientas\\clasificar_coleccion.py coleccion\\bg_coleccion_1131
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import sys
import time
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from programa.comfy import ClienteComfy  # noqa: E402
from programa.config import cargar_config  # noqa: E402
from programa.juez import visual  # noqa: E402

PROBLEMAS = ("extra_limb", "missing_limb", "extra_fingers", "deformed_hands", "hand_not_holding_equipment",
             "equipment_merged_or_broken", "two_items_in_one_hand", "floating_equipment", "wrong_anatomy",
             "text_or_letters", "cut_off", "different_style")

PERSONAJE = ("a blue faceless very muscular humanoid with glowing white slit eyes, no mouth, no nose, shirtless, "
             "dark gray drawstring shorts, barefoot")


def pregunta(nombre: str) -> str:
    return (
        "You are a strict quality inspector and an exercise expert. Look at this flat 2D illustration from a fitness "
        f"YouTube channel. Its main character is {PERSONAJE}. The file was called \"{nombre}\" (the name may hint at "
        "the exercise, but trust the image). Answer with a single JSON object, no other text:\n{\n"
        ' "kind": "exercise" | "pose" | "scene" | "object" | "other"   (exercise = the character performs a gym or '
        "bodyweight exercise or stretch; pose = a gesture or standing without exercising: pointing, thinking, waving, "
        "flexing; scene = a daily-life activity: phone, eating, sleeping; object = no character, only things),\n"
        ' "exercise": common English name of the exercise (e.g. "dumbbell lateral raise", "barbell back squat", '
        '"pull-up", "forearm plank"), or "",\n'
        ' "phase": "start" | "end" | "middle" | "static" | "",\n'
        ' "view": "front" | "side" | "back" | "three_quarter" | "",\n'
        ' "equipment": list of the equipment used (e.g. "dumbbell", "barbell", "pull-up bar", "bench", '
        '"cable machine", "kettlebell", "resistance band", "chair"), or [],\n'
        ' "red_muscle": the body area painted red (e.g. "shoulders", "biceps", "upper back", "front of the thighs"), '
        'or "",\n'
        ' "characters": number of characters,\n'
        ' "same_character": true | false   (is the main character the one described above?),\n'
        ' "variant": "standard" | "fat" | "skinny" | "wearing_shirt" | "different_color" | "other" | ""   (how the '
        'main character looks compared with the description),\n'
        ' "framing": "full_body" | "upper_body" | "close_up" | "",\n'
        ' "background": "plain_light" | "dark" | "detailed",\n'
        ' "problems": list of the drawing mistakes you can SEE, only from: ' + ", ".join(f'"{p}"' for p in PROBLEMAS)
        + ", or [],\n"
        ' "description": what the image shows, at most 12 words\n}'
    )


def veredicto(r: dict | None) -> tuple[str, list[str]]:
    """Para qué sirve como referencia de un ejercicio: «referencia» (el personaje de siempre, entero, haciendo un
    ejercicio, fondo claro), «variante» (otro cuerpo, camiseta, otro color, fondo oscuro, recortado), «otra» (pose,
    escena u objeto) o «revisar» (el juez no ha contestado). Los fallos de dibujo que dice ver van aparte, como
    avisos: con las 40 de prueba (19/11/2026) marcaba «wrong_anatomy» en muchas que están bien, así que no deciden."""
    if not r:
        return "revisar", ["el juez no ha contestado bien"]
    motivos = []
    tipo = str(r.get("kind") or "")
    if tipo != "exercise":
        return "otra", [tipo or "sin tipo"]
    variante = str(r.get("variant") or "standard")
    if r.get("same_character") is False and variante == "standard":
        variante = "other"
    if variante not in ("standard", ""):
        motivos.append(variante)
    if str(r.get("framing") or "full_body") != "full_body":
        motivos.append(str(r.get("framing")))
    if str(r.get("background") or "plain_light") != "plain_light":
        motivos.append("fondo " + str(r.get("background")))
    try:
        if int(r.get("characters") or 1) > 1:
            motivos.append(f"{r.get('characters')} personajes")
    except (TypeError, ValueError):
        pass
    return ("variante", motivos) if motivos else ("referencia", [])


def para_el_juez(ruta: Path, lado: int = 1024) -> bytes:
    with Image.open(ruta) as im:
        im = im.convert("RGB")
        im.thumbnail((lado, lado), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, "PNG")
        return b.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("coleccion", type=Path)
    ap.add_argument("--muestra", type=int, default=0, help="solo N imágenes al azar (para probar)")
    ap.add_argument("--tanda", type=int, default=12, help="cuántas se encolan a la vez")
    a = ap.parse_args()
    carpeta = a.coleccion if a.coleccion.is_absolute() else RAIZ / a.coleccion
    imagenes = sorted(p for p in (carpeta / "imagenes").iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    salida = carpeta / ("juez-muestra.jsonl" if a.muestra else "juez.jsonl")
    hechas = set()
    if salida.exists():
        for linea in salida.read_text(encoding="utf-8").splitlines():
            try:
                hechas.add(json.loads(linea)["archivo"])
            except (ValueError, KeyError):
                pass
    if a.muestra:
        random.seed(11)
        imagenes = random.sample(imagenes, min(a.muestra, len(imagenes)))
    pendientes = [p for p in imagenes if p.name not in hechas]
    print(f"{len(pendientes)} imágenes por mirar ({len(hechas)} ya estaban)", flush=True)
    comfy = ClienteComfy(cargar_config(raiz=RAIZ).comfy_url)
    comfy.vivo()
    t0 = time.monotonic()
    for i in range(0, len(pendientes), a.tanda):
        grupo = pendientes[i:i + a.tanda]
        citas = []
        for p in grupo:
            datos = para_el_juez(p)
            citas.append(comfy.subir(datos, f"col-{hashlib.sha1(datos).hexdigest()[:16]}.png", "coleccion"))
        textos = comfy.preguntar_varias(citas, [pregunta(p.stem) for p in grupo], max_tokens=400)
        with salida.open("a", encoding="utf-8") as f:
            for p, t in zip(grupo, textos):
                r = visual.leer_respuesta(t)
                v, motivos = veredicto(r)
                f.write(json.dumps({"archivo": p.name, "veredicto": v, "motivos": motivos, "respuesta": r,
                                    "texto": t if r is None else ""}, ensure_ascii=False) + "\n")
        hecho = i + len(grupo)
        seg = (time.monotonic() - t0) / hecho
        print(f"{hecho}/{len(pendientes)}  ({seg:.1f} s por imagen; faltan unos {seg * (len(pendientes) - hecho) / 60:.0f} min)",
              flush=True)
    print("terminado:", salida, flush=True)


if __name__ == "__main__":
    main()
