"""Copias renombradas de una colección ya clasificada con clasificar_coleccion.py, y su ficha.

Lee coleccion/<colección>/juez.jsonl (y revision.json, si el creador o Claude han corregido algo) y deja en
coleccion/<colección>/ordenadas/:
  ejercicios/<Ejercicio>/<Ejercicio>_<vista>_<fase>[_rojo-<músculo>]__<nombre original>.png   (las de referencia)
  variantes/<Ejercicio o tipo>/…                                                         (gordo, camiseta, fondo oscuro…)
  otras/<pose|escena|objeto>/…
  descartadas/…                                                                          (las que se marcan como malas)
y ficha.csv con una fila por imagen. El ejercicio es el id de Free Exercise DB (como en la columna «ejercicio» del
CSV de escenas) si se parece lo bastante; si no, el nombre que dijo el juez. Las originales no se tocan, y las
copias no se sobrescriben: si ya existen, se dejan.

Uso: .venv\\Scripts\\python herramientas\\renombrar_coleccion.py coleccion\\bg_coleccion_1131 [--muestra]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

VISTA = {"front": "frontal", "side": "lateral", "back": "espalda", "three_quarter": "tres_cuartos"}
FASE = {"start": "inicio", "end": "fin", "middle": "medio", "static": "estatica"}
# Los nombres que da el juez → id de Free Exercise DB (los que se repiten en la colección). Lo que no está aquí se
# queda con el nombre del juez en inglés: emparejar por parecido fallaba mucho (19/11/2026: «dumbbell lateral raise»
# salía Dumbbell_Raise; «pull-up», Scapular_Pull-Up; «lunges» sin peso, Barbell_Lunge).
MAPA = {
    "dumbbell lateral raise": "Side_Lateral_Raise", "lateral raise": "Side_Lateral_Raise",
    "pull up": "Pullups", "pullup": "Pullups", "chin up": "Chin-Up",
    "push up": "Pushups", "pushup": "Pushups",
    "dumbbell overhead press": "Dumbbell_Shoulder_Press", "dumbbell shoulder press": "Dumbbell_Shoulder_Press",
    "barbell back squat": "Barbell_Squat", "barbell squat": "Barbell_Squat",
    "bodyweight squat": "Bodyweight_Squat", "squat": "Bodyweight_Squat",
    "plank": "Plank", "forearm plank": "Plank",
    "dumbbell shrug": "Dumbbell_Shrug", "barbell shrug": "Barbell_Shrug",
    "farmer s walk": "Farmers_Walk", "dumbbell farmer s walk": "Farmers_Walk", "farmers walk": "Farmers_Walk",
    "wrist roller": "Wrist_Roller",
    "dumbbell bicep curl": "Dumbbell_Bicep_Curl", "dumbbell biceps curl": "Dumbbell_Bicep_Curl",
    "standing dumbbell calf raise": "Standing_Dumbbell_Calf_Raise", "dumbbell calf raise": "Standing_Dumbbell_Calf_Raise",
}


def _clave(texto: str) -> str:
    return " ".join(re.split(r"[^a-z0-9]+", texto.lower().replace("-", " "))).strip()


def cargar_db() -> list[dict]:
    ruta = RAIZ / "ejercicios" / "exercises.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else []


def id_de_ejercicio(nombre: str, equipo: list[str], db: list[dict]) -> tuple[str, float]:
    """(id de Free Exercise DB, 1) si el nombre del juez está en MAPA (y el id existe), o ("", 0)."""
    ids = {e["id"] for e in db}
    i = MAPA.get(_clave(nombre), "")
    return (i, 1.0) if i and (not ids or i in ids) else ("", 0.0)


# el mismo ejercicio con dos nombres (lo que dijo el juez y lo que se puso en la revisión): uno solo
UNIR = {"Parallel_Bar_Dips": "Parallel_Bar_Dip", "Leg_Raises": "Reverse_Crunch", "Air_Clean": "Jump_Squat"}

RELLENO = {"a", "an", "the", "of", "on", "in", "with", "and", "blue", "muscular", "figure", "character", "man",
           "humanoid", "cartoon", "illustration", "person", "is", "his", "him", "its", "it", "while"}


def _slug(texto: str, sep: str = "_") -> str:
    s = re.sub(r"[^0-9A-Za-z]+", sep, texto.strip()).strip(sep)
    return s or "sin_nombre"


def tecnica_mal(stem: str) -> bool:
    """¿El nombre dice que es la técnica mal hecha (bridge_wrong, cp_err, round_red…)?"""
    return bool(re.search(r"(^|[_\s])(wrong|wrongs|err|error|errs|mistake|mist|bad|fail|cave|round|cheat|toohigh|sag|sunk)(?=[_\s\d]|$)",
                          stem.lower()))


def nombre_nuevo(f: dict, db: list[dict]) -> tuple[str, str, str, str]:
    """(carpeta dentro de ordenadas/, nombre del archivo, ejercicio, veredicto) de una fila de juez.jsonl (con la
    revisión)."""
    r = f.get("respuesta") or {}
    original = Path(f["archivo"])
    tipo = str(f.get("tipo_revisado") or r.get("kind") or "otra")
    ejercicio = f.get("ejercicio_revisado") or ""
    if not ejercicio and tipo == "exercise":
        ejercicio, _ = id_de_ejercicio(str(r.get("exercise") or ""), r.get("equipment") or [], db)
        ejercicio = ejercicio or _slug(str(r.get("exercise") or "ejercicio").title())
    ejercicio = UNIR.get(ejercicio, ejercicio)
    partes = []
    if tipo == "exercise":
        partes.append(ejercicio)
    else:
        partes.append({"pose": "pose", "scene": "escena", "object": "objeto"}.get(tipo, "otra"))
        # sin lo que sobra (todas son el personaje azul): «blue-muscular-figure-holds-phone» → «holds-phone»
        palabras = [p for p in _slug(str(r.get("description") or ""), "-").lower().split("-")
                    if p and p not in RELLENO]
        desc = "-".join(palabras)
        if len(desc) > 40:  # cortado por una palabra entera
            desc = desc[:41].rsplit("-", 1)[0]
        if desc:
            partes.append(desc)
    vista, fase = VISTA.get(str(r.get("view") or "")), FASE.get(str(r.get("phase") or ""))
    if vista:
        partes.append(vista)
    if fase and tipo == "exercise":
        partes.append(fase)
    rojo = str(r.get("red_muscle") or "").strip()
    if rojo:
        partes.append("rojo-" + _slug(rojo, "-").lower())
    v = f.get("veredicto_revisado") or f["veredicto"]
    if v in ("referencia", "variante") and tipo != "exercise":
        v = "otra"
    if v == "otra" and tipo == "exercise":
        # el juez la puso como pose o escena y en la revisión se vio que es un ejercicio: se mira como tal
        v = "variante" if (str(r.get("variant") or "standard") not in ("standard", "")
                           or str(r.get("background") or "plain_light") != "plain_light") else "referencia"
    if "sheet" in original.stem.lower() and not f.get("veredicto_revisado"):
        v = "mala"  # una lámina con muchas figuras (para Kling), no una imagen
    if tipo == "exercise" and tecnica_mal(original.stem):
        # las de los vídeos de errores enseñan cómo NO se hace: no valen de referencia de la pose buena
        partes.append("tecnica-mal")
        if v == "referencia" and not f.get("veredicto_revisado"):
            v = "variante"
    nombre = "_".join(partes) + "__" + original.stem + original.suffix.lower()
    if v == "mala":
        carpeta = "descartadas"
    elif v == "referencia":
        carpeta = f"ejercicios/{ejercicio}"
    elif v == "variante":
        carpeta = f"variantes/{ejercicio if tipo == 'exercise' else partes[0]}"
    else:
        carpeta = f"otras/{partes[0]}"
    return carpeta, nombre, ejercicio, v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("coleccion", type=Path)
    ap.add_argument("--muestra", action="store_true", help="con juez-muestra.jsonl y sin copiar nada (solo la ficha)")
    a = ap.parse_args()
    carpeta = a.coleccion if a.coleccion.is_absolute() else RAIZ / a.coleccion
    filas = [json.loads(l) for l in (carpeta / ("juez-muestra.jsonl" if a.muestra else "juez.jsonl"))
             .read_text(encoding="utf-8").splitlines() if l.strip()]
    revision = {}
    if (carpeta / "revision.json").is_file():
        revision = json.loads((carpeta / "revision.json").read_text(encoding="utf-8"))
    db = cargar_db()
    destino = carpeta / "ordenadas"
    salida = []
    for f in filas:
        f.update(revision.get(f["archivo"], {}))
        sub, nombre, ejercicio, v = nombre_nuevo(f, db)
        r = f.get("respuesta") or {}
        salida.append({"original": f["archivo"], "nueva": f"{sub}/{nombre}", "veredicto": v,
                       "motivos": "; ".join((f.get("motivos") or []) + (["técnica mal (vídeo de errores)"] if "tecnica-mal" in nombre else [])), "tipo": f.get("tipo_revisado") or r.get("kind", ""), "ejercicio": ejercicio,
                       "ejercicio_juez": r.get("exercise", ""), "vista": r.get("view", ""), "fase": r.get("phase", ""),
                       "material": ", ".join(r.get("equipment") or []), "rojo": r.get("red_muscle", ""),
                       "avisos_juez": ", ".join(r.get("problems") or []), "descripcion": r.get("description", ""),
                       "nota_revision": f.get("nota_revision", "")})
        if not a.muestra:
            d = destino / sub / nombre
            if not d.exists():
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(carpeta / "imagenes" / f["archivo"], d)
    ficha = carpeta / ("ficha-muestra.csv" if a.muestra else "ficha.csv")
    with ficha.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(salida[0]), delimiter=";")
        w.writeheader()
        w.writerows(salida)
    print(len(salida), "imágenes;", "ficha:", ficha)


if __name__ == "__main__":
    main()
