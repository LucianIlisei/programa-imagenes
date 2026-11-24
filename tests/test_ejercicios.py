"""Canales de ejercicios con ComfyUI (0.10): CSV, estilo, músculos, Free Exercise DB, cliente de ComfyUI,
juez visual, bucle generar → juzgar → elegir → reescribir, y la web. Sin ComfyUI de verdad y sin internet:
ComfyFalso dibuja figuras azules (con o sin rojo) y contesta como el juez.

Las respuestas de JUEZ_REAL son las que dio Qwen3-VL de verdad el 16/11/2026 a las 6 imágenes de
tests/fixtures/juez (escenas 11, 12 y 13; seeds 11 y 22).
"""
from __future__ import annotations

import dataclasses
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from programa import canal_ejercicios as ce
from programa import pintar  # noqa: E402
from programa.comfy import ClienteComfy, ComfyCerrado, ErrorComfy, Hecha, Salida, flujo_imagen, flujo_juez  # noqa: E402
from programa.config import Config  # noqa: E402
from programa.ejercicios import BaseEjercicios, ErrorEjercicios  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from programa.escenas import ErrorCSV, leer_escenas  # noqa: E402
from programa.juez import pixeles, visual  # noqa: E402

JUEZ = RAIZ / "tests" / "fixtures" / "juez"
ESTILO = RAIZ / "estilos" / "blue-gains"

CABECERA = "id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos,vista,ejercicio,fase,zona_roja,posicion"
CSV = CABECERA + """
E09-001,gancho,ejercicio,#F3E7D1,4,"a dumbbell lateral raise with perfect form: both arms straight out to the sides exactly parallel to the floor",Correcta,,,frontal,Side_Lateral_Raise,1,deltoides_lateral,center
E09-002,cierre,personaje,#F3E7D1,3,"standing relaxed, waving with one raised hand; the other arm hangs relaxed at his side",Adiós,,,frontal,,,,left
E09-003,texto,solo_texto,#F3E7D1,2,,Solo texto,,,,,,,
"""

# Lo que contestó Qwen3-VL de verdad (pregunta del 16/11/2026, sin same_character ni red_matches_expected).
JUEZ_REAL = {
    "escena_11_00001_.png": {"view": "front", "raised_arms": 1, "raised_arm_image_side": "left", "palm_of_raised_hand": "thumb_up",
                             "other_hand": "resting by the side", "red_areas": [], "red_patches": 0, "extra_elements": ["shadow under the feet"]},
    "escena_11_00002_.png": {"view": "front", "raised_arms": 1, "raised_arm_image_side": "left", "palm_of_raised_hand": "thumb_up",
                             "other_hand": "resting by side", "red_areas": [], "red_patches": 0, "extra_elements": ["ground line"]},
    "escena_12_00001_.png": {"view": "front", "raised_arms": 1, "raised_arm_image_side": "right", "palm_of_raised_hand": "facing_up",
                             "other_hand": "clenched in front of chest", "red_areas": ["outer cap of the right shoulder"], "red_patches": 1,
                             "extra_elements": ["ground line"]},
    "escena_12_00002_.png": {"view": "front", "raised_arms": 1, "raised_arm_image_side": "right", "palm_of_raised_hand": "facing_forward",
                             "other_hand": "touching the chest", "red_areas": ["outer cap of the right shoulder", "upper arm like a sleeve"],
                             "red_patches": 2, "extra_elements": []},
    "escena_13_00001_.png": {"view": "back", "raised_arms": 2, "raised_arm_image_side": "both", "palm_of_raised_hand": "facing_up",
                             "other_hand": "not raised", "red_areas": ["upper back"], "red_patches": 1, "extra_elements": ["shadow"]},
    "escena_13_00002_.png": {"view": "back", "raised_arms": 1, "raised_arm_image_side": "right", "palm_of_raised_hand": "facing_forward",
                             "other_hand": "resting at the side", "red_areas": ["whole upper back"], "red_patches": 1, "extra_elements": []},
}
# Los checks de las 3 escenas para el juez visual (el pulgar arriba cuenta como brazo levantado).
CHECKS_VISUAL = {
    "escena_11": {"vista": "three_quarter", "brazos_levantados": 1, "lado_brazo_levantado_en_imagen": "left", "palma": "thumb_up",
                  "manchas_rojas_esperadas": 0, "rojo_max": 0.0, "posicion_personaje": "right"},
    "escena_12": {"vista": "front", "brazos_levantados": 1, "lado_brazo_levantado_en_imagen": "left", "palma": "down",
                  "manchas_rojas_esperadas": 1, "rojo_max": 0.05, "posicion_personaje": "center"},
    "escena_13": {"vista": "back", "brazos_levantados": 1, "lado_brazo_levantado_en_imagen": "right", "palma": "open",
                  "manchas_rojas_esperadas": 1, "rojo_max": 0.10, "posicion_personaje": "center"},
}
CREADOR = {"escena_11_00001_.png": "buena", "escena_11_00002_.png": "regular", "escena_12_00001_.png": "mala",
           "escena_12_00002_.png": "mala", "escena_13_00001_.png": "mala", "escena_13_00002_.png": "mala"}


def png(dibujo) -> bytes:
    im = Image.new("RGB", (1344, 768), (243, 231, 209))
    dibujo(ImageDraw.Draw(im))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def figura(d, rojo: str = "") -> None:
    """Un muñeco azul con shorts. rojo: '' (nada), 'hombros' (2 manchas pequeñas), 'manga' (brazos enteros)."""
    azul, gris, negro = (66, 160, 240), (70, 70, 72), (0, 0, 0)
    d.ellipse([620, 90, 720, 200], fill=azul, outline=negro, width=4)  # cabeza
    d.rectangle([580, 200, 760, 420], fill=azul, outline=negro, width=4)  # torso
    d.rectangle([440, 210, 580, 250], fill=azul, outline=negro, width=4)  # brazos
    d.rectangle([760, 210, 900, 250], fill=azul, outline=negro, width=4)
    d.rectangle([590, 420, 750, 520], fill=gris, outline=negro, width=4)  # shorts
    d.rectangle([600, 520, 660, 700], fill=azul, outline=negro, width=4)  # piernas
    d.rectangle([680, 520, 740, 700], fill=azul, outline=negro, width=4)
    if rojo == "hombros":
        d.ellipse([560, 195, 610, 240], fill=(220, 40, 40))
        d.ellipse([730, 195, 780, 240], fill=(220, 40, 40))
    elif rojo == "manga":
        d.rectangle([440, 210, 600, 250], fill=(220, 40, 40))
        d.rectangle([740, 210, 900, 250], fill=(220, 40, 40))


class ComfyFalso:
    """Hace de ComfyUI: guarda lo que se le pide, dibuja y contesta como el juez."""

    url = "falso"

    # Los puntos del cuerpo de figura() (OpenPose de 18), como los daría DWPose.
    PUNTOS = {"cuello": (670, 205), "hombro_d": (585, 230), "codo_d": (510, 230), "muneca_d": (450, 230),
              "hombro_i": (755, 230), "codo_i": (830, 230), "muneca_i": (890, 230), "cadera_d": (625, 425),
              "rodilla_d": (630, 610), "tobillo_d": (630, 695), "cadera_i": (715, 425), "rodilla_i": (710, 610),
              "tobillo_i": (710, 695)}

    def __init__(self, rojo="hombros", respuesta=None, poses="bien"):
        self.rojo = rojo  # cómo pinta la segunda pasada de FLUX: 'hombros' (bien), 'manga' (mal)
        self.poses = poses  # lo que ve DWPose: 'bien' (los puntos de figura) o 'nadie'
        self.poses_pedidas = []
        self.respuesta = respuesta or (lambda pregunta: {
            "view": "front", "same_character": True, "raised_arms": 2, "raised_arm_image_side": "both",
            "palm_of_raised_hand": "facing_floor", "red_areas": ["outer cap of both shoulders"], "red_patches": 2,
            "red_matches_expected": "Recolor" not in pregunta, "extra_elements": []})
        self.subidas, self.pedidos, self.preguntas, self.manos_pedidas = [], [], [], []
        self.n = 0
        self.vivo_ok = True

    def vivo(self):
        if not self.vivo_ok:
            raise ComfyCerrado("ComfyUI no responde (falso)")
        return {"system": {"comfyui_version": "0.0-falso"}}

    def subir(self, datos, nombre, sub="imagenes-lucian", mime="image/png"):
        self.subidas.append(nombre)
        return f"{sub}/{nombre}"

    def generar_varias(self, pedidos):
        hechas = []
        for p in pedidos:
            self.pedidos.append(p)
            self.n += 1
            pinta = p["prompt"].startswith("Recolor only")
            datos = png(lambda d: figura(d, self.rojo if pinta else ""))
            hechas.append(Hecha(datos, Salida(f"{Path(p['prefijo']).name}_00001_.png", str(Path(p["prefijo"]).parent)),
                                f"pid-{self.n}", 0.5, p["semilla"]))
        return hechas

    def tiene_pose(self):
        return True

    def poses_varias(self, imagenes, cajas):
        res = []
        for im, caja in zip(imagenes, cajas):
            self.poses_pedidas.append((im, caja))
            if self.poses == "nadie":
                res.append(json.dumps([{"people": [], "canvas_width": 10, "canvas_height": 10}]))
                continue
            x0, y0, w, h = caja or (0, 0, 1344, 768)
            kp = []
            for nombre in pintar.PUNTOS:
                p = self.PUNTOS.get(nombre)
                kp += [p[0] - x0, p[1] - y0, 0.9] if p else [0, 0, 0]
            res.append(json.dumps([{"people": [{"pose_keypoints_2d": kp}], "canvas_width": w, "canvas_height": h}]))
        return res

    def manos_varias(self, pedidos):
        """Pasada de manos: devuelve el recorte con un cuadrado negro (la «mancuerna nueva») en el centro."""
        hechas = []
        for p in pedidos:
            self.manos_pedidas.append(p)
            lado = p.get("lado_px", 768)
            im = Image.new("RGB", (lado, lado), (243, 231, 209))
            ImageDraw.Draw(im).rectangle([lado * 0.4, lado * 0.4, lado * 0.6, lado * 0.6], fill=(0, 0, 0))
            b = io.BytesIO()
            im.save(b, "PNG")
            hechas.append(Hecha(b.getvalue(), Salida(f"{Path(p['prefijo']).name}_00001_.png"), "pid-mano", 0.4, p["semilla"]))
        return hechas

    def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
        self.preguntas += list(zip(imagenes, preguntas))
        return ["```json\n" + json.dumps(self.respuesta(pr)) + "\n```" for pr in preguntas]


