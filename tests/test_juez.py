"""Pruebas del juez de píxeles y de los metadatos de los PNG de ComfyUI (sin ComfyUI y sin gastar).

Las 6 imágenes de tests/fixtures/juez/ son las del caso de prueba del 16/11/2026 (escenas 11, 12 y 13,
semillas 11 y 22), con los checks de cada escena y el veredicto del creador.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from programa.juez.metadatos import leer_metadatos  # noqa: E402
from programa.juez.pixeles import comprobar, superposicion, veredicto  # noqa: E402

JUEZ = RAIZ / "tests" / "fixtures" / "juez"
CHECKS = json.loads((JUEZ / "checks_muestra.json").read_text(encoding="utf-8"))
HUMANO = json.loads((JUEZ / "veredicto_humano_muestra.json").read_text(encoding="utf-8"))

CREMA = (243, 231, 209)
AZUL = (70, 160, 235)
ROJO = (229, 57, 53)


def de_la_muestra(nombre: str) -> dict:
    """Juzga una de las 6 imágenes con los checks de su escena (escena_12_00001_.png → escena_12)."""
    return comprobar(JUEZ / nombre, CHECKS[nombre[:9]])


def por_id(resultado: dict) -> dict:
    return {k["id"]: k for k in resultado["checks"]}


def dibujo(x0=560, x1=780, y0=150, y1=700, rojo=None, linea=False, ancho=1344, alto=768) -> Image.Image:
    """Un «personaje» azul con contorno negro sobre crema, con una mancha roja y una línea de suelo opcionales."""
    im = Image.new("RGB", (ancho, alto), CREMA)
    d = ImageDraw.Draw(im)
    d.rectangle([x0, y0, x1, y1], fill=AZUL, outline=(0, 0, 0), width=8)
    if rojo:
        d.rectangle(rojo, fill=ROJO, outline=(0, 0, 0), width=6)
    if linea:
        d.rectangle([x0 - 300, y1 + 20, x1 + 300, y1 + 23], fill=(110, 105, 100))
    return im


class PruebaMetadatos(unittest.TestCase):
    def test_semillas_y_referencias_de_la_muestra(self):
        for n in ("11", "12", "13"):
            for archivo, semilla in ((f"escena_{n}_00001_.png", 11), (f"escena_{n}_00002_.png", 22)):
                m = leer_metadatos(JUEZ / archivo)
                self.assertEqual(m["semilla"], semilla, archivo)
                self.assertEqual(m["referencias"], ["bluegains_ref_frontal.png"])
                self.assertEqual((m["ancho"], m["alto"]), (1344, 768))
                self.assertTrue(m["con_flujo"])
                self.assertTrue(m["prompt"] and len(m["prompt"]) > 40)

    def test_el_prompt_es_el_del_primer_nodo(self):
        flujo = {
            "20": {"class_type": "LoadImage", "inputs": {"image": "personaje/ref_frontal.png"}},
            "30": {"class_type": "LoadImage", "inputs": {"image": "ejercicios/Side_Lateral_Raise_1.jpg"}},
            "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "positivo"}},
            "40": {"class_type": "CLIPTextEncode", "inputs": {"text": "otro"}},
            "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
            "7": {"class_type": "RandomNoise", "inputs": {"noise_seed": 33}},
        }
        info = PngInfo()
        info.add_text("prompt", json.dumps(flujo))
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "a.png"
            Image.new("RGB", (64, 32), CREMA).save(ruta, pnginfo=info)
            m = leer_metadatos(ruta)
        self.assertEqual(m["prompt"], "positivo")
        self.assertEqual(m["semilla"], 33)
        self.assertEqual(m["referencias"], ["personaje/ref_frontal.png", "ejercicios/Side_Lateral_Raise_1.jpg"])

    def test_sin_flujo_o_roto(self):
        with tempfile.TemporaryDirectory() as tmp:
            sin = Path(tmp) / "sin.png"
            Image.new("RGB", (10, 10), CREMA).save(sin)
            roto = Path(tmp) / "roto.png"
            info = PngInfo()
            info.add_text("prompt", "{esto no es json")
            Image.new("RGB", (10, 10), CREMA).save(roto, pnginfo=info)
            for ruta in (sin, roto):
                m = leer_metadatos(ruta)
                self.assertFalse(m["con_flujo"])
                self.assertIsNone(m["prompt"])
                self.assertIsNone(m["semilla"])
                self.assertEqual(m["referencias"], [])


class PruebaJuezMuestra(unittest.TestCase):
    """El caso de prueba del encargo: con los píxeles solos, el mismo resultado que el prototipo."""

    def test_11_s11_buena(self):
        r = de_la_muestra("escena_11_00001_.png")
        self.assertEqual(r["veredicto"], "buena")
        self.assertTrue(all(k["ok"] for k in r["checks"]))

    def test_11_s22_regular_por_la_linea_de_suelo(self):
        r = de_la_muestra("escena_11_00002_.png")
        self.assertEqual(r["veredicto"], "regular")
        fondo = por_id(r)["fondo_limpio"]
        self.assertFalse(fondo["ok"])
        self.assertGreaterEqual(fondo["valor"]["lineas"], 1)
        self.assertIn("línea de suelo", fondo["motivo"])

    def test_12_s11_pasa_lo_critico(self):
        # Lados invertidos y palma hacia arriba: eso solo lo ve el juez visual.
        r = de_la_muestra("escena_12_00001_.png")
        self.assertTrue(r["criticos_ok"])
        self.assertEqual(por_id(r)["manchas_rojas"]["valor"], 1)

    def test_12_s22_dos_manchas_y_demasiado_rojo(self):
        c = por_id(de_la_muestra("escena_12_00002_.png"))
        self.assertFalse(c["manchas_rojas"]["ok"])
        self.assertEqual(c["manchas_rojas"]["valor"], 2)
        self.assertFalse(c["proporcion_roja"]["ok"])
        self.assertGreater(c["proporcion_roja"]["valor"], 0.05)

    def test_13_rojo_de_mas(self):
        for archivo, minimo in (("escena_13_00001_.png", 0.12), ("escena_13_00002_.png", 0.20)):
            r = de_la_muestra(archivo)
            self.assertEqual(r["veredicto"], "mala", archivo)
            prop = por_id(r)["proporcion_roja"]
            self.assertFalse(prop["ok"])
            self.assertGreater(prop["valor"], minimo)
            self.assertIn("pinta demasiado", prop["motivo"])

    def test_coincide_con_el_creador_salvo_lo_que_solo_ve_el_juez_visual(self):
        for archivo, humano in HUMANO.items():
            if archivo == "escena_12_00001_.png":
                continue
            self.assertEqual(de_la_muestra(archivo)["veredicto"], humano, archivo)

    def test_rapido(self):
        t = time.perf_counter()
        for archivo in HUMANO:
            de_la_muestra(archivo)
        self.assertLess((time.perf_counter() - t) / len(HUMANO), 1.0)

    def test_superposicion(self):
        r = de_la_muestra("escena_12_00002_.png")
        with tempfile.TemporaryDirectory() as tmp:
            salida = superposicion(JUEZ / "escena_12_00002_.png", r, Path(tmp) / "sup.png")
            with Image.open(salida) as im:
                self.assertEqual(im.size, (1344, 768))


class PruebaJuezDibujos(unittest.TestCase):
    """Casos hechos a mano, para cada comprobación."""

    def test_limpio_y_centrado(self):
        r = comprobar(dibujo(), {"manchas_rojas_esperadas": 0, "posicion_personaje": "center"})
        self.assertEqual(r["veredicto"], "buena", r["checks"])
        self.assertEqual(por_id(r)["posicion"]["valor"]["tercio"], "center")

    def test_mancha_esperada(self):
        r = comprobar(dibujo(rojo=[600, 250, 680, 330]), {"manchas_rojas_esperadas": 1, "rojo_max": 0.10})
        c = por_id(r)
        self.assertTrue(c["manchas_rojas"]["ok"])
        self.assertTrue(c["proporcion_roja"]["ok"], c["proporcion_roja"])
        self.assertTrue(c["rojo_fuera_personaje"]["ok"])

    def test_poco_rojo(self):
        r = comprobar(dibujo(rojo=[600, 250, 625, 275]), {"manchas_rojas_esperadas": 1, "rojo_min": 0.02})
        prop = por_id(r)["proporcion_roja"]
        self.assertFalse(prop["ok"])
        self.assertIn("solo", prop["motivo"])

    def test_rojo_fuera_del_personaje(self):
        r = comprobar(dibujo(rojo=[100, 100, 200, 200]), {"manchas_rojas_esperadas": 1, "rojo_max": 1})
        self.assertFalse(por_id(r)["rojo_fuera_personaje"]["ok"])
        self.assertEqual(r["veredicto"], "mala")

    def test_posicion_pedida(self):
        r = comprobar(dibujo(x0=100, x1=300), {"posicion_personaje": "right"})
        pos = por_id(r)["posicion"]
        self.assertFalse(pos["ok"])
        self.assertEqual(pos["valor"]["tercio"], "left")
        self.assertFalse(pos["critico"])
        self.assertEqual(r["veredicto"], "regular")

    def test_encuadre_de_cintura_para_arriba(self):
        r = comprobar(dibujo(y0=60, y1=750), {"encuadre": "waist_up"})
        self.assertFalse(por_id(r)["encuadre"]["ok"])

    def test_personaje_cortado(self):
        r = comprobar(dibujo(x0=0, x1=200), {})
        self.assertFalse(por_id(r)["personaje_cortado"]["ok"])

    def test_linea_de_suelo(self):
        r = comprobar(dibujo(y1=650, linea=True), {})
        fondo = por_id(r)["fondo_limpio"]
        self.assertFalse(fondo["ok"])
        self.assertEqual(fondo["valor"]["lineas"], 1)

    def test_sin_personaje(self):
        r = comprobar(Image.new("RGB", (1344, 768), CREMA), {"manchas_rojas_esperadas": 0})
        c = por_id(r)
        self.assertFalse(c["personaje_presente"]["ok"])
        self.assertFalse(c["posicion"]["ok"])
        self.assertEqual(r["veredicto"], "mala")

    def test_veredicto(self):
        ok = {"ok": True, "critico": True}
        self.assertEqual(veredicto([ok, {"ok": True, "critico": False}]), "buena")
        self.assertEqual(veredicto([ok, {"ok": False, "critico": False}]), "regular")
        self.assertEqual(veredicto([{"ok": False, "critico": True}, {"ok": True, "critico": False}]), "mala")


if __name__ == "__main__":
    unittest.main()
