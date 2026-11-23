"""El flujo simple de los canales de ejercicios y arreglar una zona (0.12). Sin ComfyUI: ComfyFalso dibuja."""
from __future__ import annotations

import base64
import io
import json
import sys
import time
import unittest
from pathlib import Path

from PIL import Image, ImageChops

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import canal_ejercicios as ce  # noqa: E402
from programa import catalogo  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from test_catalogo import escribir_catalogo, ilustracion  # noqa: E402
from test_ejercicios import CABECERA, ComfyFalso, entorno_ej  # noqa: E402

CSV_SIMPLE = CABECERA + """
E09-001,ejercicio,ejercicio,#F3E7D1,4,"a barbell curl, the bar curled up to the chest",Curl,,,frontal,Barbell_Curl,1,,center
E09-002,ejercicio,ejercicio,#F3E7D1,4,"a good morning with a barbell on the upper back",GM,,,lateral,Good_Morning,1,,center
E09-003,ejercicio,ejercicio,#F3E7D1,4,"a push-up seen from the front",Flexión,,,frontal,Pushups,0,,center
E09-004,ejercicio,ejercicio,#F3E7D1,4,"a dumbbell lateral raise",Elevación,,,frontal,Side_Lateral_Raise,1,,center
"""


def entorno_simple():
    tmp, cfg = entorno_ej(CSV_SIMPLE)
    ep = abrir_episodio(cfg, "ep09")
    archivo = ep.carpeta / ce.ARCHIVO_ESTILO
    archivo.write_text(archivo.read_text(encoding="utf-8").replace("[generacion]", '[generacion]\nflujo = "simple"', 1),
                       encoding="utf-8")
    escribir_catalogo(tmp, [
        {"ejercicio": "Barbell_Curl", "material": "barbell", "simplyfitness": "barbell-curl", "sf_vista": "frontal",
         "sf_figuras": "2", "sf_orden": "ab", "sf_persona": "hombre"},
        {"ejercicio": "Good_Morning", "material": "barbell", "simplyfitness": "good-morning", "sf_vista": "lateral",
         "sf_figuras": "2", "sf_orden": "ab", "sf_persona": "mujer"},
        {"ejercicio": "Pushups", "material": "body only", "coleccion": "Push_Up"},
    ])
    sf = tmp / catalogo.CARPETA_SF
    sf.mkdir(parents=True)
    ilustracion([(40, 60, 120, 250), (240, 60, 360, 250)]).save(sf / "Curl (barbell-curl).png")
    ilustracion([(40, 60, 120, 250), (240, 60, 360, 250)]).save(sf / "GM (good-morning).png")
    col = tmp / "coleccion" / "c1" / "ordenadas" / "ejercicios" / "Push_Up"
    col.mkdir(parents=True)
    for n in ("Push_Up_frontal_inicio_rojo-chest__BG 01_a.png", "Push_Up_lateral_fin__BG 02_b.png"):
        Image.new("RGB", (1344, 768), (240, 220, 200)).save(col / n)
    return tmp, cfg, abrir_episodio(cfg, "ep09")