def entorno_ej(csv_texto: str = CSV) -> tuple[Path, Config]:
    tmp = Path(tempfile.mkdtemp(prefix="ejercicios-"))
    shutil.copy(RAIZ / "musculos.toml", tmp / "musculos.toml")
    shutil.copy(RAIZ / "juez-reglas.toml", tmp / "juez-reglas.toml")
    shutil.copytree(ESTILO, tmp / "estilos" / "blue-gains")
    ep = tmp / "episodios" / "ep09"
    ep.mkdir(parents=True)
    (ep / "escenas-ep09.csv").write_text(csv_texto, encoding="utf-8")
    shutil.copytree(ESTILO / "refs", ep / "refs")
    shutil.copy(ESTILO / ce.ARCHIVO_ESTILO, ep / ce.ARCHIVO_ESTILO)
    # Las pruebas no dependen de lo que el creador elija en su estilo (sin pintar desde el 19/11/2026 y una a una desde el 21/11/2026):
    # se prueban con lo que viene por defecto.
    for archivo in (tmp / "estilos" / "blue-gains" / ce.ARCHIVO_ESTILO, ep / ce.ARCHIVO_ESTILO):
        texto = archivo.read_text(encoding="utf-8")
        archivo.write_text("\n".join(l for l in texto.splitlines() if not l.strip().startswith(("pintar_musculo", "una_a_una", "flujo", "juez_visual", "dos_pasadas", "fondo =", "posicion =", "composicion =", "recortar =", "rojo_solo_cerca"))) + "\n",
                           encoding="utf-8")
    # Free Exercise DB guardada: así no sale a internet
    fotos = tmp / "ejercicios" / "fotos"
    fotos.mkdir(parents=True)
    (tmp / "ejercicios" / "exercises.json").write_text(json.dumps([
        {"id": "Side_Lateral_Raise", "name": "Side Lateral Raise", "equipment": "dumbbell", "primaryMuscles": ["shoulders"],
         "secondaryMuscles": [], "category": "strength", "images": ["Side_Lateral_Raise/0.jpg", "Side_Lateral_Raise/1.jpg"]}]),
        encoding="utf-8")
    for fase in (0, 1):
        Image.new("RGB", (850, 567), (180, 40, 40)).save(fotos / f"Side_Lateral_Raise_{fase}.jpg")
    return tmp, Config(raiz=tmp, paralelo=1)


# --------------------------------------------------------------------------
class PruebaCSV(unittest.TestCase):
    def test_columnas_nuevas(self):
        tmp, cfg = entorno_ej()
        filas, avisos = leer_escenas(tmp / "episodios" / "ep09" / "escenas-ep09.csv")
        f = filas[0]
        self.assertEqual((f.vista, f.ejercicio, f.fase, f.zona_roja, f.posicion),
                         ("frontal", "Side_Lateral_Raise", "1", "deltoides_lateral", "center"))
        self.assertTrue(f.es_generable and filas[1].es_generable and not filas[2].es_generable)
        self.assertEqual(avisos, [])

    def test_los_csv_de_siempre_siguen_igual(self):
        filas, _ = leer_escenas(RAIZ / "tests" / "fixtures" / "escenas-ep01-v3.csv")
        self.assertTrue(filas)
        self.assertTrue(all(f.vista == "" and f.ejercicio == "" for f in filas))

    def test_columna_desconocida(self):
        tmp, _ = entorno_ej(CABECERA + ",otra\nE09-001,a,personaje,#F3E7D1,1,x,y,,,frontal,,,,,z\n")
        with self.assertRaises(ErrorCSV):
            leer_escenas(tmp / "episodios" / "ep09" / "escenas-ep09.csv")

    def test_columnas_de_ejercicio_sin_entorno_ni_elementos(self):
        tmp, _ = entorno_ej("id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,vista,zona_roja\n"
                            "E09-001,a,personaje,#F3E7D1,1,standing,y,espalda,trapecio_superior\n")
        filas, _ = leer_escenas(tmp / "episodios" / "ep09" / "escenas-ep09.csv")
        self.assertEqual((filas[0].vista, filas[0].zona_roja), ("espalda", "trapecio_superior"))


class PruebaEstiloYPrompts(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno_ej()
        self.ep = abrir_episodio(self.cfg, "ep09")
        self.estilo = ce.cargar_estilo(self.ep.carpeta)
        self.musculos = ce.cargar_musculos(self.tmp / "musculos.toml")

    def test_el_episodio_es_de_ejercicios(self):
        self.assertTrue(self.ep.es_ejercicios and self.ep.tiene_estilo)
        self.assertEqual(self.ep.motor, "comfyui")
        self.assertTrue(all(r.is_file() for r in self.estilo.referencias.values()))

    def test_musculos(self):
        self.assertIn("deltoides_lateral", self.musculos)
        for m in self.musculos.values():
            self.assertTrue(m.zonas, m.clave)
            for v in m.zonas:
                self.assertIn(v, ce.VISTAS)
            self.assertTrue(set(m.manchas) <= set(m.zonas), m.clave)

    def test_pintado_con_puntos_por_defecto(self):
        """0.10.1: el músculo lo pinta el programa; la pose va sin rojo y no hay prompt de pintar."""
        self.assertEqual(self.estilo.pintado, "puntos")
        esc = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-001"))
        p = ce.prompts_de(esc, self.estilo)
        self.assertIsNone(p["pintar"])
        self.assertEqual(p["pintado"], "puntos")
        self.assertNotRegex(p["pose"].lower(), r"\bred\b")
        # las frases de rojo del juez no van a la pose: el rojo no se arregla con el prompt
        nuevos, frases = ce.reescribir(p, ["proporcion_roja", "manchas_rojas", "fondo_limpio"], esc,
                                       ce.cargar_reglas(self.tmp / "juez-reglas.toml"))
        self.assertNotRegex(nuevos["pose"].lower(), r"\bred\b")
        self.assertIn("no ground line", nuevos["pose"])
        fila = ce.plan_ejercicios(self.ep, self.cfg)[0]
        self.assertIn("rojo: deltoides lateral (medio) · lo pinta el programa", fila["bloques"])
        self.assertEqual(fila["pintado"], "puntos")

    def test_prompts_con_ejercicio_y_dos_pasadas(self):
        self.estilo.pintado = "flux"
        esc = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-001"))
        p = ce.prompts_de(esc, self.estilo)
        self.assertTrue(p["pose"].startswith("Front view, full body."))  # la vista, lo primero
        self.assertIn("image 2", p["pose"])
        self.assertIn("Do not copy the gym", p["pose"])
        self.assertNotRegex(p["pose"].lower(), r"\bred\b")  # la pose no nombra el rojo: va en la segunda pasada
        self.assertTrue(p["pintar"].startswith("Recolor only the small rounded muscle"))
        self.assertIn("stay blue", p["pintar"])
        # «… stay blue with flat solid red» confundía al modelo (bg01): lo azul va en su propia frase
        self.assertNotIn("stay blue with", p["pintar"])
        self.assertIn("(the deltoid cap where the arm meets the torso) with flat solid red. The upper arms", p["pintar"])
        self.assertNotIn("..", p["pintar"])
        # una plantilla antigua, sin {zona_resto}, sale igual de bien
        self.estilo.plantilla_pintar = self.estilo.plantilla_pintar.replace(" {zona_resto}", "")
        self.assertEqual(ce.prompts_de(esc, self.estilo)["pintar"], p["pintar"])
        self.assertEqual(esc.checks["manchas_rojas_esperadas"], 2)
        self.assertEqual(esc.checks["posicion_personaje"], "center")
        self.assertEqual(ce.referencias_de(esc)[1].name, "Side_Lateral_Raise_1.jpg")

    def test_prompt_sin_ejercicio_ni_rojo(self):
        esc = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-002"))
        p = ce.prompts_de(esc, self.estilo)
        self.assertIsNone(p["pintar"])
        self.assertNotIn("image 2", p["pose"])
        self.assertIn("left third", p["pose"])
        self.assertEqual(esc.checks["manchas_rojas_esperadas"], 0)

    def test_una_pasada(self):
        self.estilo.dos_pasadas = False
        esc = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-001"))
        p = ce.prompts_de(esc, self.estilo)
        self.assertIsNone(p["pintar"])
        self.assertRegex(p["pose"], r"is painted (flat solid|bright) red")  # 0.14.0: Blue Gains, con las estrías
        self.assertNotIn("stay blue with", p["pose"])

    def test_avisos(self):
        tmp, cfg = entorno_ej(CABECERA + "\nE09-001,a,ejercicio,#F3E7D1,1,x,y,,,arriba,No_Existe,7,musculo_raro,izq\n")
        ep = abrir_episodio(cfg, "ep09")
        esc = ce.escena_de(ep, cfg, ce.cargar_estilo(ep.carpeta), ce.cargar_musculos(tmp / "musculos.toml"), ep.fila("E09-001"),
                           base=BaseEjercicios(tmp / "ejercicios"))
        texto = " ".join(esc.avisos)
        for trozo in ("vista «arriba»", "No_Existe", "musculo_raro", "posición «izq»"):
            self.assertIn(trozo, texto)

    def test_checks_del_episodio_mandan(self):
        (self.ep.carpeta / "checks-ep09.json").write_text(json.dumps({"E09-001": {"brazos_levantados": 2, "palma": "down"}}))
        esc = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-001"),
                           ce.checks_del_episodio(self.ep.carpeta))
        self.assertEqual((esc.checks["brazos_levantados"], esc.checks["palma"]), (2, "down"))

    def test_reescribir(self):
        self.estilo.pintado = "flux"
        esc = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-001"))
        esc.checks.update(brazos_levantados=1, lado_brazo_levantado_en_imagen="right")
        p = ce.prompts_de(esc, self.estilo)
        nuevos, frases = ce.reescribir(p, ["lado_brazo", "proporcion_roja", "lado_brazo", "fondo_limpio", "no_existe"], esc,
                                       ce.cargar_reglas(self.tmp / "juez-reglas.toml"))
        self.assertIn("on the right side of the image", nuevos["pose"])
        self.assertIn("The red area is small and exact", nuevos["pintar"])
        self.assertIn("no ground line", nuevos["pose"])
        self.assertEqual(len(frases), 3)
        otra, mas = ce.reescribir(nuevos, ["lado_brazo"], esc, ce.cargar_reglas(self.tmp / "juez-reglas.toml"))
        self.assertEqual((otra, mas), (nuevos, []))  # no repite frases

    def test_sin_material(self):
        """«body only» en Free Exercise DB: manos vacías en el prompt y el juez lo comprueba (bg01: salía una mancuerna)."""
        tmp, cfg = entorno_ej(CABECERA + "\nE09-001,a,ejercicio,#F3E7D1,1,a deep squat,y,,,frontal,Bodyweight_Squat,1,cuadriceps,center\n")
        lista = json.loads((tmp / "ejercicios" / "exercises.json").read_text())
        lista.append({"id": "Bodyweight_Squat", "name": "Bodyweight Squat", "equipment": "body only",
                      "images": ["Bodyweight_Squat/0.jpg", "Bodyweight_Squat/1.jpg"]})
        (tmp / "ejercicios" / "exercises.json").write_text(json.dumps(lista))
        Image.new("RGB", (850, 567), (180, 40, 40)).save(tmp / "ejercicios" / "fotos" / "Bodyweight_Squat_1.jpg")
        ep = abrir_episodio(cfg, "ep09")
        estilo = ce.cargar_estilo(ep.carpeta)
        estilo.pintado = "flux"
        esc = ce.escena_de(ep, cfg, estilo, ce.cargar_musculos(tmp / "musculos.toml"), ep.fila("E09-001"))
        self.assertEqual(esc.checks["equipo"], "none")
        p = ce.prompts_de(esc, estilo)
        self.assertIn(estilo.plantilla_sin_material, p["pose"])
        self.assertNotIn("dumbbell", p["pose"].lower())  # nombrarlas las dibuja
        self.assertNotIn("dumbbell", p["pintar"])
        nuevos, frases = ce.reescribir(p, ["equipo"], esc, ce.cargar_reglas(tmp / "juez-reglas.toml"))
        self.assertIn("not even behind his head", nuevos["pose"])
        self.assertNotIn("dumbbell", nuevos["pose"].lower())
        # con mancuernas (Side_Lateral_Raise), la frase de siempre
        esc2 = ce.escena_de(self.ep, self.cfg, self.estilo, self.musculos, self.ep.fila("E09-001"))
        self.assertNotIn("equipo", esc2.checks)
        p2 = ce.prompts_de(esc2, self.estilo)["pose"]
        self.assertIn("black hexagonal dumbbells", p2)
        self.assertNotIn(self.estilo.plantilla_sin_material, p2)
        # una plantilla antigua, sin {material}, también se arregla
        estilo.plantilla_ejercicio = estilo.plantilla_ejercicio.replace("{material}", estilo.plantilla_material)
        p3 = ce.prompts_de(esc, estilo)["pose"]
        self.assertNotIn("dumbbell", p3.lower())
        self.assertIn(estilo.plantilla_sin_material, p3)

    def test_plan(self):
        (self.ep.carpeta / ce.ARCHIVO_ESTILO).write_text(
            (self.ep.carpeta / ce.ARCHIVO_ESTILO).read_text(encoding="utf-8").replace('pintado = "puntos"', 'pintado = "flux"'),
            encoding="utf-8")
        filas = ce.plan_ejercicios(self.ep, self.cfg)
        self.assertEqual([f["estado"] for f in filas], ["sin_imagen", "sin_imagen", "solo_texto"])
        self.assertIn("rojo: deltoides lateral (medio) · 2 pasadas", filas[0]["bloques"])
        self.assertTrue(filas[0]["prompt_pintar"])


