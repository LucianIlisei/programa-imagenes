"""El catálogo de ejercicios para el chat de Guiones (0.11): docs-proyecto/07-catalogo-de-ejercicios.csv.

Lee catalogo-ejercicios.csv (raíz) y, con el estilo del canal, mira qué imágenes tiene ya el banco (la biblioteca de
poses y la colección) en cada vista y fase. Una fila por ejercicio:
  ejercicio            lo que va en la columna «ejercicio» del CSV de escenas (exacto)
  nombre_es, material, estatico
  en_el_banco          las vistas y fases que ya tienen imagen («lateral 1 · frontal 0»): esas escenas no se generan
  ilustracion          la vista de la ilustración de Simply Fitness (si no hay imagen en el banco, se genera con ella;
                       FLUX suele copiar su vista, así que mejor pedir esa)
  notas

Uso: .venv\\Scripts\\python herramientas\\catalogo_ejercicios.py [estilos\\blue-gains] [salida.csv]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from programa import canal_ejercicios as ce  # noqa: E402
from programa import catalogo  # noqa: E402
from programa.config import Config  # noqa: E402

CAMPOS = ("ejercicio", "nombre_es", "material", "estatico", "en_el_banco", "ilustracion", "notas")


def filas(cfg: Config, estilo: ce.Estilo) -> list[dict]:
    salida = []
    for e in sorted(catalogo.cargar(cfg.raiz).values(), key=lambda x: x.ejercicio.lower()):
        banco = [f"{vista} {fase}" for vista in ce.VISTAS for fase in (0, 1)
                 if ce.imagenes_del_banco(cfg, estilo, e.ejercicio, fase, vista)]
        if e.estatico:  # da igual la fase: se apunta una vez por vista
            banco = list(dict.fromkeys(b.split()[0] for b in banco))
        salida.append({"ejercicio": e.ejercicio, "nombre_es": e.nombre_es, "material": e.material,
                       "estatico": "sí" if e.estatico else "", "en_el_banco": " · ".join(banco),
                       "ilustracion": e.sf_vista if e.simplyfitness else "", "notas": e.notas})
    return salida


def main(argv: list[str]) -> int:
    estilo_dir = Path(argv[0]) if argv else RAIZ / "estilos" / "blue-gains"
    if not estilo_dir.is_absolute():
        estilo_dir = RAIZ / estilo_dir
    destino = Path(argv[1]) if len(argv) > 1 else RAIZ / "docs-proyecto" / "07-catalogo-de-ejercicios.csv"
    cfg = Config(raiz=RAIZ)
    estilo = ce.cargar_estilo(estilo_dir)
    datos = filas(cfg, estilo)
    with destino.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(datos)
    con_banco = sum(1 for d in datos if d["en_el_banco"])
    con_sf = sum(1 for d in datos if d["ilustracion"])
    print(f"{destino}: {len(datos)} ejercicios; {con_banco} con alguna imagen en el banco; {con_sf} con ilustración")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
