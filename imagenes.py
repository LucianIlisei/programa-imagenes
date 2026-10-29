"""Programa de imágenes de 21 Days In: abre la web en el navegador.

Uso normal: doble clic en «imagenes.bat».
Desde una terminal:  .venv\\Scripts\\python imagenes.py [--puerto 8765] [--no-abrir]
Comprobar los bloques contra la Guía visual:  imagenes.py comprobar-guia 03-guia-visual.md
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from programa import VERSION
from programa.config import cargar_config, cargar_env


def _consola():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001
            pass


def web(args) -> int:
    from programa.galeria import VersionAnteriorAbierta, servir

    cfg = cargar_config()
    try:
        servidor, url, app = servir(cfg, puerto=args.puerto, abrir=not args.no_abrir)
    except VersionAnteriorAbierta as exc:
        print(f"\n  {exc}\n", file=sys.stderr)
        return 1
    if servidor is None:
        print(f"La web ya estaba abierta (en otra ventana negra): {url}")
        return 0
    print()
    print(f"  21 Days In · Programa de imágenes v{VERSION}")
    print(f"  Abierto en {url}")
    print("  Deja esta ventana abierta mientras lo usas. Para cerrarlo, ciérrala o pulsa Ctrl+C.")
    print()
    for linea in app.migracion:
        print(f"  ordenado: {linea}")
    try:
        servidor.serve_forever()
        print("\n  Se ha abierto una versión más nueva del programa en otra ventana: esta se cierra.")
    except KeyboardInterrupt:
        print("\nCerrado. Lo generado está guardado.")
    finally:
        servidor.server_close()
    return 0


def comprobar(args) -> int:
    from programa.prompts import cargar, comprobar_guia

    texto = Path(args.guia).read_text(encoding="utf-8-sig")
    b = cargar(cargar_config().ruta_bloques)
    malos = 0
    for nombre, estado in comprobar_guia(texto, b):
        etiqueta = {"ok": "OK       ", "propuesta": "PROPUESTA", "distinto": "DISTINTO "}[estado]
        print(f"{etiqueta}  {nombre}")
        malos += estado == "distinto"
    if malos:
        print("\nHay bloques distintos: hay que actualizar bloques-prompt.toml (o la Guía visual).")
        return 1
    print("\nLos bloques coinciden con la Guía visual.")
    return 0


def main(argv=None) -> int:
    _consola()
    cargar_env()
    p = argparse.ArgumentParser(prog="imagenes", description=f"Programa de imágenes de 21 Days In (v{VERSION}).")
    p.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    p.add_argument("--puerto", type=int, help="puerto de la web (por defecto, el de config.toml)")
    p.add_argument("--no-abrir", action="store_true", help="no abrir el navegador")
    sub = p.add_subparsers(dest="orden")
    s = sub.add_parser("comprobar-guia", help="comprueba que los bloques coinciden con la Guía visual")
    s.add_argument("guia", help="ruta a 03-guia-visual.md descargada del proyecto")
    args = p.parse_args(argv)
    try:
        if args.orden == "comprobar-guia":
            return comprobar(args)
        return web(args)
    except OSError as exc:
        print(f"\nERROR: no puedo abrir la web ({exc}). ¿Está el puerto ocupado por otro programa? Cambia «puerto» en config.toml.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