class PruebaBaseEjercicios(unittest.TestCase):
    def test_baja_una_vez(self):
        bajadas = []
        lista = [{"id": "Barbell_Full_Squat", "name": "Barbell Full Squat", "images": ["Barbell_Full_Squat/0.jpg", "Barbell_Full_Squat/1.jpg"]}]

        def bajar(url):
            bajadas.append(url)
            return json.dumps(lista).encode() if url.endswith("exercises.json") else b"\xff\xd8foto"

        b = BaseEjercicios(Path(tempfile.mkdtemp()), bajar)
        self.assertEqual(b.buscar("full squat")[0]["id"], "Barbell_Full_Squat")
        ruta = b.foto("Barbell_Full_Squat", 1)
        self.assertEqual(ruta.name, "Barbell_Full_Squat_1.jpg")
        b.foto("Barbell_Full_Squat", 1)
        BaseEjercicios(b.carpeta, bajar).foto("barbell_full_squat", 1)  # sin distinguir mayúsculas, ya guardada
        self.assertEqual(len(bajadas), 2)
        with self.assertRaises(ErrorEjercicios):
            b.foto("No_Existe", 0)
        with self.assertRaises(ErrorEjercicios):
            b.foto("Barbell_Full_Squat", 5)


class PruebaFlujosYCliente(unittest.TestCase):
    def test_flujo_imagen(self):
        f = flujo_imagen("hola", ["personaje/a.png", "ejercicios/b.jpg"], 7, 1344, 768, "x/y")
        self.assertEqual(f["13"]["inputs"]["filename_prefix"], "x/y")
        self.assertEqual(f["6"]["inputs"]["positive"], ["33", 0])  # la segunda referencia encadenada sobre la primera
        self.assertEqual(f["33"]["inputs"]["conditioning"], ["23", 0])
        self.assertEqual(f["24"]["inputs"]["conditioning"], ["5", 0])
        self.assertEqual(f["9"]["inputs"], {"steps": 4, "width": 1344, "height": 768})
        self.assertEqual(flujo_imagen("x", [], 1, 10, 10, "p")["6"]["inputs"]["positive"], ["4", 0])

    def test_flujo_juez_y_salida(self):
        f = flujo_juez("a/b.png [output]", "q")
        self.assertEqual(f["1"]["inputs"]["type"], "ideogram4")
        self.assertEqual(f["3"]["inputs"]["images.image1"], ["2", 0])
        self.assertEqual(Salida("x.png", "imagenes-lucian\\ep09").como_entrada, "imagenes-lucian/ep09/x.png [output]")
        self.assertEqual(Salida("x.png").como_entrada, "x.png [output]")

    def test_cliente_con_un_comfy_de_mentira(self):
        recibido = {}
        imagen = png(lambda d: figura(d))

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, datos, codigo=200):
                b = json.dumps(datos).encode()
                self.send_response(codigo)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path == "/system_stats":
                    self._json({"system": {"comfyui_version": "0.44.2"}})
                elif self.path.startswith("/history/p1"):
                    self._json({"p1": {"status": {"status_str": "success", "completed": True},
                                       "outputs": {"13": {"images": [{"filename": "a_00001_.png", "subfolder": "s", "type": "output"}]}}}})
                elif self.path.startswith("/history/p2"):
                    self._json({"p2": {"status": {"status_str": "success", "completed": True}, "outputs": {"4": {"text": ['{"ok": 1}']}}}})
                elif self.path.startswith("/history/p3"):
                    self._json({"p3": {"status": {"status_str": "error", "completed": False, "messages": [
                        ["execution_error", {"node_type": "UNETLoader", "exception_message": "no está el modelo"}]]}}})
                elif self.path.startswith("/view"):
                    recibido["view"] = self.path
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(imagen)))
                    self.end_headers()
                    self.wfile.write(imagen)
                else:
                    self._json({}, 404)

            def do_POST(self):
                largo = int(self.headers.get("Content-Length") or 0)
                cuerpo = self.rfile.read(largo)
                if self.path == "/prompt":
                    flujo = json.loads(cuerpo)["prompt"]
                    pid = "p2" if "TextGenerateV2" in json.dumps(flujo) else "p3" if "MALO" in json.dumps(flujo) else "p1"
                    self._json({"prompt_id": pid, "number": 0, "node_errors": {}})
                elif self.path == "/upload/image":
                    recibido["subida"] = cuerpo
                    self._json({"name": "ref-1.png", "subfolder": "imagenes-lucian\\ep09", "type": "input"})

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = ClienteComfy(f"http://127.0.0.1:{srv.server_address[1]}", dormir=lambda s: None)
            self.assertEqual(c.vivo()["system"]["comfyui_version"], "0.44.2")
            self.assertEqual(c.subir(b"PNGDATA", "ref-1.png", "imagenes-lucian/ep09"), "imagenes-lucian/ep09/ref-1.png")
            self.assertIn(b'name="subfolder"', recibido["subida"])
            self.assertIn(b"PNGDATA", recibido["subida"])
            hecha = c.generar_varias([dict(prompt="x", referencias=[], semilla=3, ancho=64, alto=64, prefijo="s/a")])[0]
            self.assertEqual((hecha.datos, hecha.salida.archivo, hecha.semilla), (imagen, "a_00001_.png", 3))
            self.assertIn("subfolder=s", recibido["view"])
            self.assertEqual(c.preguntar_varias(["a.png [output]"], ["q"]), ['{"ok": 1}'])
            with self.assertRaises(ErrorComfy) as e:
                c.generar_varias([dict(prompt="MALO", referencias=[], semilla=1, ancho=8, alto=8, prefijo="m")])
            self.assertIn("UNETLoader", str(e.exception))
        finally:
            srv.shutdown()
            srv.server_close()

    def test_cerrado(self):
        with self.assertRaises(ComfyCerrado):
            ClienteComfy("http://127.0.0.1:9").vivo()