class PruebaFlujoSimple(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg, self.ep = entorno_simple()
        self.estilo = ce.cargar_estilo(self.ep.carpeta)

    def esc(self, id_, **kw):
        return ce.escena_de(self.ep, self.cfg, self.estilo, {}, self.ep.fila(id_), **kw)

    def test_sin_ilustraciones(self):
        """0.15.10 (el creador: «sin referencia de ejercicio»): con ilustraciones = false, ni Simply Fitness como
        «image 2»; la pose sale del texto (o de una imagen de su propio personaje)."""
        self.assertEqual(self.esc("E09-001").coleccion_modo, "simplyfitness")
        self.estilo.ilustraciones = False
        curl = self.esc("E09-001")
        self.assertIsNone(curl.coleccion)
        self.assertEqual(ce.referencias_de(curl), [curl.ref_personaje])
        self.assertEqual(self.esc("E09-003").coleccion_modo, "suelta")  # su propio personaje, sí

    def test_estilo(self):
        e = self.estilo
        self.assertTrue(e.simple)
        self.assertEqual((e.una_a_una, e.rondas, e.pasada_manos, e.mirar_manos), (False, 1, False, False))

    def test_imagen_2_y_prompt(self):
        curl = self.esc("E09-001")
        self.assertEqual(curl.coleccion_modo, "simplyfitness")  # la ilustración de un hombre vale
        pose = ce.prompts_de(curl, self.estilo)["pose"]
        self.assertIn("performing exactly the same pose as the person in image 2", pose)
        for frase in (ce.SIN_ROJO_DE_LA_REFERENCIA, ce.SOLO_LA_POSE["hombre"]):
            self.assertNotIn(frase, pose)  # sin frases añadidas
        self.assertIn(ce.NO_COPIAR_CUERPO, pose)  # 0.15.1: salvo la de la ropa (Qwen copiaba la camiseta, BG11-022)
        gm = self.esc("E09-002", bajar=True)  # la de una mujer no: solo el texto
        self.assertEqual((gm.coleccion, gm.biblioteca, gm.foto), (None, None, None))
        self.assertTrue(any("solo del texto" in a for a in gm.avisos))
        self.assertEqual(ce.referencias_de(gm), [gm.ref_personaje])
        pose = ce.prompts_de(gm, self.estilo)["pose"]
        self.assertIn("showing the same character as in image 1", pose)
        self.assertIn("equipment named in this description", pose)  # el material, del texto
        self.assertNotIn("image 2", pose)
        flexion = self.esc("E09-003")  # tu personaje en otra vista o fase, nunca la que lleva rojo
        self.assertEqual(flexion.coleccion_modo, "suelta")
        self.assertTrue(flexion.coleccion.name.endswith("_b.png"))
        self.assertIn("His hands hold nothing at all", ce.prompts_de(flexion, self.estilo)["pose"])
        elevacion = self.esc("E09-004", bajar=True)  # nunca la foto de Free Exercise DB
        self.assertIsNone(elevacion.foto)
        plan = {f["id"]: f for f in ce.plan_ejercicios(self.ep, self.cfg)}
        self.assertIn("solo del texto", plan["E09-002"]["referencias"][1])

    def test_genera_cuatro_de_golpe(self):
        c = ComfyFalso(rojo="")
        ruta = ce.generar_escena_ejercicio(self.ep, self.cfg, c, "E09-001", aviso=lambda *_: None)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(len(c.pedidos), 4)  # las 4 candidatas de una vez, una sola ronda
        self.assertEqual((c.manos_pedidas, c.poses_pedidas), ([], []))  # sin pasada de manos ni DWPose
        self.assertEqual(meta["juez"]["rondas"], 1)
        self.assertEqual(len(json.loads((ce.carpeta_juez(self.ep) / "E09-001.json").read_text(encoding="utf-8"))
                             ["tandas"][-1]["rondas"][0]["candidatas"]), 4)


class PruebaZona(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg, self.ep = entorno_simple()
        self.comfy = ComfyFalso(rojo="")
        self.base = ce.generar_escena_ejercicio(self.ep, self.cfg, self.comfy, "E09-001", aviso=lambda *_: None)

    def test_caja(self):
        (x, y, w, h), r = ce.caja_de_zona([500, 150, 200, 100], 1344, 768)
        self.assertEqual((x, y, w, h), (500, 150, 200, 100))
        self.assertEqual(r[2] - r[0], r[3] - r[1])  # cuadrado si cabe
        self.assertTrue(r[0] <= 500 and r[1] <= 150 and r[2] >= 700 and r[3] >= 250)
        _, borde = ce.caja_de_zona([1300, 700, 40, 60], 1344, 768)  # junto al borde: no se sale
        self.assertTrue(borde[2] <= 1344 and borde[3] <= 768)
        _, ancha = ce.caja_de_zona([10, 10, 1300, 300], 1344, 768)  # no cabe cuadrado
        self.assertTrue(ancha[2] <= 1344)
        for mala in (None, [1, 2], [10, 10, 5, 5], ["a", 0, 10, 10]):
            with self.assertRaises(ValueError):
                ce.caja_de_zona(mala, 1344, 768)

    def test_solo_cambia_el_recuadro(self):
        with Image.open(self.base) as im:
            antes = im.convert("RGB")
        caja = [420, 120, 260, 180]
        ruta = ce.arreglar_zona(self.ep, self.cfg, self.comfy, "E09-001", "a hand holding the bar", caja,
                                aviso=lambda *_: None)
        self.assertEqual(ruta.name, "E09-001_v1_c1.png")
        with Image.open(ruta) as im:
            despues = im.convert("RGB")
        self.assertEqual(despues.size, antes.size)
        cambio = ImageChops.difference(antes, despues).getbbox()
        self.assertIsNotNone(cambio)
        x, y, w, h = caja
        self.assertTrue(cambio[0] >= x - 3 and cambio[1] >= y - 3 and cambio[2] <= x + w + 3 and cambio[3] <= y + h + 3,
                        cambio)  # fuera del recuadro, nada
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tipo"], meta["metodo"], meta["caja"], meta["basada_en"]),
                         ("correccion", "zona", caja, self.base.name))
        self.assertEqual(abrir_episodio(self.cfg, "ep09").actual("E09-001").name, ruta.name)
        pedido = self.comfy.pedidos[-1]
        self.assertEqual(len(pedido["referencias"]), 1)
        self.assertEqual((pedido["ancho"], pedido["alto"]), (768, 768))
        self.assertIn("change only this: a hand holding the bar", pedido["prompt"])

    def test_con_referencia(self):
        b = io.BytesIO()
        Image.new("RGB", (300, 200), (10, 200, 10)).save(b, "PNG")
        nombre = ce.guardar_referencia_zona(self.ep, "E09-001", b.getvalue())
        self.assertTrue((self.ep.carpeta / ce.CARPETA_REFS_ZONA / nombre).is_file())
        ce.arreglar_zona(self.ep, self.cfg, self.comfy, "E09-001", "fix the hand", [500, 200, 100, 100],
                         referencia=nombre, aviso=lambda *_: None)
        pedido = self.comfy.pedidos[-1]
        self.assertEqual(len(pedido["referencias"]), 2)
        self.assertIn("image 2 only as a visual reference", pedido["prompt"])
        with self.assertRaises(ValueError):
            ce.arreglar_zona(self.ep, self.cfg, self.comfy, "E09-001", "x", [500, 200, 100, 100], referencia="no-hay.png")
        with self.assertRaises(ValueError):
            ce.arreglar_zona(self.ep, self.cfg, self.comfy, "E09-001", "  ", [500, 200, 100, 100])

    def test_en_la_web(self):
        from programa.galeria import App
        app = App(self.cfg, cliente=object(), aviso=lambda *_: None, dormir=lambda s: None, abrir_carpeta=lambda p: None,
                  comfy=self.comfy)
        with self.assertRaises(ValueError):
            app.una("ep09", "E09-001", "zona", {"instruccion": "fix", "caja": None})
        with self.assertRaises(ValueError):
            app.una("ep09", "E09-001", "zona", {"instruccion": "", "caja": [500, 200, 100, 100]})
        b = io.BytesIO()
        Image.new("RGB", (64, 64), (200, 10, 10)).save(b, "PNG")
        datos = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
        r = app.una("ep09", "E09-001", "zona", {"instruccion": "fix the hand", "caja": [500, 200, 100, 100],
                                                 "referencia_datos": datos})
        self.assertTrue(r["redo"])
        self.assertEqual(len(list((self.ep.carpeta / ce.CARPETA_REFS_ZONA).glob("*.png"))), 1)
        for _ in range(400):
            if not app.gestor.activos().get("ep09"):
                break
            time.sleep(0.05)
        ep = abrir_episodio(self.cfg, "ep09")
        self.assertEqual(ep.actual("E09-001").name, "E09-001_v1_c1.png")
        self.assertEqual(len(self.comfy.pedidos[-1]["referencias"]), 2)


if __name__ == "__main__":
    unittest.main()