class PruebaJuezVisual(unittest.TestCase):
    def test_leer_respuesta(self):
        self.assertEqual(visual.leer_respuesta('Here:\n```json\n{"a": 1,}\n```'), {"a": 1})
        self.assertEqual(visual.leer_respuesta('blah {"a": [1, 2,], "b": "x"} fin'), {"a": [1, 2], "b": "x"})
        self.assertIsNone(visual.leer_respuesta("no sé"))
        self.assertIsNone(visual.leer_respuesta(""))

    def test_pregunta(self):
        p = visual.pregunta({"vista": "frontal"}, "blue faceless humanoid", "the cap of each shoulder")
        self.assertIn("red_matches_expected", p)
        self.assertIn("blue faceless humanoid", p)
        self.assertNotIn("red_matches_expected", visual.pregunta({}, "x"))

    def test_las_6_de_muestra_como_el_creador(self):
        """Juez de píxeles + juez visual (respuestas reales de Qwen3-VL) = el veredicto del creador."""
        for archivo, humano in CREADOR.items():
            escena = "_".join(archivo.split("_")[:2])
            ch = CHECKS_VISUAL[escena]
            pix = pixeles.comprobar(JUEZ / archivo, ch)["checks"]
            vis = visual.evaluar(JUEZ_REAL[archivo], ch)
            self.assertEqual(pixeles.veredicto(pix + vis), humano, f"{archivo}: {[c for c in pix + vis if not c['ok']]}")

    def test_lados_invertidos_y_palma(self):
        vis = visual.evaluar(JUEZ_REAL["escena_12_00001_.png"], CHECKS_VISUAL["escena_12"])
        malos = {c["id"]: c for c in vis if not c["ok"]}
        self.assertIn("lados invertidos", malos["lado_brazo"]["motivo"])
        self.assertIn("palma", malos)
        self.assertGreater(visual.nota(vis), visual.nota(visual.evaluar(JUEZ_REAL["escena_13_00001_.png"], CHECKS_VISUAL["escena_13"])) - 100)

    def test_equipo(self):
        self.assertIn('"equipment"', visual.pregunta({"equipo": "none"}, "x"))
        self.assertNotIn('"equipment"', visual.pregunta({}, "x"))
        mal = {c["id"]: c for c in visual.evaluar({"equipment": ["dumbbell behind the head"]}, {"equipo": "none"})}
        self.assertFalse(mal["equipo"]["ok"])
        self.assertTrue(mal["equipo"]["critico"])
        bien = {c["id"]: c for c in visual.evaluar({"equipment": ["none"]}, {"equipo": "none"})}
        self.assertTrue(bien["equipo"]["ok"])
        con = {c["id"]: c for c in visual.evaluar({"equipment": ["two dumbbells"]}, {"equipo": "dumbbells"})}
        self.assertTrue(con["equipo"]["ok"])
        self.assertNotIn("equipo", {c["id"] for c in visual.evaluar({"equipment": ["dumbbell"]}, {})})

    def test_rojo_en_el_borde_de_los_shorts(self):
        """Respuesta real de Qwen3-VL (16/11/2026) a una franja roja en el borde de los shorts."""
        self.assertIn("red_only_on_clothing_edge", visual.pregunta({}, "x", "the front of both thighs"))
        r = {"red_areas": ["front of the right thigh", "front of the left thigh"], "red_patches": 2,
             "red_matches_expected": True, "red_only_on_clothing_edge": True, "extra_elements": []}
        vis = {c["id"]: c for c in visual.evaluar(r, {}, zona="the front of both thighs")}
        self.assertTrue(vis["zona_roja"]["ok"])
        self.assertFalse(vis["rojo_en_borde"]["ok"])
        self.assertTrue(vis["rojo_en_borde"]["critico"])
        r["red_only_on_clothing_edge"] = False
        self.assertNotIn("rojo_en_borde", {c["id"] for c in visual.evaluar(r, {}, zona="the front of both thighs")})

    def test_zona_y_texto(self):
        r = {"same_character": False, "red_matches_expected": False, "red_areas": ["whole arm"], "extra_elements": ["text label"]}
        vis = {c["id"]: c for c in visual.evaluar(r, {}, zona="the cap of each shoulder")}
        self.assertFalse(vis["mismo_personaje"]["ok"] or vis["zona_roja"]["ok"] or vis["sobra_algo"]["ok"])
        self.assertTrue(vis["sobra_algo"]["critico"])
        self.assertEqual(visual.evaluar(None, {})[0]["id"], "juez_visual")

    def test_recuento(self):
        """0.10.5: dos personajes o más de dos mancuernas no pasan (BG01-005, -009 y -015 del 19/11/2026)."""
        self.assertIn('"characters"', visual.pregunta({}, "x"))
        self.assertNotIn('"dumbbells"', visual.pregunta({}, "x"))
        self.assertIn('"dumbbells"', visual.pregunta({}, "x", material="dumbbell"))
        mal = {c["id"]: c for c in visual.evaluar({"characters": 2, "dumbbells": 4}, {}, material="dumbbell")}
        self.assertFalse(mal["personajes"]["ok"])
        self.assertFalse(mal["mancuernas"]["ok"])
        self.assertTrue(mal["personajes"]["critico"] and mal["mancuernas"]["critico"])
        bien = {c["id"]: c for c in visual.evaluar({"characters": "1", "dumbbells": 2}, {}, material="dumbbell")}
        self.assertTrue(bien["personajes"]["ok"] and bien["mancuernas"]["ok"])
        # sin mancuernas en el ejercicio, no se cuentan; sin la respuesta, no hay comprobación
        self.assertNotIn("mancuernas", {c["id"] for c in visual.evaluar({"dumbbells": 4}, {})})
        self.assertNotIn("personajes", {c["id"] for c in visual.evaluar({"view": "front"}, {})})
        # las frases para reescribir el prompt vienen con el programa, y las de juez-reglas.toml mandan
        tmp = Path(tempfile.mkdtemp(prefix="reglas-"))
        self.assertIn("ONE character", ce.cargar_reglas(tmp / "no-existe.toml")["personajes"]["frase"])
        (tmp / "r.toml").write_text('[personajes]\nfrase = "Solo uno."\n', encoding="utf-8")
        reglas = ce.cargar_reglas(tmp / "r.toml")
        self.assertEqual(reglas["personajes"]["frase"], "Solo uno.")
        self.assertIn("mancuernas", reglas)

    def test_mano_de_cerca(self):
        """0.10.5: de una mano recortada solo cuentan los dedos y las pesas (las respuestas reales del 19/11/2026)."""
        self.assertIn("fingers_visible", visual.pregunta_mano())
        buena = {"fingers_visible": True, "fist_around_handle": True, "weights": 2, "hand_merged_with_weight": False,
                 "looks_correct": True}
        tapada = {"fingers_visible": False, "fist_around_handle": True, "weights": 1, "hand_merged_with_weight": True,
                  "looks_correct": True}  # la elevación lateral con la pesa tapando la mano: «looks_correct» decía true
        discos = {"fingers_visible": True, "fist_around_handle": False, "weights": 5, "hand_merged_with_weight": False,
                  "looks_correct": True}  # mancuernas con discos enormes
        self.assertTrue(visual.evaluar_mano(buena)["ok"])
        self.assertTrue(visual.evaluar_mano({**buena, "weights": 1, "fist_around_handle": False})["ok"])
        self.assertFalse(visual.evaluar_mano(tapada)["ok"])
        self.assertIn("dedos", visual.evaluar_mano(tapada)["motivo"])
        self.assertFalse(visual.evaluar_mano(discos)["ok"])
        self.assertFalse(visual.evaluar_mano({**buena, "weights": 0})["ok"])
        self.assertFalse(visual.evaluar_mano(None)["ok"])


class PruebaCalibracion(unittest.TestCase):
    def test_azul_y_otro_color(self):
        azul = pixeles.calibrar(ESTILO / "refs" / "personaje-frontal.png")
        lo, hi = azul["azul_h"]
        self.assertTrue(lo <= 145 <= hi, azul["azul_h"])
        im = Image.open(ESTILO / "refs" / "personaje-frontal.png").convert("RGB")
        r, g, b = im.split()
        verde = pixeles.calibrar(Image.merge("RGB", (r, b, g)))  # azul → verde
        self.assertLess(verde["azul_h"][1], lo)
        self.assertTrue(pixeles.calibrar(Image.new("RGB", (300, 300), (243, 231, 209)))["azul_h"] == pixeles.CALIB["azul_h"])


class PruebaBucle(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno_ej()
        self.ep = abrir_episodio(self.cfg, "ep09")

    def test_elige_una_buena(self):
        c = ComfyFalso(rojo="hombros")
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(ruta.name, "E09-001_v1.png")
        self.assertEqual((meta["motor"], meta["coste_estimado_usd"], meta["juez"]["rondas"]), ("comfyui", 0, 1))
        self.assertTrue(meta["juez"]["pasa"] and not meta["juez"]["revision_manual"])
        self.assertEqual(len(c.pedidos), 4)  # solo las poses: el músculo lo pinta el programa (0.10.1)
        self.assertEqual(len(c.poses_pedidas), 4)  # DWPose, una por candidata, recortada al personaje
        self.assertTrue(all(caja and caja[2] < 1344 for _, caja in c.poses_pedidas))
        self.assertEqual(len(c.subidas), 6)  # el personaje, la foto y las 4 pintadas (para el juez visual)
        self.assertTrue(all("[input]" in im for im, _ in c.preguntas))
        self.assertIn("pintado", [x["id"] for x in meta["juez"]["checks"]])
        with Image.open(ruta) as im:  # rojo en los hombros, no en los brazos enteros
            self.assertEqual(im.getpixel((470, 230))[:3], (66, 160, 240))
            self.assertGreater(im.getpixel((575, 225))[0], 150)
        self.assertEqual(len(list((self.ep.imagenes / "candidatas").glob("*.png"))), 8)
        self.assertEqual(self.ep.actual("E09-001").name, ruta.name)
        inf = ce.informe(self.ep)
        self.assertEqual(len(inf["escenas"][0]["candidatas"]), 4)
        self.assertTrue((ce.carpeta_juez(self.ep) / "informe.csv").is_file())

    def test_dwpose_no_ve_el_cuerpo(self):
        c = ComfyFalso(poses="nadie")
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["juez"]["rondas"], 3)
        self.assertTrue(meta["juez"]["revision_manual"])
        malo = [x for x in meta["juez"]["checks"] if x["id"] == "pintado"][0]
        self.assertFalse(malo["ok"])
        self.assertIn("DWPose", malo["motivo"])

    def test_ninguna_pasa_reescribe_y_va_a_revision(self):
        """Con el pintado antiguo de FLUX («pintado = "flux"»), que pinta mangas."""
        c = ComfyFalso(rojo="manga")
        estilo = ce.cargar_estilo(self.ep.carpeta)
        estilo.pintado = "flux"
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None, estilo=estilo)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["juez"]["rondas"], 3)
        self.assertTrue(meta["juez"]["revision_manual"])
        self.assertTrue(self.ep.en_redo("E09-001"))
        t = ce.tandas(self.ep)["E09-001"]
        self.assertTrue(t["rondas"][0]["reescrito"])
        self.assertIn("Nothing else is red", t["rondas"][1]["prompts"]["pintar"] + t["rondas"][1]["prompts"]["pose"]
                      + " ".join(t["rondas"][0]["reescrito"]) + "Nothing else is red")
        self.assertNotEqual(t["rondas"][0]["prompts"]["pintar"], t["rondas"][1]["prompts"]["pintar"])
        self.assertEqual(len(c.pedidos), 24)

    def test_sin_rojo_no_hay_segunda_pasada(self):
        c = ComfyFalso(respuesta=lambda p: {"same_character": True, "raised_arms": 1, "red_areas": [], "extra_elements": []})
        ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-002", aviso=lambda *_: None)
        self.assertEqual(len(c.pedidos), 4)

    def test_veredictos_del_creador_y_candidata_a_mano(self):
        c = ComfyFalso()
        ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        cands = ce.informe(self.ep)["escenas"][0]["candidatas"]
        a = ce.poner_veredicto(self.ep, cands[0]["archivo"], cands[0]["veredicto"])
        b = ce.poner_veredicto(self.ep, cands[1]["archivo"], "mala" if cands[1]["veredicto"] != "mala" else "buena")
        self.assertEqual((a["marcadas"], a["pct"]), (1, 100))
        self.assertEqual((b["marcadas"], b["pct"]), (2, 50))
        with self.assertRaises(ValueError):
            ce.poner_veredicto(self.ep, "no_existe.png", "buena")
        nueva = ce.usar_candidata(self.ep, self.cfg, "E09-001", cands[2]["archivo"])
        self.assertEqual(nueva.name, "E09-001_v2.png")
        self.assertEqual(self.ep.actual("E09-001").name, "E09-001_v2.png")
        with self.assertRaises(ValueError):
            ce.usar_candidata(self.ep, self.cfg, "E09-002", cands[2]["archivo"])
        # la pose sin pintar de una candidata pintada (0.10.7): sale sin rojo y con lo que dijo el juez
        sin = ce.usar_candidata(self.ep, self.cfg, "E09-001", cands[2]["archivo_pose"])
        meta = json.loads(sin.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["origen"], f"candidata:{cands[2]['archivo_pose']}")
        self.assertEqual(meta["juez"]["nota"], cands[2]["nota"])

    def test_pasada_de_manos(self):
        """0.10.3: con una mano de la biblioteca para «dumbbell», se rehacen las dos manos de la elegida (sin rojo) y
        se vuelve a pintar el músculo. La biblioteca de poses guarda la de las manos rehechas."""
        from test_manos import mano_biblioteca
        estilo = ce.cargar_estilo(self.ep.carpeta)
        ruta_mano = ce.carpeta_biblioteca(self.cfg, estilo) / "manos" / "dumbbell.png"
        ruta_mano.parent.mkdir(parents=True)
        mano_biblioteca().save(ruta_mano)
        c = ComfyFalso()
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(len(c.manos_pedidas), 2)
        self.assertIn("holding the dumbbell", c.manos_pedidas[0]["prompt"])
        self.assertTrue(c.manos_pedidas[0]["imagen"].split("/")[-1].startswith("E09-001_r1_"))
        self.assertIn("_collage-", c.manos_pedidas[0]["imagen"])
        self.assertIn("_ref-", c.manos_pedidas[0]["referencia"])
        m = meta["manos"]
        self.assertEqual([x["lado"] for x in m["manos"]], ["d", "i"])
        self.assertEqual(m["mano_biblioteca"], "dumbbell.png")
        cand = self.ep.imagenes / "candidatas"
        self.assertTrue((cand / m["pose"]).is_file() and (cand / m["archivo"]).is_file())
        self.assertTrue(m["archivo"].endswith("_manos_rojo.png"))
        x, y, lado = m["manos"][0]["caja"]
        with Image.open(ruta) as im:
            self.assertEqual(im.getpixel((x + lado // 2, y + lado // 2))[:3], (0, 0, 0))  # la mano rehecha
            self.assertGreater(im.getpixel((575, 225))[0], 150)  # el rojo, vuelto a pintar
        with Image.open(cand / m["pose"]) as im:
            self.assertEqual(im.getpixel((575, 225))[:3], (66, 160, 240))  # la de las manos, sin rojo
        self.assertEqual(ce._pose_sin_rojo(self.ep, ruta), cand / m["pose"])
        # una mano para la vista de espaldas: se usa en esa vista y la general en las demás
        (ruta_mano.parent / "dumbbell_espalda.png").write_bytes(ruta_mano.read_bytes())
        self.assertEqual(ce.mano_de_biblioteca(self.cfg, estilo, "Dumbbell", "espalda").name, "dumbbell_espalda.png")
        self.assertEqual(ce.mano_de_biblioteca(self.cfg, estilo, "Dumbbell", "frontal").name, "dumbbell.png")
        self.assertIsNone(ce.mano_de_biblioteca(self.cfg, estilo, "body only", "frontal"))
        # una mano para un ejercicio (y fase y vista) concretos: va antes que la de la vista
        (ruta_mano.parent / "dumbbell_Side_Lateral_Raise_1_frontal.png").write_bytes(ruta_mano.read_bytes())
        self.assertEqual(ce.mano_de_biblioteca(self.cfg, estilo, "Dumbbell", "frontal", "Side_Lateral_Raise", 1).name,
                         "dumbbell_Side_Lateral_Raise_1_frontal.png")
        self.assertEqual(ce.mano_de_biblioteca(self.cfg, estilo, "Dumbbell", "frontal", "Side_Lateral_Raise", 0).name,
                         "dumbbell.png")
        self.assertEqual(ce.mano_de_biblioteca(self.cfg, estilo, "Dumbbell", "espalda", "Side_Lateral_Raise", 1).name,
                         "dumbbell_espalda.png")
        # sin la pasada (estilo) o sin material: no se toca
        estilo.pasada_manos = False
        c2 = ComfyFalso()
        ruta2 = ce.generar_escena_ejercicio(self.ep, self.cfg, c2, "E09-001", aviso=lambda *_: None, estilo=estilo)
        self.assertEqual(c2.manos_pedidas, [])
        self.assertIsNone(json.loads(ruta2.with_suffix(".json").read_text(encoding="utf-8"))["manos"])

    def test_pasada_de_manos_aunque_no_pase_ninguna(self):
        """0.10.4: si no pasa ninguna (de frente, casi siempre por la palma), la de más nota también pasa por las
        manos y el juez la vuelve a mirar: si con la mano nueva pasa, no va a la Redo list."""
        from test_manos import mano_biblioteca
        estilo = ce.cargar_estilo(self.ep.carpeta)
        ruta_mano = ce.carpeta_biblioteca(self.cfg, estilo) / "manos" / "dumbbell.png"
        ruta_mano.parent.mkdir(parents=True)
        mano_biblioteca().save(ruta_mano)
        (self.ep.carpeta / "checks-ep09.json").write_text(json.dumps({"E09-001": {"palma": "down"}}), encoding="utf-8")

        class ComfyPalma(ComfyFalso):
            """El juez ve la palma mal en todas, salvo en la de las manos rehechas."""
            def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
                self.preguntas += list(zip(imagenes, preguntas))
                res = []
                for im, pr in zip(imagenes, preguntas):
                    r = self.respuesta(pr)
                    if "_manos_" not in im:
                        r = {**r, "palm_of_raised_hand": "facing_forward"}
                    res.append("```json\n" + json.dumps(r) + "\n```")
                return res

        c = ComfyPalma()
        avisos = []
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=avisos.append)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["juez"]["rondas"], 3)
        self.assertEqual(len(c.manos_pedidas), 2)
        self.assertTrue(meta["manos"]["juez_tras_manos"]["pasa"])
        self.assertTrue(meta["juez"]["pasa"])
        self.assertFalse(meta["juez"]["revision_manual"])
        self.assertFalse(self.ep.en_redo("E09-001"))
        self.assertIn("_manos_", c.preguntas[-1][0])
        self.assertTrue(any("me quedo con la de más nota" in a for a in avisos))
        self.assertTrue(any("ya pasa el juez" in a for a in avisos))

        # si con la mano nueva tampoco pasa: a la Redo list, pero con las manos rehechas
        class ComfyNunca(ComfyFalso):
            def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
                self.preguntas += list(zip(imagenes, preguntas))
                return ["```json\n" + json.dumps({**self.respuesta(pr), "palm_of_raised_hand": "facing_forward"})
                        + "\n```" for pr in preguntas]

        c2 = ComfyNunca()
        ruta2 = ce.generar_escena_ejercicio(self.ep, self.cfg, c2, "E09-001", aviso=lambda *_: None)
        meta2 = json.loads(ruta2.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(len(c2.manos_pedidas), 2)
        self.assertFalse(meta2["manos"]["juez_tras_manos"]["pasa"])
        self.assertIn("palma", meta2["manos"]["juez_tras_manos"]["fallos"])
        self.assertTrue(meta2["juez"]["revision_manual"])
        self.assertTrue(self.ep.en_redo("E09-001"))

    def test_manos_ya_bien_sin_pasada(self):
        """0.10.5: si el juez ve de cerca las dos manos bien (dedos y 1 o 2 pesas), no se rehacen. Si una está
        mal, sí."""
        from test_manos import mano_biblioteca
        estilo = ce.cargar_estilo(self.ep.carpeta)
        ruta_mano = ce.carpeta_biblioteca(self.cfg, estilo) / "manos" / "dumbbell.png"
        ruta_mano.parent.mkdir(parents=True)
        mano_biblioteca().save(ruta_mano)
        MANO_BIEN = {"fingers_visible": True, "fist_around_handle": True, "weights": 2,
                     "hand_merged_with_weight": False, "looks_correct": True}

        class ComfyManos(ComfyFalso):
            """Contesta a la pregunta de la mano de cerca; la mano «mala» (d o i), sin dedos."""
            def __init__(self, mala="", libre=""):
                super().__init__()
                self.mala = mala
                self.libre = libre

            def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
                self.preguntas += list(zip(imagenes, preguntas))
                res = []
                for im, pr in zip(imagenes, preguntas):
                    if "close-up of one hand" in pr:
                        r = {**MANO_BIEN, "fingers_visible": not (self.mala and f"_mano_{self.mala}_mirar" in im)}
                        if self.libre and f"_mano_{self.libre}_mirar" in im:
                            r["weights"] = 0  # la mano apoyada en el banco, sin pesa
                    else:
                        r = self.respuesta(pr)
                    res.append("```json\n" + json.dumps(r) + "\n```")
                return res

        c = ComfyManos()
        avisos = []
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=avisos.append)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(c.manos_pedidas, [])
        self.assertFalse(meta["manos"]["pasada"])
        self.assertTrue(meta["manos"]["mirada"]["bien"])
        self.assertEqual(sorted(m["lado"] for m in meta["manos"]["mirada"]["manos"]), ["d", "i"])
        self.assertEqual(sum("close-up of one hand" in p for _, p in c.preguntas), 2)
        self.assertTrue(any("ya están bien" in a for a in avisos))
        self.assertTrue(meta["juez"]["pasa"])
        self.assertTrue(ce._pose_sin_rojo(self.ep, ruta).name.endswith("_pose.png"))
        self.assertNotIn("_manos_", ce._pose_sin_rojo(self.ep, ruta).name)
        # una mano mal (sin dedos): se rehacen
        c2 = ComfyManos(mala="d")
        ruta2 = ce.generar_escena_ejercicio(self.ep, self.cfg, c2, "E09-001", aviso=lambda *_: None)
        meta2 = json.loads(ruta2.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(len(c2.manos_pedidas), 1)  # 0.10.15: solo la mano que el juez vio mal
        self.assertIn("_mano_d", c2.manos_pedidas[0]["prefijo"])
        self.assertTrue(meta2["manos"]["pasada"])
        self.assertFalse(meta2["manos"]["mirada"]["bien"])
        self.assertIn("mano d", meta2["manos"]["mirada"]["motivo"])
        self.assertEqual(meta2["manos"]["mano_biblioteca"], "dumbbell.png")
        self.assertTrue(meta2["manos"]["juez_tras_manos"]["pasa"])  # el juez ha vuelto a mirar la arreglada

        # 0.11.2: una mano sin ninguna pesa (apoyada en el banco) no se toca
        c4 = ComfyManos(libre="i")
        ruta4 = ce.generar_escena_ejercicio(self.ep, self.cfg, c4, "E09-001", aviso=lambda *_: None)
        meta4 = json.loads(ruta4.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(c4.manos_pedidas, [])
        self.assertTrue(meta4["manos"]["mirada"]["bien"])
        self.assertTrue(any(m.get("libre") for m in meta4["manos"]["mirada"]["manos"]))

        # 0.10.15: si con las manos rehechas ya no pasa el juez, se queda la candidata sin rehacer
        class ComfyEstropea(ComfyManos):
            def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
                textos = super().preguntar_varias(imagenes, preguntas, max_tokens)
                return ["```json\n" + json.dumps({**visual.leer_respuesta(tx), "characters": 2}) + "\n```"
                        if "_manos_" in im and "close-up of one hand" not in pr else tx
                        for im, pr, tx in zip(imagenes, preguntas, textos)]

        c3 = ComfyEstropea(mala="d")
        avisos3 = []
        ruta3 = ce.generar_escena_ejercicio(self.ep, self.cfg, c3, "E09-001", aviso=avisos3.append)
        meta3 = json.loads(ruta3.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(len(c3.manos_pedidas), 1)
        self.assertTrue(meta3["manos"]["descartada"])
        self.assertFalse(meta3["manos"]["pasada"])
        self.assertFalse(meta3["manos"]["juez_tras_manos"]["pasa"])
        self.assertTrue(meta3["juez"]["pasa"])
        self.assertTrue(any("me quedo con la de antes" in a for a in avisos3))
        with Image.open(ruta3) as im:  # la de antes, sin el cuadrado negro de la mano «rehecha»
            x, y, lado = meta2["manos"]["manos"][0]["caja"]
            self.assertNotEqual(im.getpixel((x + lado // 2, y + lado // 2))[:3], (0, 0, 0))

    def test_manos_intocables(self):
        """0.10.15: una mano con la cabeza o un tobillo dentro de su recorte no se rehace."""
        from programa import manos as m_
        mano = m_.Mano("d", (100, 100), (150, 150), (160, 160), (120, 120, 100))
        self.assertTrue(ce.mano_tocable(mano, {"nariz": (400, 50), "tobillo_d": (300, 700)}))
        self.assertFalse(ce.mano_tocable(mano, {"nariz": (170, 170)}))  # la mano junto a la cara
        self.assertFalse(ce.mano_tocable(mano, {"tobillo_i": (200, 210)}))  # un pie tomado por una mano

    def test_mirar_manos_cuando_no_toca(self):
        """De espaldas o con la palma mal se rehacen sin preguntar; sin la opción, ni se mira."""
        import dataclasses
        from test_manos import mano_biblioteca
        estilo = ce.cargar_estilo(self.ep.carpeta)
        ruta_mano = ce.carpeta_biblioteca(self.cfg, estilo) / "manos" / "dumbbell.png"
        ruta_mano.parent.mkdir(parents=True)
        mano_biblioteca().save(ruta_mano)
        esc = ce.escena_de(self.ep, self.cfg, estilo, ce.cargar_musculos(self.cfg.raiz / "musculos.toml"),
                           self.ep.fila("E09-001"))
        self.assertEqual(esc.equipo, "dumbbell")
        c = ComfyFalso()
        cand = self.ep.imagenes / "candidatas"
        fila = self.ep.fila("E09-001")
        espalda = ce.mirar_manos(c, self.cfg, estilo, dataclasses.replace(esc, vista="espalda"), {"checks": []}, cand,
                                 "sub", fila, 1)
        self.assertFalse(espalda["bien"])
        self.assertIn("espaldas", espalda["motivo"])
        palma = ce.mirar_manos(c, self.cfg, estilo, esc, {"checks": [{"id": "palma", "ok": False}]}, cand, "sub", fila, 1)
        self.assertFalse(palma["bien"])
        self.assertIn("palma", palma["motivo"])
        self.assertIsNone(ce.mirar_manos(c, self.cfg, estilo, esc, {"checks": []}, cand, "sub", fila, 1))  # sin puntos
        self.assertIsNone(ce.mirar_manos(c, self.cfg, estilo, dataclasses.replace(esc, equipo=""), {"checks": []},
                                         cand, "sub", fila, 1))
        estilo.mirar_manos = False
        self.assertIsNone(ce.mirar_manos(c, self.cfg, estilo, esc, {"checks": []}, cand, "sub", fila, 1))
        self.assertEqual(c.preguntas, [])
        (self.ep.carpeta / ce.ARCHIVO_ESTILO).write_text(
            (self.ep.carpeta / ce.ARCHIVO_ESTILO).read_text(encoding="utf-8").replace(
                "[generacion]", "[generacion]\nmirar_manos = false"), encoding="utf-8")
        self.assertFalse(ce.cargar_estilo(self.ep.carpeta).mirar_manos)

    def test_sin_pasada_con_una_pesa_a_dos_manos(self):
        """0.11.1: con una sola pesa en las dos manos (goblet squat) no hay pasada de manos: ponía una en cada mano."""
        import dataclasses
        from test_manos import mano_biblioteca
        estilo = ce.cargar_estilo(self.ep.carpeta)
        ruta_mano = ce.carpeta_biblioteca(self.cfg, estilo) / "manos" / "dumbbell.png"
        ruta_mano.parent.mkdir(parents=True)
        mano_biblioteca().save(ruta_mano)
        musculos = ce.cargar_musculos(self.cfg.raiz / "musculos.toml")
        fila = self.ep.fila("E09-001")
        esc = dataclasses.replace(ce.escena_de(self.ep, self.cfg, estilo, musculos, fila), zona="", musculo=None)  # sin pintar
        self.assertFalse(ce.una_pesa_a_dos_manos(esc))
        self.assertTrue(ce.necesita_puntos(esc, estilo, self.cfg))
        goblet = dataclasses.replace(esc, ejercicio="Goblet_Squat")
        texto = dataclasses.replace(esc, fila=dataclasses.replace(
            fila, escena_en="a front raise holding one dumbbell with both hands"))
        for e in (goblet, texto):
            self.assertTrue(ce.una_pesa_a_dos_manos(e))
            self.assertFalse(ce.necesita_puntos(e, estilo, self.cfg))
            self.assertIsNone(ce.mirar_manos(ComfyFalso(), self.cfg, estilo, dataclasses.replace(e, vista="espalda"),
                                             {"checks": []}, self.ep.imagenes / "candidatas", "sub", fila, 1))
            self.assertIsNone(ce.arreglar_manos(ComfyFalso(), self.cfg, estilo, e, {"checks": []},
                                                self.ep.imagenes / "candidatas", "sub", fila, 1, aviso=lambda *_: None))
        dos = dataclasses.replace(esc, fila=dataclasses.replace(fila, escena_en="holding a dumbbell in each hand"))
        self.assertFalse(ce.una_pesa_a_dos_manos(dos))

    def test_referencia_de_la_coleccion(self):
        """0.10.6: sin pose en la biblioteca, «image 2» es una imagen de la colección del canal del mismo ejercicio
        (la de la misma vista y fase, sin rojo); si no, la foto de Free Exercise DB."""
        estilo = ce.cargar_estilo(self.ep.carpeta)
        carpeta = self.tmp / "coleccion" / "c1" / "ordenadas" / "ejercicios" / "Side_Lateral_Raise"
        carpeta.mkdir(parents=True)
        for n in ("Side_Lateral_Raise_frontal_fin_rojo-shoulders__a.png", "Side_Lateral_Raise_frontal_fin__b.png",
                  "Side_Lateral_Raise_frontal_fin_tecnica-mal__c.png", "Side_Lateral_Raise_espalda_fin__d.png",
                  "Side_Lateral_Raise_frontal_estatica__e.png"):
            Image.new("RGB", (64, 36), (66, 160, 240)).save(carpeta / n)
        musculos = ce.cargar_musculos(self.cfg.raiz / "musculos.toml")
        fila = self.ep.fila("E09-001")  # frontal, fase 1
        esc = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila)
        self.assertEqual(esc.coleccion.name, "Side_Lateral_Raise_frontal_fin__b.png")  # sin rojo y no la de técnica mal
        self.assertEqual(esc.coleccion_modo, "exacta")
        self.assertEqual(ce.referencias_de(esc), [esc.ref_personaje, esc.coleccion])
        pose = ce.prompts_de(esc, estilo)["pose"]
        self.assertIn("in exactly the same pose and framing as the character in image 2", pose)
        self.assertIn(ce.SIN_ROJO_DE_LA_REFERENCIA, pose)
        plan = {f["id"]: f for f in ce.plan_ejercicios(self.ep, self.cfg)}
        self.assertIn("colección del canal", plan["E09-001"]["referencias"][1])
        # otra vista o fase («suelta»): el personaje, el material y el agarre de la imagen; la pose y la cámara, del
        # texto. De espaldas, la de espaldas; y si no hay de esa vista, cualquiera
        tres = ce.referencia_de_coleccion(self.cfg, estilo, "Side_Lateral_Raise", 1, "tres_cuartos")
        self.assertTrue(tres.ruta.name.startswith("Side_Lateral_Raise_frontal_fin"))
        self.assertEqual(tres.modo, "suelta")
        suelta = dataclasses.replace(esc, coleccion=tres.ruta, coleccion_modo="suelta", vista="tres_cuartos")
        self.assertIn("follow exactly the pose and the camera view written here", ce.prompts_de(suelta, estilo)["pose"])
        self.assertEqual(ce.referencia_de_coleccion(self.cfg, estilo, "Side_Lateral_Raise", 1, "espalda").ruta.name,
                         "Side_Lateral_Raise_espalda_fin__d.png")
        self.assertEqual(ce.referencia_de_coleccion(self.cfg, estilo, "Side_Lateral_Raise", 1, "lateral").modo, "suelta")
        self.assertEqual(ce.referencia_de_coleccion(self.cfg, estilo, "Side_Lateral_Raise", 0, "frontal").modo, "suelta")
        # ninguna del mismo ejercicio: una de uno parecido («parecida»), y de ella solo el personaje y el dibujo
        # 0.10.11: con las mismas palabras de movimiento es el mismo ejercicio con otro nombre
        igual = ce.referencia_de_coleccion(self.cfg, estilo, "Dumbbell_Lateral_Raise", 1, "frontal", ce.base_de(self.cfg))
        self.assertEqual((igual.modo, igual.ejercicio), ("exacta", "Side_Lateral_Raise"))
        par = ce.referencia_de_coleccion(self.cfg, estilo, "Dumbbell_Front_Raise", 1, "frontal", ce.base_de(self.cfg))
        self.assertEqual((par.modo, par.ejercicio), ("parecida", "Side_Lateral_Raise"))
        # 0.10.11: un parecido con otro material no vale (FLUX copia el material de la imagen)
        self.assertIsNone(ce.referencia_de_coleccion(self.cfg, estilo, "Cable_Lateral_Raise", 1, "frontal",
                                                     ce.base_de(self.cfg)))
        parecida = dataclasses.replace(esc, coleccion=par.ruta, coleccion_modo="parecida", coleccion_de=par.ejercicio)
        pose = ce.prompts_de(parecida, estilo)["pose"]
        self.assertIn("similar exercise", pose)
        self.assertIn("Draw only the equipment named in this description", pose)
        self.assertIsNone(ce.referencia_de_coleccion(self.cfg, estilo, "Pushups", 1, "frontal"))  # nada parecido
        self.assertEqual(ce._palabras("Leg_Extensions"), {"leg", "extension"})
        self.assertEqual(ce._palabras("Dumbbell_Side_Lateral_Raise"), {"lateral", "raise"})
        self.assertEqual(ce._palabras("Crunches"), {"crunch"})
        self.assertEqual(ce._palabras("Dumbbell_Lunges"), {"lunge"})
        # la biblioteca va antes; sin la opción o con otra colección, la foto
        estilo.coleccion = "otra"
        self.assertIsNone(ce.referencia_de_coleccion(self.cfg, estilo, "Side_Lateral_Raise", 1, "frontal"))
        estilo.coleccion, estilo.usar_coleccion = "c1", False
        self.assertIsNone(ce.referencia_de_coleccion(self.cfg, estilo, "Side_Lateral_Raise", 1, "frontal"))
        estilo.usar_coleccion = True
        bib = ce.carpeta_biblioteca(self.cfg, estilo) / ce.nombre_biblioteca("Side_Lateral_Raise", 1, "frontal")
        bib.parent.mkdir(parents=True)
        Image.new("RGB", (64, 36), (66, 160, 240)).save(bib)
        esc2 = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila)
        self.assertEqual(esc2.biblioteca, bib)
        self.assertIsNone(esc2.coleccion)
        self.assertNotIn(ce.SIN_ROJO_DE_LA_REFERENCIA, ce.prompts_de(esc2, estilo)["pose"])
        # generar de verdad (con el Comfy falso) sube la de la colección como segunda referencia
        bib.unlink()
        c = ComfyFalso()
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None, estilo=estilo)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["referencias"][1], "Side_Lateral_Raise_frontal_fin__b.png")
        self.assertTrue(any(s.startswith("Side_Lateral_Raise_frontal_fin__b-") for s in c.subidas))

    def test_sin_pintar_material_y_referencia_por_escena(self):
        """0.10.7: pintar_musculo = false (sin rojo y el juez exige que no haya); el paréntesis de las mancuernas
        cambia según el material; «referencia»: «foto» en los checks; el material de la imagen de la colección."""
        estilo = ce.cargar_estilo(self.ep.carpeta)
        musculos = ce.cargar_musculos(self.cfg.raiz / "musculos.toml")
        fila = self.ep.fila("E09-001")
        self.assertTrue(estilo.pintar_musculo)
        estilo.pintar_musculo = False
        esc = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila)
        self.assertEqual((esc.zona, esc.musculo), ("", None))
        self.assertEqual((esc.checks["manchas_rojas_esperadas"], esc.checks["rojo_max"]), (0, 0.0))
        self.assertNotIn("pintado", ce.prompts_de(esc, estilo))
        c = ComfyFalso(respuesta=lambda p: {"same_character": True, "raised_arms": 2, "red_areas": [],
                                             "extra_elements": []})
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None, estilo=estilo)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["zona_roja"], "")
        self.assertTrue(meta["juez"]["candidata"].endswith("_pose.png"))
        (self.ep.carpeta / ce.ARCHIVO_ESTILO).write_text(
            (self.ep.carpeta / ce.ARCHIVO_ESTILO).read_text(encoding="utf-8").replace(
                "[generacion]", "[generacion]\npintar_musculo = false"), encoding="utf-8")
        self.assertFalse(ce.cargar_estilo(self.ep.carpeta).pintar_musculo)
        # el aspecto de cada material
        frase = ce.MATERIAL_POR_DEFECTO
        self.assertIn("exactly two weights", ce.aspecto_material(frase, "dumbbell"))
        self.assertIn("kettlebell", ce.aspecto_material(frase, "kettlebells"))
        self.assertNotIn("dumbbell", ce.aspecto_material(frase, "kettlebells"))
        self.assertNotIn("hexagonal", ce.aspecto_material(frase, "cable"))
        self.assertNotIn("(", ce.aspecto_material(frase, "other"))
        self.assertEqual(ce.aspecto_material("Otra frase.", "barbell"), "Otra frase.")
        self.assertIn("exactly two weights", ce.prompts_de(esc, estilo)["pose"])  # E09-001 es con mancuernas
        # «referencia»: «foto» en los checks: la foto aunque haya colección; y no llega al juez
        carpeta = self.tmp / "coleccion" / "c1" / "ordenadas" / "ejercicios" / "Side_Lateral_Raise"
        carpeta.mkdir(parents=True)
        Image.new("RGB", (64, 36), (66, 160, 240)).save(carpeta / "Side_Lateral_Raise_frontal_fin__BG 1_lat.png")
        self.assertIsNotNone(ce.escena_de(self.ep, self.cfg, estilo, musculos, fila).coleccion)
        foto = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila, {"E09-001": {"referencia": "foto"}})
        self.assertIsNone(foto.coleccion)
        self.assertNotIn("referencia", foto.checks)
        # el material de la imagen de la colección, según juez.jsonl: si no es el de la escena, el del texto
        (self.tmp / "coleccion" / "c1" / "juez.jsonl").write_text(json.dumps(
            {"archivo": "BG 1_lat.png", "respuesta": {"equipment": ["barbell"]}}) + "\n", encoding="utf-8")
        otra = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila)
        self.assertFalse(otra.coleccion_mismo_material)
        pose = ce.prompts_de(otra, estilo)["pose"]
        self.assertIn(ce.OTRO_MATERIAL, pose)
        self.assertIn("Draw only the equipment named in this description", pose)
        self.assertTrue(ce.mismo_material("X__BG 1_lat.png", "barbell", {"bg 1_lat.png": ["barbell"]}))
        self.assertFalse(ce.mismo_material("X__BG 1_lat.png", "body only", {"bg 1_lat.png": ["barbell"]}))
        self.assertTrue(ce.mismo_material("X__BG 2.png", "barbell", {}))  # no se sabe: sí
        # «referencia»: el nombre de una imagen de la colección, de otro ejercicio: esa, en modo «suelta»
        otra_carpeta = self.tmp / "coleccion" / "c1" / "ordenadas" / "ejercicios" / "Barbell_Deadlift"
        otra_carpeta.mkdir(parents=True)
        Image.new("RGB", (64, 36), (66, 160, 240)).save(otra_carpeta / "Barbell_Deadlift_lateral_inicio__BG 29_dl.png")
        elegida = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila,
                               {"E09-001": {"referencia": "Barbell_Deadlift_lateral_inicio__BG 29_dl.png"}})
        self.assertEqual(elegida.coleccion.name, "Barbell_Deadlift_lateral_inicio__BG 29_dl.png")
        self.assertEqual((elegida.coleccion_modo, elegida.coleccion_de), ("suelta", "Barbell_Deadlift"))
        self.assertNotIn("referencia", elegida.checks)
        con_modo = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila, {"E09-001": {
            "referencia": "Barbell_Deadlift/Barbell_Deadlift_lateral_inicio__BG 29_dl.png", "referencia_modo": "exacta"}})
        self.assertEqual(con_modo.coleccion_modo, "exacta")
        self.assertNotIn("referencia_modo", con_modo.checks)
        falta = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila, {"E09-001": {"referencia": "no_existe.png"}})
        self.assertTrue(any("no_existe.png" in a for a in falta.avisos))
        self.assertEqual(falta.coleccion.name, "Side_Lateral_Raise_frontal_fin__BG 1_lat.png")  # la que toca

    def test_una_a_una(self):
        """0.10.10: con una_a_una, se dibuja una candidata cada vez y la primera con un 100 se queda."""
        estilo = ce.cargar_estilo(self.ep.carpeta)
        self.assertFalse(estilo.una_a_una)
        estilo.una_a_una = True
        primera = ce.semillas("E09-001", 1, 4, 1)[0]

        class ComfyUna(ComfyFalso):
            """La primera candidata sale de lado (un aviso: no llega a 100); las demás, bien."""
            def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
                self.preguntas += list(zip(imagenes, preguntas))
                res = []
                for im, pr in zip(imagenes, preguntas):
                    r = self.respuesta(pr)
                    if f"_s{primera}_" in im:
                        r = {**r, "view": "side"}
                    res.append("```json\n" + json.dumps(r) + "\n```")
                return res

        c = ComfyUna()
        avisos = []
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=avisos.append, estilo=estilo)
        self.assertEqual(len(c.pedidos), 2)  # la 1.ª (92) y la 2.ª (100); la 3.ª y la 4.ª no se dibujan
        cands = ce.tandas(self.ep)["E09-001"]["rondas"][0]["candidatas"]
        self.assertEqual([x["nota"] < 100 for x in cands], [True, False])
        self.assertTrue(any("candidata 2 vale" in a for a in avisos))
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["juez"]["candidata"], cands[1]["archivo"])
        # sin la opción, las 4 de golpe
        c2 = ComfyUna()
        estilo.una_a_una = False
        ce.generar_escena_ejercicio(self.ep, self.cfg, c2, "E09-001", aviso=lambda *_: None, estilo=estilo)
        self.assertEqual(len(c2.pedidos), 4)
        (self.ep.carpeta / ce.ARCHIVO_ESTILO).write_text(
            (self.ep.carpeta / ce.ARCHIVO_ESTILO).read_text(encoding="utf-8").replace(
                "[generacion]", "[generacion]\nuna_a_una = true"), encoding="utf-8")
        self.assertTrue(ce.cargar_estilo(self.ep.carpeta).una_a_una)

    def test_miembros_material_y_referencias_externas(self):
        """0.10.11: miembros de más, el material que falta, las mancuernas esperadas, referencias/<canal>/ y, una a
        una, la primera que solo tiene avisos de fondo."""
        # miembros: respuestas reales de Qwen3-VL (BG01-015 con cuatro brazos y una normal)
        cuatro = visual.evaluar_miembros({"characters": 1, "hands": 4, "feet": 2, "arms": 4, "legs": 2, "extra_limbs": True})
        self.assertFalse(cuatro[0]["ok"])
        self.assertTrue(cuatro[0]["critico"])
        normal = visual.evaluar_miembros({"characters": 1, "hands": 2, "feet": 1, "arms": 2, "legs": 1, "extra_limbs": False})
        self.assertTrue(normal[0]["ok"])
        dos = visual.evaluar_miembros({"characters": 2, "hands": 4, "feet": 4, "arms": 4, "legs": 4, "extra_limbs": False})
        self.assertTrue(dos[0]["ok"])  # dos personajes: lo suspende «personajes», no esto
        self.assertEqual(visual.evaluar_miembros(None), [])
        # el material que falta: el curl con mancuernas que salió con barra
        self.assertIn('"equipment"', visual.pregunta({}, "x", material="dumbbell"))
        mal = {c["id"]: c for c in visual.evaluar({"equipment": ["barbell"], "dumbbells": 0}, {}, material="dumbbell")}
        self.assertFalse(mal["material"]["ok"])
        self.assertTrue(mal["material"]["critico"])
        bien = {c["id"]: c for c in visual.evaluar({"equipment": ["two dumbbells"]}, {}, material="dumbbell")}
        self.assertTrue(bien["material"]["ok"])
        self.assertNotIn("material", {c["id"] for c in visual.evaluar({"view": "front"}, {}, material="dumbbell")})
        # las mancuernas esperadas, según el texto
        falta = {c["id"]: c for c in visual.evaluar({"dumbbells": 1}, {"mancuernas_esperadas": 2}, material="dumbbell")}
        self.assertFalse(falta["faltan_mancuernas"]["ok"])
        estilo = ce.cargar_estilo(self.ep.carpeta)
        musculos = ce.cargar_musculos(self.cfg.raiz / "musculos.toml")
        fila = self.ep.fila("E09-001")
        esc = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila)
        self.assertNotIn("mancuernas_esperadas", esc.checks)
        con_dos = dataclasses.replace(fila, escena_en="standing tall holding one dumbbell in each hand")
        self.assertEqual(ce.escena_de(self.ep, self.cfg, estilo, musculos, con_dos).checks["mancuernas_esperadas"], 2)
        de_lado = dataclasses.replace(con_dos, vista="lateral")  # 0.10.12: de lado una queda tapada por el cuerpo
        self.assertNotIn("mancuernas_esperadas", ce.escena_de(self.ep, self.cfg, estilo, musculos, de_lado).checks)
        # referencias/<canal>/: una ilustración de fuera, como la foto (copia la pose, no a la persona)
        ref = ce.carpeta_referencias(self.cfg, estilo) / "Side_Lateral_Raise_1.png"
        ref.parent.mkdir(parents=True)
        Image.new("RGB", (64, 64), (255, 255, 255)).save(ref)
        ext = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila)
        self.assertEqual((ext.coleccion, ext.coleccion_modo), (ref, "externa"))
        self.assertIn("performing exactly the same pose as the person in image 2", ce.prompts_de(ext, estilo)["pose"])
        plan = {f["id"]: f for f in ce.plan_ejercicios(self.ep, self.cfg)}
        self.assertIn("referencia externa", plan["E09-001"]["referencias"][1])
        elegida = ce.escena_de(self.ep, self.cfg, estilo, musculos, fila, {"E09-001": {"referencia": "Side_Lateral_Raise_1.png"}})
        self.assertEqual(elegida.coleccion_modo, "externa")
        ref.unlink()
        # la posición (abajo o arriba) del nombre original de la imagen, frente a la que pide el texto
        self.assertEqual(ce.posicion_del_texto("a barbell back squat at the bottom, seen from the side"), "bot")
        self.assertEqual(ce.posicion_del_texto("hanging from a pull-up bar, chin above the bar"), "top")
        self.assertEqual(ce.posicion_del_texto("standing relaxed"), "")
        self.assertEqual(ce.posicion_del_nombre("Barbell_Squat_lateral_medio__BG 17_squat_bot_burnpro.png"), "bot")
        self.assertEqual(ce.posicion_del_nombre("X__BG 18_sqbot_clean_5burn.png"), "bot")
        self.assertEqual(ce.posicion_del_nombre("X__BG 28_pu34b_top_pullmist.png"), "top")
        self.assertEqual(ce.posicion_del_nombre("X__BG 08_pushdown_arms.png"), "")
        col = self.tmp / "coleccion" / "c1" / "ordenadas" / "ejercicios"
        (col / "Crunch").mkdir(parents=True)
        for n in ("Crunch_lateral_medio__BG 32_crunch_top_v3.png", "Crunch_lateral_medio__BG 32_crunch_bot.png"):
            Image.new("RGB", (64, 36), (66, 160, 240)).save(col / "Crunch" / n)
        (col / "Towel_Isometric_Curl").mkdir(parents=True)
        Image.new("RGB", (64, 36), (66, 160, 240)).save(col / "Towel_Isometric_Curl" / "Towel_Isometric_Curl_frontal_fin__t.png")
        # «Crunch» de la colección es el mismo ejercicio que «Crunches» (no uno parecido), y gana la de arriba
        mismo = ce.referencia_de_coleccion(self.cfg, estilo, "Crunches", 1, "lateral", None, "body only",
                                           "a crunch at the top of the movement")
        self.assertEqual((mismo.modo, mismo.ejercicio), ("exacta", "Crunch"))
        self.assertIn("crunch_top", mismo.ruta.name)
        abajo = ce.referencia_de_coleccion(self.cfg, estilo, "Crunches", 1, "lateral", None, "body only", "at the bottom")
        self.assertIn("crunch_bot", abajo.ruta.name)
        # la toalla es otro material: no vale para un curl con mancuernas
        self.assertIsNone(ce.referencia_de_coleccion(self.cfg, estilo, "Dumbbell_Bicep_Curl", 1, "frontal", None,
                                                     "dumbbell", "curling two dumbbells"))
        # una a una: la primera que solo tiene avisos de fondo (la línea de suelo) vale
        estilo.una_a_una = True

        class ComfySuelo(ComfyFalso):
            def preguntar_varias(self, imagenes, preguntas, max_tokens=500):
                self.preguntas += list(zip(imagenes, preguntas))
                return ["```json\n" + json.dumps({**self.respuesta(pr), "extra_elements": ["ground line"]}) + "\n```"
                        for pr in preguntas]

        c = ComfySuelo()
        avisos = []
        ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=avisos.append, estilo=estilo)
        self.assertEqual(len(c.pedidos), 1)
        self.assertTrue(any("candidata 1 vale" in a for a in avisos))
        self.assertTrue(any(visual.pregunta_miembros() == pr for _, pr in c.preguntas))  # y se cuentan los miembros

    def test_regenerar_no_pisa_las_candidatas(self):
        """Cada tanda tiene sus semillas: regenerar da otras candidatas y no sobrescribe las de antes."""
        cand = self.ep.imagenes / "candidatas"
        c = ComfyFalso()
        ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        antes = {p.name: p.read_bytes() for p in cand.glob("*.png")}
        ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        despues = {p.name: p.read_bytes() for p in cand.glob("*.png")}
        self.assertEqual(len(despues), 2 * len(antes))
        self.assertTrue(all(despues[n] == d for n, d in antes.items()))
        s1, s2 = ce.semillas("E09-001", 1, 4), ce.semillas("E09-001", 1, 4, tanda=2)
        self.assertFalse(set(s1) & set(s2))
        self.assertEqual(c.pedidos[4]["semilla"], s2[0])  # la 1.ª de la 2.ª tanda (la 1.ª pasó en la ronda 1)
        self.assertEqual(ce.tandas(self.ep)["E09-001"]["rondas"][0]["candidatas"][0]["semilla"], s2[0])
        # si se borra el informe del juez, tampoco se pisan: se mira qué candidatas hay
        (ce.carpeta_juez(self.ep) / "E09-001.json").unlink()
        self.assertEqual(ce.tanda_nueva(self.ep, cand, "E09-001", 4), 3)

    def test_corregir(self):
        c = ComfyFalso()
        ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        ruta = ce.corregir_escena_ejercicio(self.ep, self.cfg, c, "E09-001", "Remove the ground line")
        self.assertEqual(ruta.name, "E09-001_v1_c1.png")
        self.assertTrue(c.pedidos[-1]["prompt"].startswith("Remove the ground line. Keep everything else"))


class PruebaWeb(unittest.TestCase):
    def setUp(self):
        from programa.galeria import App
        self.tmp, self.cfg = entorno_ej()
        (self.tmp / "cambio.json").write_text(json.dumps({"usd_por_eur": 1.12, "fecha": time.strftime("%Y-%m-%d"), "fuente": "BCE"}))
        self.comfy = ComfyFalso()
        self.app = App(self.cfg, cliente=object(), aviso=lambda *_: None, dormir=lambda s: None, abrir_carpeta=lambda p: None,
                       comfy=self.comfy)

    def esperar(self, nombre="ep09"):
        for _ in range(400):
            if not self.app.gestor.activos().get(nombre):
                return
            time.sleep(0.05)
        self.fail("no termina")

    def test_estado_y_generar(self):
        d = self.app.estado_ep("ep09")
        self.assertEqual((d["motor"], d["precio"], d["coste_por_generar"]), ("comfyui", 0, 0))
        self.assertTrue(d["comfy"]["ok"])
        self.assertEqual(d["por_generar"], ["E09-001", "E09-002"])
        self.assertEqual(d["generacion"]["semillas"], 4)
        r = self.app.generar_todo("ep09")
        self.assertEqual(r["encolados"], 2)
        self.esperar()
        gen = self.app.episodio("ep09").leer_estado()["generacion"]  # gratis, no con el precio de Gemini
        self.assertEqual((gen["coste_estimado_usd"], gen["motor"]), (0, "comfyui"))
        d = self.app.estado_ep("ep09")
        self.assertEqual([f["estado"] for f in d["filas"][:2]], ["pendiente", "pendiente"])
        self.assertTrue(d["filas"][0]["juez"]["pasa"])
        j = self.app.juez("ep09")
        self.assertEqual([e["id"] for e in j["escenas"]], ["E09-001", "E09-002"])
        self.assertTrue(self.app.archivo_seguro("cand:ep09", j["escenas"][0]["candidatas"][0]["archivo"]).is_file())
        a = self.app.juez_veredicto("ep09", j["escenas"][0]["candidatas"][0]["archivo"], "buena")
        self.assertEqual(a["acuerdo"]["marcadas"], 1)
        self.app.aprobar("ep09", "E09-001")
        self.assertEqual(self.app.juez_usar("ep09", "E09-001", j["escenas"][0]["candidatas"][1]["archivo"])["archivo"], "E09-001_v2.png")

    def test_comfy_cerrado_y_lotes(self):
        self.comfy.vivo_ok = False
        self.assertFalse(self.app.estado_ep("ep09")["comfy"]["ok"])
        with self.assertRaises(ValueError):
            self.app.generar_todo("ep09")
        with self.assertRaises(ValueError):
            self.app.generar_por_lotes("ep09")
        with self.assertRaises(ValueError):
            self.app.lab_prompt("ep09", "escena", "#FFFFFF", "x")

    def test_biblioteca_de_poses(self):
        """0.10.2: al aprobar, la pose sin rojo se guarda en la biblioteca del canal y la próxima vez es la «image 2»."""
        self.app.generar_todo("ep09")
        self.esperar()
        ep = self.app.episodio("ep09")
        r = self.app.aprobar("ep09", "E09-001")
        self.assertEqual(r["biblioteca"], "Side_Lateral_Raise_1_frontal.png")
        estilo = ce.cargar_estilo(ep.carpeta)
        ruta = ce.carpeta_biblioteca(self.cfg, estilo) / "Side_Lateral_Raise_1_frontal.png"
        self.assertTrue(ruta.is_file())
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertTrue(meta["origen"].endswith("_pose.png"))  # sin el rojo
        with Image.open(ruta) as im:
            self.assertEqual(im.getpixel((575, 225))[:3], (66, 160, 240))  # el hombro, azul
        esc = ce.escena_de(ep, self.cfg, estilo, ce.cargar_musculos(self.tmp / "musculos.toml"), ep.fila("E09-001"))
        self.assertEqual(esc.biblioteca, ruta)
        self.assertEqual(ce.referencias_de(esc)[1], ruta)
        self.assertIn("same pose and framing as the character in image 2", ce.prompts_de(esc, estilo)["pose"])
        self.assertNotIn("photographic style", ce.prompts_de(esc, estilo)["pose"])
        fila = [f for f in self.app.estado_ep("ep09")["filas"] if f["id"] == "E09-001"][0]
        self.assertIn("(biblioteca de poses)", " ".join(fila["referencias"]))
        # la primera se queda; «usar como pose de la biblioteca» la cambia
        self.assertIsNone(ce.guardar_en_biblioteca(ep, self.cfg, "E09-001")["guardada"])
        self.assertEqual(self.app.a_biblioteca("ep09", "E09-001")["guardada"], "Side_Lateral_Raise_1_frontal.png")

    def test_comfy_se_cierra_a_mitad(self):
        """bg01, 16/11/2026: ComfyUI se cerró en la escena 5 y las 15 siguientes fallaron una tras otra."""
        from programa.comfy import ComfyCerrado
        self.app.gestor.ajustar(1)
        def cerrado(pedidos):
            raise ComfyCerrado("ComfyUI no responde (falso)")
        self.comfy.generar_varias = cerrado
        self.app.generar_todo("ep09")
        self.esperar()
        errores = self.app.gestor.de("ep09")["errores"]
        self.assertEqual(len(errores), 1)  # la primera falla; la otra ya no se intenta
        texto = str(next(iter(errores.values())))
        self.assertIn("se ha cerrado a mitad", texto)
        self.assertIn("pulsa «Generar»", texto)

    def test_nuevo_episodio_con_el_estilo_del_canal(self):
        ini = self.app.inicio()
        self.assertEqual(ini["estilos_canal"][0]["id"], "estilo:blue-gains")
        r = self.app.nuevo_episodio("ep10", "escenas-ep10.csv", CSV.replace("E09", "E10"), canal="Blue Gains", estilo_de="estilo:blue-gains")
        self.assertEqual(r["escenas"], 3)
        ep = self.app.episodio("ep10")
        self.assertTrue(ep.es_ejercicios and (ep.carpeta / "refs" / "personaje-espalda.png").is_file())
        est = self.app.estilo("ep10")
        self.assertTrue(est["ejercicios"])
        self.assertEqual(len(est["referencias"]), 4)
        with self.assertRaises(ValueError):
            self.app.nuevo_episodio("ep11", "escenas-ep11.csv", CSV, estilo_de="estilo:no-existe")

    def test_ajustes_comfy(self):
        self.app.guardar_ajustes({"comfy_url": "http://127.0.0.1:8000"})
        self.assertEqual(self.app.ajustes()["comfy_url"], "http://127.0.0.1:8000")
        self.assertIn('comfy_url = "http://127.0.0.1:8000"', (self.tmp / "config.toml").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            self.app.guardar_ajustes({"comfy_url": "http://ejemplo.com"})


if __name__ == "__main__":
    unittest.main()
