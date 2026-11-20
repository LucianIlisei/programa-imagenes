"""Pruebas sin API ni gasto:  .venv\\Scripts\\python -m unittest discover -s tests -v"""

from __future__ import annotations

import base64
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from PIL import Image  # noqa: E402

from programa import prompts  # noqa: E402
from programa.config import Config, cargar_config, guardar_clave, guardar_config  # noqa: E402
from programa.episodios import (  # noqa: E402
    abrir_episodio,
    crear_episodio,
    listar_episodios,
    migrar_v01,
    nombre_desde_archivo,
)
from programa.escenas import ErrorCSV, leer_escenas  # noqa: E402
from programa.exportar import FaltanAprobaciones, exportar  # noqa: E402
from programa.fondo import quitar_fondo  # noqa: E402
from programa.gemini import ErrorFatal, ErrorImagen, extraer_imagen, llamar  # noqa: E402
from programa.generar import corregir_escena, generar_escena, generar_prueba, montar, plan, por_generar  # noqa: E402
from programa.trabajos import Gestor  # noqa: E402

CSV_EP01 = RAIZ / "tests" / "fixtures" / "escenas-ep01-v1.csv"  # el ep. 1 de 7 columnas (v1)
GUIA = RAIZ / "tests" / "fixtures" / "03-guia-visual-prompt-base.md"
nada = lambda *a, **k: None  # noqa: E731


def png(color=(213, 232, 200), tamano=(64, 36)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", tamano, color).save(b, format="PNG")
    return b.getvalue()


class ErrorAPI(Exception):
    def __init__(self, code, mensaje="error"):
        super().__init__(f"{code} {mensaje}")
        self.code = code


class ClienteFalso:
    """Imita client.interactions.create del SDK."""

    def __init__(self, guion=None, retraso=0.0):
        self.guion = list(guion or [])
        self.llamadas = []
        self.retraso = retraso
        self._n = 0
        self._cerrojo = threading.Lock()
        self.interactions = self

    def create(self, **kwargs):
        with self._cerrojo:
            self.llamadas.append(kwargs)
            self._n += 1
            n = self._n
            paso = self.guion.pop(0) if self.guion else "ok"
        if self.retraso:
            time.sleep(self.retraso)
        if isinstance(paso, Exception):
            raise paso
        if paso == "sin_imagen":
            return SimpleNamespace(id=f"int-{n}", output_image=None, steps=[], output_text="I can't draw that.")
        if paso == "pasos":
            bloque = SimpleNamespace(type="image", data=base64.b64encode(png()).decode(), mime_type="image/png")
            return SimpleNamespace(id=f"int-{n}", output_image=None, output_text="",
                                   steps=[SimpleNamespace(type="model_output", content=[bloque])], usage=None)
        return SimpleNamespace(
            id=f"int-{n}",
            output_image=SimpleNamespace(data=base64.b64encode(png()).decode(), mime_type="image/png"),
            output_text="", usage=SimpleNamespace(model_dump=lambda **_: {"total_tokens": 1200}),
        )


def entorno(plano_escala: bool = False) -> tuple[Path, Config]:
    """Carpeta temporal del programa. Sin `plano_escala`, sus bloques no traen ese bloque:
    es el caso de un episodio como el ep. 1, con bloques de antes del 30/10/2026."""
    tmp = Path(tempfile.mkdtemp(prefix="imagenes-"))
    (tmp / "refs").mkdir()
    # Imágenes de mentira: las pruebas no dependen de las refs de la carpeta del programa (el creador quitó refs/ el
    # 20/11/2026; cada episodio de 21 Days In tiene su copia)
    for nombre in ("gus-master.jpg", "gus-turnaround.jpg"):
        Image.new("RGB", (64, 64), (150, 110, 70)).save(tmp / "refs" / nombre, "JPEG")
    texto = (RAIZ / "bloques-prompt.toml").read_text(encoding="utf-8")
    if not plano_escala:
        texto, n = re.subn(r"^plano_escala = '''.*?'''\n", "", texto, flags=re.S | re.M)
        assert n == 1
    (tmp / "bloques-prompt.toml").write_text(texto, encoding="utf-8")
    (tmp / "episodios" / "ep01").mkdir(parents=True)
    shutil.copy(CSV_EP01, tmp / "episodios" / "ep01" / "escenas-ep01.csv")
    # Solo el CSV: el estilo que la 0.7 le copió a la biblioteca de verdad no cuenta en las pruebas.
    shutil.copytree(RAIZ / "episodios" / "biblioteca", tmp / "episodios" / "biblioteca",
                    ignore=shutil.ignore_patterns("imagenes", "exportadas", "estado.json", "*.log", "refs", "laboratorio",
                                                  "bloques-prompt.toml", "episodio.json", "lotes-google.json"))
    # cambio del día ya guardado: las pruebas no salen a internet a buscarlo
    from datetime import date
    (tmp / "cambio.json").write_text(json.dumps({"usd_por_eur": 1.12, "fecha": date.today().isoformat(), "fuente": "BCE"}), encoding="utf-8")
    return tmp, Config(raiz=tmp, paralelo=2, reintentos=4)


def bloques():
    return prompts.cargar(RAIZ / "bloques-prompt.toml")


def dar_estilo(cfg: Config, carpeta: Path) -> None:
    """Desde la 0.7 cada episodio lleva su estilo: le copia el de 21 Days In del entorno de pruebas."""
    if not (carpeta / "bloques-prompt.toml").exists():
        shutil.copytree(cfg.raiz / "refs", carpeta / "refs", dirs_exist_ok=True)
        shutil.copy(cfg.raiz / "bloques-prompt.toml", carpeta / "bloques-prompt.toml")


# --------------------------------------------------------------------------
class PruebaPrompts(unittest.TestCase):
    def test_bloques_identicos_a_la_guia(self):
        resultado = dict(prompts.comprobar_guia(GUIA.read_text(encoding="utf-8"), bloques()))
        distintos = [n for n, e in resultado.items() if e == "distinto"]
        self.assertEqual(distintos, [])
        self.assertEqual(resultado["BACKGROUND sin objetos"], "ok")
        self.assertGreaterEqual(sum(e == "ok" for e in resultado.values()), 14)

    def test_guia_cambiada_se_detecta(self):
        texto = GUIA.read_text(encoding="utf-8").replace("felt-tip marker", "brush pen")
        resultado = dict(prompts.comprobar_guia(texto, bloques()))
        self.assertEqual(resultado["STYLE"], "distinto")

    def test_bloques_por_escena(self):
        b = bloques()
        filas = {f.id: f for f in leer_escenas(CSV_EP01)[0]}
        p, usados = prompts.construir_prompt(filas["E01-001"].modo, filas["E01-001"].escena_en, "#1F2838", bloques=b)
        self.assertEqual(usados, ["plantilla escena", "STYLE", "GUS", "GUS en escena", "FERNANDO", "GUS y FERNANDO", "BACKGROUND"])
        self.assertIn("(#1F2838)", p)
        self.assertTrue(p.startswith("Using the attached images as the exact reference for character and drawing style, draw a 16:9 medium-wide shot that shows the characters and the place around them: Gus shivering"))
        self.assertIn("never more than half of it", p)
        _, usados = prompts.construir_prompt("escena", filas["E01-009"].escena_en, "#B8C7D3", bloques=b)
        self.assertEqual(usados, ["plantilla escena", "STYLE", "HUMANS", "BACKGROUND"])
        p, usados = prompts.construir_prompt("primer_plano", filas["E01-002"].escena_en, "#D5E8C8", bloques=b)
        self.assertEqual(usados[-1], "BACKGROUND sin objetos")
        self.assertIn("GUS", usados)
        self.assertNotIn("GUS en escena", usados)  # el bloque de encuadre solo va en escena
        self.assertNotIn("never more than half of it", p)
        _, usados = prompts.construir_prompt("objeto", filas["E01-013"].escena_en, "#B8C7D3", bloques=b)
        self.assertEqual(usados, ["plantilla objeto", "STYLE", "BACKGROUND"])  # los objetos van en su sitio

    def test_deteccion_por_palabra(self):
        b = bloques()
        self.assertTrue(b.sale("gus", "Gus's face"))
        self.assertFalse(b.sale("gus", "a gust of wind"))
        self.assertTrue(b.sale("humans", "faceless silhouettes waving"))
        self.assertTrue(b.sale("fernando", "Fernando, who is huge"))

    def test_indicacion_extra(self):
        p, usados = prompts.construir_prompt("escena", "Gus waving", "#D5E8C8", extra="Gus is much smaller.", bloques=bloques())
        self.assertTrue(p.endswith("Additional direction for this image: Gus is much smaller."))
        self.assertEqual(usados[-1], "indicación extra")

    def test_se_recarga_al_cambiar(self):
        tmp, cfg = entorno()
        b1 = prompts.cargar(cfg.ruta_bloques)
        texto = cfg.ruta_bloques.read_text(encoding="utf-8").replace("felt-tip marker", "brush pen")
        time.sleep(0.02)
        cfg.ruta_bloques.write_text(texto, encoding="utf-8")
        os.utime(cfg.ruta_bloques, (time.time() + 5, time.time() + 5))
        b2 = prompts.cargar(cfg.ruta_bloques)
        self.assertIn("felt-tip", b1.bloques["style"])
        self.assertIn("brush pen", b2.bloques["style"])

    def test_biblioteca_fija(self):
        p, usados = prompts.construir_prompt("hoja_expresiones", "", "#F4EBCF", bloques=bloques())
        self.assertIn("4x2 grid", p)
        self.assertEqual(usados, ["hoja_expresiones"])


class PruebaCSV(unittest.TestCase):
    def test_cuentas_ep01(self):
        filas, avisos = leer_escenas(CSV_EP01)
        self.assertEqual(len(filas), 79)
        self.assertEqual(sum(f.es_generable for f in filas), 77)
        self.assertEqual(avisos, [])

    def test_csv_de_excel_en_espanol(self):
        tmp = Path(tempfile.mkdtemp())
        p = tmp / "e.csv"
        p.write_bytes("id;seccion;modo;fondo_hex;seg;escena_en;en_edicion\r\nE09-001;x;escena;b8c7d3;4;Gus en Cádiz;\r\n".encode("cp1252"))
        filas, _ = leer_escenas(p)
        self.assertEqual(filas[0].fondo_hex, "#B8C7D3")
        self.assertIn("Cádiz", filas[0].escena_en)

    def test_errores_del_contrato(self):
        tmp = Path(tempfile.mkdtemp())
        p = tmp / "e.csv"
        p.write_text("id,modo\nE01-001,escena\n", encoding="utf-8")
        with self.assertRaises(ErrorCSV):
            leer_escenas(p)
        p.write_text("id,seccion,modo,fondo_hex,seg,escena_en,en_edicion\nE01-001,a,escena,rojo,4,Gus,\nE01-001,a,repetir:E01-099,#FFFFFF,2,,\n", encoding="utf-8")
        with self.assertRaises(ErrorCSV) as ctx:
            leer_escenas(p)
        for trozo in ("rojo", "repetido", "E01-099"):
            self.assertIn(trozo, str(ctx.exception))


class PruebaEpisodios(unittest.TestCase):
    def test_listar_y_abrir(self):
        tmp, cfg = entorno()
        nombres = [e["nombre"] for e in listar_episodios(cfg)]
        self.assertEqual(nombres, ["ep01", "biblioteca"])
        ep = abrir_episodio(cfg, "ep01")
        self.assertEqual((ep.csv.name, len(ep.filas)), ("escenas-ep01.csv", 79))
        with self.assertRaises(ValueError):
            abrir_episodio(cfg, "../refs")

    def test_migrar_v01(self):
        tmp, cfg = entorno()
        shutil.copy(CSV_EP01, cfg.carpeta_episodios / "escenas-ep01.csv")  # copia suelta idéntica
        shutil.copy(CSV_EP01, cfg.carpeta_episodios / "escenas-ep07.csv")  # suelta nueva
        (tmp / "biblioteca").mkdir()
        shutil.copy(RAIZ / "episodios" / "biblioteca" / "biblioteca.csv", tmp / "biblioteca" / "biblioteca.csv")
        hechos = migrar_v01(cfg)
        self.assertFalse((cfg.carpeta_episodios / "escenas-ep01.csv").exists())
        self.assertTrue((cfg.carpeta_episodios / "ep07" / "escenas-ep07.csv").exists())
        self.assertFalse((tmp / "biblioteca").exists())
        self.assertEqual(len(hechos), 3)

    def test_leer_json_reintenta_si_windows_lo_bloquea(self):
        from programa.archivos import leer_json

        ruta = Path(tempfile.mkdtemp()) / "a.json"
        ruta.write_text('{"x": 1}', encoding="utf-8")
        original, fallos = Path.read_text, [PermissionError(13, "denegado")] * 2

        def leer(self, *a, **k):
            if fallos:
                raise fallos.pop()
            return original(self, *a, **k)

        with unittest.mock.patch.object(Path, "read_text", leer):
            self.assertEqual(leer_json(ruta), {"x": 1})

    def test_estilo_por_episodio(self):
        from programa.episodios import copiar_estilo, migrar_estilo_por_episodio

        tmp, cfg = entorno()
        (tmp / "refs" / "anteriores").mkdir()
        (tmp / "refs" / "anteriores" / "vieja.jpg").write_bytes(b"x")
        ep01 = cfg.carpeta_episodios / "ep01"
        hechos = migrar_estilo_por_episodio(cfg)
        self.assertEqual(len(hechos), 2)  # ep01 y biblioteca
        self.assertTrue((ep01 / "refs" / "gus-master.jpg").exists())
        self.assertFalse((ep01 / "refs" / "anteriores").exists())  # las versiones viejas se quedan donde estaban
        self.assertEqual((ep01 / "bloques-prompt.toml").read_bytes(), (tmp / "bloques-prompt.toml").read_bytes())
        self.assertEqual(abrir_episodio(cfg, "ep01").datos["canal"], "21 Days In")
        self.assertTrue((tmp / "refs" / "gus-master.jpg").exists())  # no se borra nada
        # solo una vez: un episodio que llega después no recibe el estilo de 21 Days In
        (cfg.carpeta_episodios / "ep05").mkdir()
        shutil.copy(CSV_EP01, cfg.carpeta_episodios / "ep05" / "escenas-ep05.csv")
        self.assertEqual(migrar_estilo_por_episodio(cfg), [])
        ep05 = abrir_episodio(cfg, "ep05")
        self.assertFalse(ep05.tiene_estilo)
        # copiar el estilo de otro episodio, sin sustituir nunca uno que ya tenga
        copiar_estilo(ep01, ep05.carpeta)
        self.assertTrue(ep05.tiene_estilo)
        with self.assertRaises(ValueError):
            copiar_estilo(ep01, ep05.carpeta)
        # y cada episodio adjunta sus referencias
        cfg05 = cfg.para_episodio(ep05.carpeta)
        self.assertEqual(cfg05.gus_maestra, ep05.carpeta / "refs" / "gus-master.jpg")
        self.assertEqual(cfg05.carpeta_pruebas, ep05.carpeta / "laboratorio")
        m = montar(cfg05, "escena", "Gus waving", "#D5E8C8")
        self.assertEqual(m.refs[0], ep05.carpeta / "refs" / "gus-master.jpg")

    def test_crear_desde_la_web(self):
        tmp, cfg = entorno()
        texto = CSV_EP01.read_text(encoding="utf-8").replace("E01-", "E02-")
        ep = crear_episodio(cfg, "ep02", "escenas-ep02.csv", texto)
        self.assertEqual(len(ep.filas), 79)
        with self.assertRaises(ErrorCSV):
            crear_episodio(cfg, "ep03", "malo.csv", "id,modo\nE03-001,escena\n")
        self.assertFalse((cfg.carpeta_episodios / "ep03").exists())
        self.assertEqual(nombre_desde_archivo("escenas-ep12.csv"), "ep12")
        self.assertEqual(nombre_desde_archivo("biblioteca.csv"), "biblioteca")


class PruebaGenerar(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.ep = abrir_episodio(self.cfg, "ep01")
        self.cli = ClienteFalso()

    def gen(self, id_, **kw):
        return generar_escena(self.ep, self.cfg, self.cli, id_, aviso=nada, dormir=nada, **kw)

    def test_una_imagen_por_escena_y_aprobacion(self):
        ruta = self.gen("E01-006")
        self.assertEqual(ruta.name, "E01-006_v1.png")
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tipo"], meta["interaction_id"], meta["referencias"]), ("nueva", "int-1", ["gus-master.jpg", "gus-turnaround.jpg"]))
        self.assertEqual(meta["uso"], {"total_tokens": 1200})
        llamada = self.cli.llamadas[0]
        self.assertEqual(llamada["response_format"], {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "16:9", "image_size": "2K"})
        self.assertEqual([p["type"] for p in llamada["input"]], ["image", "image", "text"])
        self.assertEqual(self.ep.actual("E01-006").name, "E01-006_v1.png")
        self.assertIsNone(self.ep.aprobada("E01-006"))
        self.ep.aprobar("E01-006")
        self.assertEqual(self.ep.aprobada("E01-006").name, "E01-006_v1.png")
        # regenerar: nueva versión en uso y hay que volver a aprobar
        ruta2 = self.gen("E01-006", extra="Gus is much smaller in the frame.")
        self.assertEqual(ruta2.name, "E01-006_v2.png")
        self.assertIn("Additional direction", self.cli.llamadas[-1]["input"][-1]["text"])
        self.assertIsNone(self.ep.aprobada("E01-006"))
        # corregir la que está en uso
        ruta3 = corregir_escena(self.ep, self.cfg, self.cli, "E01-006", "Make the outlines thicker.", aviso=nada, dormir=nada)
        self.assertEqual(ruta3.name, "E01-006_v2_c1.png")
        self.assertEqual(self.cli.llamadas[-1]["previous_interaction_id"], "int-2")
        # volver a una versión anterior y aprobarla
        self.ep.usar("E01-006", "E01-006_v1.png")
        self.ep.aprobar("E01-006")
        self.assertEqual(self.ep.aprobada("E01-006").name, "E01-006_v1.png")
        self.assertEqual([p.name for p in self.ep.versiones("E01-006")], ["E01-006_v1.png", "E01-006_v2.png", "E01-006_v2_c1.png"])

    def test_plan_y_escena_derivada(self):
        filas = plan(self.ep, self.cfg)
        listos, espera = por_generar(filas)
        self.assertEqual((len(listos), espera), (76, ["E01-061"]))
        f61 = next(f for f in filas if f["id"] == "E01-061")
        self.assertEqual((f61["estado"], f61["depende_de"]), ("espera", "E01-060"))
        with self.assertRaises(ValueError):
            self.gen("E01-061")
        self.gen("E01-060")
        self.ep.aprobar("E01-060")
        ruta = self.gen("E01-061")
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["tipo"], "derivada")
        self.assertIn("Same shot as the previous image", meta["instruccion"])
        self.assertEqual(self.cli.llamadas[-1]["previous_interaction_id"], "int-1")

    def test_prompt_cambiado(self):
        self.gen("E01-002")
        csv = self.ep.csv
        csv.write_text(csv.read_text(encoding="utf-8").replace("Gus facing the viewer with his deadpan worried face", "Gus facing the viewer, terrified"), encoding="utf-8")
        ep = abrir_episodio(self.cfg, "ep01")
        f = next(f for f in plan(ep, self.cfg) if f["id"] == "E01-002")
        self.assertTrue(f["prompt_cambiado"])

    def test_prompt_editado_a_mano(self):
        self.gen("E01-002")
        propio = "A hand-written prompt: Gus waving at the viewer, crude meme style."
        ruta = self.gen("E01-002", prompt=propio)
        self.assertEqual(ruta.name, "E01-002_v2.png")
        llamada = self.cli.llamadas[-1]
        self.assertEqual(llamada["input"][-1]["text"], propio)  # tal cual, sin bloques
        self.assertEqual([p["type"] for p in llamada["input"]], ["image", "image", "text"])  # mismas referencias
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertTrue(meta["prompt_editado"])
        self.assertEqual(meta["prompt"], propio)
        f = next(f for f in plan(self.ep, self.cfg) if f["id"] == "E01-002")
        self.assertFalse(f["prompt_cambiado"])  # no avisa de que «ha cambiado el CSV»
        self.assertTrue(f["versiones"][-1]["prompt_editado"])
        self.assertFalse(f["versiones"][0]["prompt_editado"])

    def test_instruccion_editada_en_escena_derivada(self):
        self.gen("E01-060")
        self.ep.aprobar("E01-060")
        ruta = self.gen("E01-061", prompt="Same shot, but Gus now looks at the window.")
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tipo"], meta["instruccion"], meta["prompt_editado"]),
                         ("derivada", "Same shot, but Gus now looks at the window.", True))

    def test_subir_una_imagen_que_sustituye(self):
        from programa.generar import subir_escena

        self.gen("E01-002")
        self.ep.aprobar("E01-002")
        buf = io.BytesIO()
        Image.new("RGB", (1600, 900), "#D5E8C8").save(buf, "JPEG")
        datos = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        ruta, aviso = subir_escena(self.ep, self.cfg, "E01-002", "C:/fotos/mia.jpg", datos)
        self.assertEqual(ruta.name, "E01-002_v2.jpg")
        self.assertIsNone(aviso)
        self.assertEqual(self.ep.actual("E01-002").name, "E01-002_v2.jpg")
        self.assertIsNone(self.ep.aprobada("E01-002"))  # hay que aprobarla
        f = next(f for f in plan(self.ep, self.cfg) if f["id"] == "E01-002")
        self.assertEqual((f["versiones"][-1]["tipo"], f["versiones"][-1]["subida"]), ("subida", "mia.jpg"))
        self.assertEqual(len(self.cli.llamadas), 1)  # no ha llamado a Gemini
        # cuadrada en una escena 16:9: avisa
        buf = io.BytesIO()
        Image.new("RGB", (500, 500), "#FFFFFF").save(buf, "PNG")
        ruta3, aviso = subir_escena(self.ep, self.cfg, "E01-002", "cuadrada.png", base64.b64encode(buf.getvalue()).decode())
        self.assertEqual(ruta3.name, "E01-002_v3.png")
        self.assertIn("16:9", aviso)
        # corregir una subida: se adjunta la imagen (no hay conversación previa)
        corregir_escena(self.ep, self.cfg, self.cli, "E01-002", "Make the outlines thicker.", aviso=nada, dormir=nada)
        self.assertNotIn("previous_interaction_id", self.cli.llamadas[-1])
        with self.assertRaises(ValueError):
            subir_escena(self.ep, self.cfg, "E01-002", "x.png", base64.b64encode(b"no es una imagen").decode())
        from programa import gasto
        self.assertEqual(gasto.resumen(self.cfg)["imagenes"], 2)  # las subidas no cuentan como gasto

    def test_referencia_sustituida_en_png(self):
        (self.tmp / "refs" / "gus-master.jpg").unlink()
        Image.new("RGB", (40, 30), "#F4EBCF").save(self.tmp / "refs" / "gus-master.png")
        self.gen("E01-002")
        partes = self.cli.llamadas[-1]["input"]
        self.assertEqual(partes[0]["mime_type"], "image/png")
        self.assertIn("No shadows at all", partes[-1]["text"])
        self.assertNotIn("scribbles under the feet", partes[-1]["text"])

    def test_conversacion_caducada(self):
        self.gen("E01-002")
        self.cli.guion = [ErrorAPI(404, "NOT_FOUND")]
        ruta = corregir_escena(self.ep, self.cfg, self.cli, "E01-002", "Remove the text.", aviso=nada, dormir=nada)
        self.assertEqual(ruta.name, "E01-002_v1_c1.png")
        self.assertNotIn("previous_interaction_id", self.cli.llamadas[-1])
        self.assertEqual([p["type"] for p in self.cli.llamadas[-1]["input"]], ["image", "image", "image", "text"])

    def test_laboratorio(self):
        ruta = generar_prueba(self.cfg, self.cli, "escena", "#1F2838", "Gus next to a tiny snowman", tamano="1K", aviso=nada, dormir=nada)
        self.assertEqual(ruta.parent, self.cfg.carpeta_pruebas)
        self.assertEqual(self.cli.llamadas[-1]["response_format"]["image_size"], "1K")
        ruta2 = generar_prueba(self.cfg, self.cli, "escena", "#1F2838", "Gus again", tamano="1K", aviso=nada, dormir=nada)
        self.assertNotEqual(ruta, ruta2)
        with self.assertRaises(ValueError):
            generar_prueba(self.cfg, self.cli, "escena", "#1F2838", "  ", aviso=nada, dormir=nada)


class PruebaGemini(unittest.TestCase):
    def llamar(self, cli, **kw):
        return llamar(cli, modelo="m", entrada=[{"type": "text", "text": "x"}], formato_respuesta={"type": "image", "image_size": "1K"},
                      aviso=nada, dormir=nada, **kw)

    def test_reintentos_y_paradas(self):
        r = self.llamar(ClienteFalso([ErrorAPI(429, "RESOURCE_EXHAUSTED"), ErrorAPI(503, "UNAVAILABLE")]))
        self.assertEqual(r.intentos, 3)
        with self.assertRaises(ErrorFatal):
            self.llamar(ClienteFalso([ErrorAPI(403, "PERMISSION_DENIED")]))
        with self.assertRaises(ErrorFatal):
            self.llamar(ClienteFalso([ErrorAPI(404, "NOT_FOUND")]))
        with self.assertRaises(ErrorFatal):
            self.llamar(ClienteFalso([ErrorAPI(429)] * 6), intentos=3)

    def test_nivel_gratuito_para_enseguida(self):
        cli = ClienteFalso([ErrorAPI(429, "Rate limit exceeded for model gemini-nano-banana-2.1 (limit: 0 requests per day on Free Tier)")] * 5)
        with self.assertRaises(ErrorFatal) as ctx:
            self.llamar(cli)
        self.assertIn("nivel gratuito", str(ctx.exception))
        self.assertEqual(len(cli.llamadas), 1)

    def test_sin_imagen_y_pasos(self):
        r = self.llamar(ClienteFalso(["sin_imagen", "pasos"]))
        self.assertEqual(r.intentos, 2)
        with self.assertRaises(ErrorImagen):
            self.llamar(ClienteFalso(["sin_imagen", "sin_imagen"]))
        datos, mime = extraer_imagen({"output_image": {"data": base64.b64encode(png()).decode(), "mime_type": "image/png"}})
        self.assertEqual(datos[:4], b"\x89PNG")


class PruebaTrabajos(unittest.TestCase):
    def test_lote_parar_y_fallo_grave(self):
        g = Gestor(paralelo=1, aviso=nada)
        hechas = []
        evento = threading.Event()

        def lento(i):
            def f():
                evento.wait(2)
                hechas.append(i)
            return f

        n = g.lanzar_lote("ep01", [(f"E{i}", "generar", lento(i)) for i in range(5)])
        self.assertEqual(n, 5)
        self.assertFalse(g.encargar("ep01", "E0", "generar", lento(99)))  # ya está en cola
        time.sleep(0.1)
        quitados = g.parar("ep01")
        evento.set()
        self.assertEqual(quitados, 4)
        for _ in range(50):
            if g.de("ep01")["lote"]["terminado"]:
                break
            time.sleep(0.05)
        self.assertEqual((hechas, g.de("ep01")["lote"]["hechas"]), ([0], 1))

        def fatal():
            raise ErrorFatal("La API rechaza la clave")

        g.lanzar_lote("ep02", [("A", "generar", fatal), ("B", "generar", lambda: None)])
        for _ in range(50):
            if g.de("ep02")["lote"]["terminado"]:
                break
            time.sleep(0.05)
        lote = g.de("ep02")["lote"]
        self.assertIn("clave", lote["parada"])
        self.assertIn("A", g.de("ep02")["errores"])


class PruebaExportar(unittest.TestCase):
    def test_exportar_solo_con_todo_aprobado(self):
        tmp, cfg = entorno()
        ep = abrir_episodio(cfg, "ep01")
        cli = ClienteFalso()
        for f in ep.filas:
            if f.es_generable and not ep.dependencia(f):
                generar_escena(ep, cfg, cli, f.id, aviso=nada, dormir=nada)
        with self.assertRaises(FaltanAprobaciones) as ctx:
            exportar(ep)
        self.assertEqual(len(ctx.exception.faltan), 77)
        for f in ep.filas:
            if f.es_generable and not ep.dependencia(f):
                ep.aprobar(f.id)
        generar_escena(ep, cfg, cli, "E01-061", aviso=nada, dormir=nada)
        ep.aprobar("E01-061")
        quitar_fondo(ep.aprobada("E01-002"))
        r = exportar(ep)
        self.assertEqual((r["imagenes"], r["placas"], r["sin_fondo"]), (78, 1, 1))
        carpeta = ep.exportadas
        self.assertTrue((carpeta / "E01-046.png").exists())  # repetir:E01-001
        self.assertTrue((carpeta / "E01-008.png").exists())  # solo_texto
        self.assertTrue((carpeta / "E01-002_sinfondo.png").exists())
        lista = (carpeta / "lista-montaje.csv").read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lista), 80)
        self.assertEqual(ep.leer_estado()["exportado"]["imagenes"], 78)


class PruebaFondo(unittest.TestCase):
    def test_quitar_fondo(self):
        tmp = Path(tempfile.mkdtemp())
        im = Image.new("RGB", (120, 80), "#D5E8C8")
        for x in range(40, 80):
            for y in range(20, 60):
                im.putpixel((x, y), (0, 0, 0) if x in (40, 79) or y in (20, 59) else (176, 119, 76))
        p = tmp / "a.png"
        im.save(p)
        d = quitar_fondo(p)
        with Image.open(d) as r:
            self.assertEqual(r.getpixel((2, 2))[3], 0)
            self.assertEqual(r.getpixel((60, 40))[3], 255)


class PruebaConfig(unittest.TestCase):
    def test_guardar_ajustes_y_clave(self):
        tmp, cfg = entorno()
        cfg.tamano, cfg.paralelo = "1K", 3
        guardar_config(cfg)
        otra = cargar_config(raiz=tmp)
        self.assertEqual((otra.tamano, otra.paralelo, otra.modelo), ("1K", 3, "gemini-nano-banana-2.1"))
        anterior = os.environ.get("GEMINI_API_KEY")
        try:
            guardar_clave("AIza-prueba-123", tmp / ".env")
            guardar_clave("AIza-prueba-456", tmp / ".env")
            texto = (tmp / ".env").read_text(encoding="utf-8")
            self.assertEqual(texto.count("GEMINI_API_KEY="), 1)
            self.assertIn("AIza-prueba-456", texto)
            with self.assertRaises(ValueError):
                guardar_clave("con espacios", tmp / ".env")
        finally:
            if anterior is None:
                os.environ.pop("GEMINI_API_KEY", None)
            else:
                os.environ["GEMINI_API_KEY"] = anterior


class PruebaWeb(unittest.TestCase):
    """La web completa, con un Gemini falso."""

    def setUp(self):
        from programa.galeria import servir

        self.tmp, self.cfg = entorno()
        self.cli = ClienteFalso(retraso=0.01)
        self.abiertas = []
        self.servidor, self.url, self.app = servir(self.cfg, puerto=0, abrir=False, cliente=self.cli, aviso=nada, dormir=nada,
                                                   abrir_carpeta=self.abiertas.append)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    def pedir(self, ruta, datos=None):
        req = urllib.request.Request(self.url.rstrip("/") + ruta, data=None if datos is None else json.dumps(datos).encode(),
                                     headers={"Content-Type": "application/json", **({} if datos is None else {"X-21DaysIn": "1"})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                cuerpo = r.read()
                return r.status, (json.loads(cuerpo) if r.headers.get_content_type() == "application/json" else cuerpo)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def esperar(self, nombre="ep01"):
        for _ in range(200):
            _, d = self.pedir(f"/api/ep/{nombre}")
            if not any(f["trabajo"] for f in d["filas"]):
                return d
            time.sleep(0.05)
        self.fail("no termina")

    def test_flujo_completo(self):
        codigo, html = self.pedir("/")
        self.assertEqual(codigo, 200)
        self.assertIn("Imágenes-Lucian".encode(), html)
        _, inicio = self.pedir("/api/inicio")
        self.assertEqual([e["nombre"] for e in inicio["episodios"]], ["ep01", "biblioteca"])
        _, d = self.pedir("/api/ep/ep01")
        self.assertEqual((len(d["por_generar"]), d["en_espera"]), (76, ["E01-061"]))
        self.assertAlmostEqual(d["coste_por_generar"], 77 * 0.0504, places=3)
        # aprobar la generación: una imagen por escena
        codigo, r = self.pedir("/api/ep/ep01/generar", {})
        self.assertEqual((codigo, r["encolados"]), (200, 76))
        d = self.esperar()
        self.assertEqual(len(self.cli.llamadas), 76)
        self.assertEqual(d["resumen"]["pendientes"], 76)
        self.assertTrue(all(len(f["versiones"]) == 1 for f in d["filas"] if f["generable"] and f["id"] != "E01-061"))
        # exportar está bloqueado
        codigo, r = self.pedir("/api/ep/ep01/exportar", {})
        self.assertEqual(codigo, 409)
        # corregir y regenerar desde la web
        self.assertEqual(self.pedir("/api/ep/ep01/corregir", {"id": "E01-006", "instruccion": ""})[0], 400)
        self.pedir("/api/ep/ep01/corregir", {"id": "E01-006", "instruccion": "Make the outlines thicker."})
        self.esperar()
        self.pedir("/api/ep/ep01/regenerar", {"id": "E01-007", "extra": "Smaller Gus."})
        d = self.esperar()
        f6 = next(f for f in d["filas"] if f["id"] == "E01-006")
        self.assertEqual(f6["actual"], "E01-006_v1_c1.png")
        # aprobar todo; E01-061 se encarga sola al aprobar E01-060
        for f in d["filas"]:
            if f["estado"] == "pendiente":
                codigo, r = self.pedir("/api/ep/ep01/aprobar", {"id": f["id"]})
                self.assertEqual(codigo, 200)
                if f["id"] == "E01-060":
                    self.assertEqual(r["siguientes"], ["E01-061"])
        d = self.esperar()
        self.pedir("/api/ep/ep01/aprobar", {"id": "E01-061"})
        codigo, r = self.pedir("/api/ep/ep01/exportar", {})
        self.assertEqual((codigo, r["imagenes"], r["placas"]), (200, 78, 1))
        self.pedir("/api/ep/ep01/abrir", {"cual": "exportadas"})
        self.assertEqual(self.abiertas[-1].name, "exportadas")
        # imágenes y seguridad de rutas
        codigo, datos = self.pedir("/mini/ep01/E01-006_v1.png")
        self.assertEqual((codigo, datos[:3]), (200, b"\xff\xd8\xff"))
        self.assertEqual(self.pedir("/img/ep01/..%2F..%2Fconfig.toml")[0], 404)
        self.assertEqual(self.pedir("/img/..%2Frefs/gus-master.jpg")[0], 400)

    def test_entornos_en_la_web(self):
        episodio_con_entornos(self.cfg)
        _, d = self.pedir("/api/ep/ep09")
        self.assertEqual(sorted(d["en_espera"]), ["E09-001", "E09-002", "E09-006"])
        codigo, r = self.pedir("/api/ep/ep09/generar", {})
        self.assertEqual(codigo, 200, r)
        d = self.esperar("ep09")
        self.assertEqual({f["id"]: f["estado"] for f in d["filas"]}["E09-001"], "espera")
        codigo, r = self.pedir("/api/ep/ep09/regenerar", {"id": "E09-001"})
        self.assertEqual(codigo, 400)
        self.assertIn("entorno E09-L01", r["error"])
        codigo, r = self.pedir("/api/ep/ep09/aprobar", {"id": "E09-L01"})
        self.assertEqual(sorted(r["siguientes"]), ["E09-001", "E09-002"])  # E09-006 espera además a E09-001
        d = self.esperar("ep09")
        estados = {f["id"]: f["estado"] for f in d["filas"]}
        errores = {f["id"]: f["error"] for f in d["filas"] if f["error"]}
        self.assertEqual((estados["E09-001"], estados["E09-006"]), ("pendiente", "espera"), errores)
        _, r = self.pedir("/api/ep/ep09/aprobar", {"id": "E09-001"})
        self.assertEqual(r["siguientes"], ["E09-006"])
        _, est = self.pedir("/api/ep/ep09/estilo")
        self.assertEqual([e["id"] for e in est["elementos"]], ["mochila", "salon", "movil"])
        self.assertIn("fernando", est["crear"])
        self.assertEqual(est["grupos"]["elementos"], "elementos:ep09")
        _, estudio = self.pedir("/api/estudio")
        self.assertIn("elemento:salon", estudio["destinos"]["ep09"])

    def test_errores_del_estudio_en_su_carpeta(self):
        self.app._registrar("estudio", "S1", "prueba")
        self.assertTrue((self.cfg.carpeta_estudio / "errores.log").exists())
        self.assertFalse((self.cfg.carpeta_episodios / "estudio").exists())
        # lo que dejó la v0.4.1 se mueve solo
        from programa.episodios import migrar_errores_estudio
        vieja = self.cfg.carpeta_episodios / "estudio"
        vieja.mkdir()
        (vieja / "errores.log").write_text("viejo error\n", encoding="utf-8")
        self.assertTrue(migrar_errores_estudio(self.cfg))
        self.assertFalse(vieja.exists())
        self.assertIn("viejo error", (self.cfg.carpeta_estudio / "errores.log").read_text(encoding="utf-8"))
        _, inicio = self.pedir("/api/inicio")
        self.assertNotIn("estudio", [e["nombre"] for e in inicio["episodios"]])
        self.assertEqual(inicio["moneda"]["codigo"], "EUR")
        _, ajustes = self.pedir("/api/ajustes")
        self.assertIn("EUR", ajustes["monedas"])
        codigo, r = self.pedir("/api/ajustes", {"moneda": "USD"})
        self.assertEqual(codigo, 200, r)
        _, inicio = self.pedir("/api/inicio")
        self.assertEqual(inicio["moneda"]["simbolo"], "US$")
        self.assertIn('moneda = "USD"', (self.cfg.raiz / "config.toml").read_text(encoding="utf-8"))

    def test_laboratorio_ajustes_y_nuevo(self):
        # el estilo de antes (común) se ha copiado a cada episodio
        self.assertTrue((self.cfg.carpeta_episodios / "ep01" / "bloques-prompt.toml").exists())
        self.assertTrue((self.cfg.carpeta_episodios / "ep01" / "refs" / "gus-master.jpg").exists())
        self.assertTrue(any("ep01" in m for m in self.app.migracion))
        _, r = self.pedir("/api/ep/ep01/lab-prompt", {"modo": "escena", "fondo_hex": "#1F2838", "escena_en": "Gus and Fernando"})
        self.assertIn("FERNANDO", r["bloques"])
        self.assertTrue(any("Fernando" in a for a in r["avisos"]))
        self.pedir("/api/ep/ep01/lab-generar", {"modo": "escena", "fondo_hex": "#1F2838", "escena_en": "Gus waving", "tamano": "1K"})
        for _ in range(100):
            _, lab = self.pedir("/api/ep/ep01/lab")
            if lab["pruebas"] and not lab["trabajos"]:
                break
            time.sleep(0.05)
        self.assertEqual(len(lab["pruebas"]), 1)
        archivo, grupo = lab["pruebas"][0]["archivo"], lab["pruebas"][0]["grupo"]
        self.assertEqual(self.pedir(f"/mini/{grupo}/{archivo}")[0], 200)
        self.assertEqual(self.pedir("/api/ep/ep01/estilo", {"grupo": grupo, "archivo": archivo})[0], 200)
        self.assertEqual(self.pedir("/api/ep/ep01/fernando", {"grupo": grupo, "archivo": archivo})[0], 200)
        self.assertEqual(self.pedir("/api/ep/ep01/estilo", {"grupo": "estudio", "archivo": archivo})[0], 400)
        _, estilo = self.pedir("/api/ep/ep01/estilo")
        self.assertEqual(len(estilo["refs"]["estilo"]), 1)
        self.assertEqual(estilo["refs"]["fernando"], "fernando.png")
        _, r = self.pedir("/api/ep/ep01/lab-prompt", {"modo": "objeto", "fondo_hex": "#D5E8C8", "escena_en": "a golden chocolate bar"})
        self.assertTrue(r["referencias"][0].startswith("laboratorio-"))
        self.assertFalse((self.cfg.raiz / "refs" / "fernando.png").exists())  # lo común no se toca
        # ajustes
        self.assertEqual(self.pedir("/api/ajustes", {"tamano": "8K"})[0], 400)
        self.assertEqual(self.pedir("/api/ajustes", {"tamano": "1K", "paralelo": 3})[0], 200)
        self.assertEqual(cargar_config(raiz=self.tmp).tamano, "1K")
        _, d = self.pedir("/api/ep/ep01")
        self.assertAlmostEqual(d["precio"], 0.0336)
        # añadir episodio desde la web
        texto = CSV_EP01.read_text(encoding="utf-8").replace("E01-", "E02-")
        codigo, r = self.pedir("/api/episodios/nuevo", {"nombre": "ep02", "archivo": "escenas-ep02.csv", "texto": texto,
                                                         "canal": "Otro canal", "titulo": "El segundo"})
        self.assertEqual((codigo, r["escenas"]), (200, 79))
        self.assertEqual(self.pedir("/api/episodios/nuevo", {"nombre": "../x", "archivo": "a.csv", "texto": texto})[0], 400)
        _, inicio = self.pedir("/api/inicio")
        self.assertEqual([e["nombre"] for e in inicio["episodios"]], ["ep01", "ep02", "biblioteca"])
        ep02 = inicio["episodios"][1]
        self.assertEqual((ep02["canal"], ep02["titulo"], ep02["sin_estilo"]), ("Otro canal", "El segundo", True))
        self.assertEqual(inicio["canales"], ["21 Days In", "Otro canal"])
        # sin estilo no se genera; se le copia el de otro episodio
        _, d = self.pedir("/api/ep/ep02")
        self.assertIn("ep01", d["con_estilo"])
        self.assertTrue(d["sin_estilo"])
        self.assertEqual(self.pedir("/api/ep/ep02/generar", {})[0], 400)
        self.assertEqual(self.pedir("/api/ep/ep02/copiar-estilo", {"desde": "ep01"})[0], 200)
        self.assertEqual(self.pedir("/api/ep/ep02/copiar-estilo", {"desde": "ep01"})[0], 400)  # no sustituye
        _, d = self.pedir("/api/ep/ep02")
        self.assertNotIn("sin_estilo", d)
        self.assertEqual(self.pedir("/api/ep/ep02/datos", {"canal": "21 Days In", "titulo": "Dos"})[0], 200)
        _, inicio = self.pedir("/api/inicio")
        self.assertEqual(inicio["canales"], ["21 Days In"])
        # un episodio nuevo puede traer ya el estilo de otro
        codigo, r = self.pedir("/api/episodios/nuevo", {"nombre": "ep04", "archivo": "escenas-ep04.csv", "estilo_de": "ep01",
                                                         "texto": texto.replace("E02-", "E04-")})
        self.assertEqual(codigo, 200, r)
        self.assertTrue((self.cfg.carpeta_episodios / "ep04" / "refs" / "gus-master.jpg").exists())
        _, comp = self.pedir("/api/ep/ep01/estilo-comprobar", {"texto": GUIA.read_text(encoding="utf-8")})
        self.assertFalse([x for x in comp["resultado"] if x["estado"] == "distinto"])
        # Estudio desde la web
        b = io.BytesIO()
        Image.new("RGB", (40, 30), "#D5E8C8").save(b, format="PNG")
        _, sub = self.pedir("/api/estudio/subir", {"nombre": "a.png", "datos": base64.b64encode(b.getvalue()).decode()})
        self.assertEqual(sub["grupo"], "entradas")
        self.assertEqual(self.pedir("/api/estudio/generar", {"prompt": "x", "adjuntos": [{"grupo": "../..", "archivo": "config.toml"}]})[0], 400)
        self.assertEqual(self.pedir("/api/estudio/generar", {"prompt": "x", "estilo_canal": True})[0], 400)  # ¿de qué episodio?
        codigo, _ = self.pedir("/api/estudio/generar", {"prompt": "Edit it", "editar": True, "formato": "1:1", "estilo_canal": True,
                                                         "estilo_ep": "ep01",
                                                         "adjuntos": [{"grupo": "entradas", "archivo": sub["archivo"]}, {"grupo": "refs:ep01", "archivo": "gus-master.jpg"}]})
        self.assertEqual(codigo, 200)
        for _ in range(100):
            _, est = self.pedir("/api/estudio")
            if est["resultados"] and not est["trabajos"]:
                break
            time.sleep(0.05)
        self.assertEqual(len(est["resultados"]), 1)
        self.assertEqual([a["archivo"] for a in est["resultados"][0]["adjuntos"]], [sub["archivo"], "gus-master.jpg"])
        self.assertTrue(any(r["etiqueta"] == "Imagen maestra de Gus" and r["ep"] == "ep01" for r in est["refs"]))
        self.assertIn("felt-tip", est["estilos"]["ep01"])
        self.assertIn("felt-tip", est["resultados"][0]["texto_enviado"])
        resultado = est["resultados"][0]["archivo"]
        self.assertEqual(self.pedir("/api/estudio/guardar-como", {"grupo": "estudio", "archivo": resultado, "destino": "gus_hoja"})[0], 400)
        _, g = self.pedir("/api/estudio/guardar-como", {"grupo": "estudio", "archivo": resultado, "destino": "gus_hoja", "episodio": "ep01"})
        self.assertEqual(g["archivo"], "gus-turnaround.png")
        _, estilo = self.pedir("/api/ep/ep01/estilo")
        self.assertEqual(estilo["refs"]["gus_hoja"], "gus-turnaround.png")
        self.assertIn("gus-turnaround.png", estilo["refs"]["versiones"])
        self.assertTrue((self.cfg.carpeta_episodios / "ep01" / "refs" / "anteriores").is_dir())
        self.assertTrue((self.cfg.raiz / "refs" / "gus-turnaround.jpg").exists())  # lo común no se toca
        # «Generar una imagen de prueba» de Ajustes va al Estudio
        self.assertEqual(self.pedir("/api/probar-clave", {})[0], 200)


class PruebaEstudio(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.cli = ClienteFalso()

    def b64(self, formato="PNG", color="#F4EBCF"):
        b = io.BytesIO()
        Image.new("RGB", (40, 30), color).save(b, format=formato)
        return base64.b64encode(b.getvalue()).decode()

    def test_subir(self):
        from programa import estudio

        p = estudio.subir(self.cfg, "mi foto.png", "data:image/png;base64," + self.b64())
        self.assertEqual((p.parent.name, p.suffix), ("entradas", ".png"))
        self.assertTrue(p.name.startswith("mi-foto-"))
        g = estudio.subir(self.cfg, "anim.gif", self.b64("GIF"))
        self.assertEqual(g.suffix, ".png")  # los formatos raros se pasan a PNG
        with self.assertRaises(ValueError):
            estudio.subir(self.cfg, "x.png", base64.b64encode(b"no es una imagen").decode())

    def test_crear_editar_y_seguir(self):
        from programa import estudio

        r = estudio.generar(self.cfg, self.cli, prompt="A cozy living room", adjuntos=[], formato="21:9", tamano="2K",
                            aviso=nada, dormir=nada)
        llamada = self.cli.llamadas[-1]
        self.assertEqual(llamada["response_format"]["aspect_ratio"], "21:9")
        self.assertEqual(llamada["input"], [{"type": "text", "text": "A cozy living room"}])
        self.assertEqual(r.parent, self.cfg.carpeta_estudio)
        # editar una imagen subida: va la primera, con «Edit…» y «Keep everything else…»
        sub = estudio.subir(self.cfg, "foto.jpg", self.b64("JPEG"))
        estudio.generar(self.cfg, self.cli, prompt="Remove the shadow.", adjuntos=[("entradas", sub)], formato="auto",
                        editar=True, mantener=True, estilo_canal=True, aviso=nada, dormir=nada)
        llamada = self.cli.llamadas[-1]
        self.assertNotIn("aspect_ratio", llamada["response_format"])
        self.assertEqual([p["type"] for p in llamada["input"]], ["image", "text"])
        texto = llamada["input"][-1]["text"]
        self.assertTrue(texto.startswith(estudio.TEXTO_EDITAR))
        self.assertTrue(texto.endswith(estudio.TEXTO_MANTENER))
        self.assertIn("No shadows at all", texto)
        # seguir editando: misma conversación
        estudio.generar(self.cfg, self.cli, prompt="Make it bigger.", adjuntos=[], siguiendo=r, aviso=nada, dormir=nada)
        self.assertEqual(self.cli.llamadas[-1]["previous_interaction_id"], "int-1")
        # si la conversación caducó, adjunta el resultado
        self.cli.guion = [ErrorAPI(404, "NOT_FOUND")]
        r4 = estudio.generar(self.cfg, self.cli, prompt="Smaller.", adjuntos=[], siguiendo=r, aviso=nada, dormir=nada)
        self.assertEqual([p["type"] for p in self.cli.llamadas[-1]["input"]], ["image", "text"])
        self.assertEqual(json.loads(r4.with_suffix(".json").read_text(encoding="utf-8"))["metodo"], "imagen_adjunta")
        with self.assertRaises(ValueError):
            estudio.generar(self.cfg, self.cli, prompt="x", adjuntos=[], formato="7:3", aviso=nada, dormir=nada)

    def test_guardar_como_referencia(self):
        from programa import estudio

        r = estudio.generar(self.cfg, self.cli, prompt="Gus", adjuntos=[], aviso=nada, dormir=nada)  # el falso devuelve PNG
        final = estudio.guardar_como(self.cfg, r, "gus_maestra")
        self.assertEqual(final.name, "gus-master.png")
        self.assertFalse((self.tmp / "refs" / "gus-master.jpg").exists())
        self.assertEqual(len(list((self.tmp / "refs" / "anteriores").glob("gus-master-*.jpg"))), 1)
        self.assertEqual(self.cfg.gus_maestra.name, "gus-master.png")
        estilo = estudio.guardar_como(self.cfg, r, "estilo")
        self.assertEqual(estilo.parent, self.cfg.carpeta_estilo)
        with self.assertRaises(ValueError):
            estudio.guardar_como(self.cfg, r, "otra-cosa")

    def test_png_con_extension_jpg(self):
        from programa.gemini import parte_imagen

        falso = self.tmp / "refs" / "gus-master.jpg"
        Image.new("RGBA", (20, 20), "#FFFFFF").save(falso, format="PNG")  # PNG guardado como .jpg
        self.assertEqual(parte_imagen(falso)["mime_type"], "image/png")


class PruebaSeguridadYArranque(unittest.TestCase):
    def test_solo_ordenes_de_la_propia_web(self):
        from programa.galeria import servir

        tmp, cfg = entorno()
        servidor, url, _ = servir(cfg, puerto=0, abrir=False, cliente=ClienteFalso(), aviso=nada, dormir=nada)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            def post(cabeceras):
                req = urllib.request.Request(url + "api/ep/ep01/generar", data=b"{}", method="POST", headers=cabeceras)
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status
                except urllib.error.HTTPError as e:
                    return e.code

            self.assertEqual(post({"Content-Type": "text/plain"}), 403)  # lo que podría mandar otra página
            self.assertEqual(post({"Content-Type": "application/json", "X-21DaysIn": "1", "Host": "malo.example.com"}), 403)
            self.assertEqual(post({"Content-Type": "application/json", "X-21DaysIn": "1"}), 200)
        finally:
            servidor.shutdown()
            servidor.server_close()

    def test_sustituye_una_version_anterior(self):
        from programa import galeria

        tmp, cfg = entorno()
        viejo, url, _ = galeria.servir(cfg, puerto=0, abrir=False, cliente=ClienteFalso(), aviso=nada, dormir=nada)
        puerto = viejo.server_address[1]
        hilo = threading.Thread(target=viejo.serve_forever, daemon=True)
        hilo.start()
        # misma versión: no se abre otra, se usa la que hay
        self.assertEqual(galeria.servir(cfg, puerto=puerto, abrir=False)[0], None)
        # otra versión: se le pide que se cierre y se ocupa su sitio. Los dos servidores
        # están en el mismo proceso, así que la primera consulta finge ser una versión vieja.
        real = galeria.quien_hay
        llamadas = []

        def quien_hay_falso(p):
            llamadas.append(p)
            datos = real(p)
            return {**datos, "huella": "version-vieja"} if datos and len(llamadas) == 1 else datos

        galeria.quien_hay = quien_hay_falso
        try:
            nuevo, _, _ = galeria.servir(cfg, puerto=puerto, abrir=False, cliente=ClienteFalso(), aviso=nada, dormir=nada)
        finally:
            galeria.quien_hay = real
        hilo.join(5)
        self.assertFalse(hilo.is_alive())
        self.assertEqual(nuevo.server_address[1], puerto)
        viejo.server_close()
        nuevo.server_close()

    def test_version_tan_antigua_que_no_sabe_cerrarse(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        from programa import galeria

        class Antigua(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):  # noqa: N802
                cuerpo = json.dumps({"app": galeria.IDENTIDAD, "version": "0.2.0"}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def do_POST(self):  # noqa: N802
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

        antigua = ThreadingHTTPServer(("127.0.0.1", 0), Antigua)
        threading.Thread(target=antigua.serve_forever, daemon=True).start()
        tmp, cfg = entorno()
        try:
            with self.assertRaises(galeria.VersionAnteriorAbierta) as ctx:
                galeria.servir(cfg, puerto=antigua.server_address[1], abrir=False)
            self.assertIn("Ciérrala", str(ctx.exception))
        finally:
            antigua.shutdown()
            antigua.server_close()


# --------------------------------------------------------------------------
CSV_ENTORNOS = """id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno
E09-L01,entornos,entorno,#7D90A3,,"a small station bedroom with a bed, a desk with a lamp and a small window",Habitación de la base,
E09-001,dias,escena,#7D90A3,4,Gus sitting on his bed looking at the window,,E09-L01
E09-002,dias,escena,#1F2838,4,Gus at the desk writing in a diary,,E09-L01
E09-003,dias,primer_plano,#7D90A3,3,Gus facing the viewer,,E09-L01
E09-004,casa,escena,#D5E8C8,4,Gus on his couch with his backpack,,salon
E09-005,casa,objeto,#D5E8C8,3,a smartphone vibrating,,
E09-006,dias,escena,#7D90A3,3,same shot as E09-001 but Gus is asleep,,E09-L01
"""


def episodio_con_entornos(cfg, texto=CSV_ENTORNOS):
    carpeta = cfg.carpeta_episodios / "ep09"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "escenas-ep09.csv").write_text(texto, encoding="utf-8")
    dar_estilo(cfg, carpeta)
    return abrir_episodio(cfg, "ep09")


class PruebaElementosYEntornos(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.cli = ClienteFalso()

    def poner_elemento(self, id_, color="#C8413B"):
        self.cfg.carpeta_elementos.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (40, 40), color).save(self.cfg.carpeta_elementos / f"{id_}.png")

    def gen(self, ep, id_):
        return generar_escena(ep, self.cfg, self.cli, id_, aviso=nada, dormir=nada)

    def test_csv_con_entornos(self):
        ep = episodio_con_entornos(self.cfg)
        f = {x.id: x for x in ep.filas}
        self.assertTrue(f["E09-L01"].es_entorno)
        self.assertEqual((f["E09-001"].entorno, f["E09-004"].entorno), ("E09-L01", "salon"))
        self.assertEqual(f["E09-003"].entorno, "")  # en un primer plano no se usa
        self.assertIn("objeto", __import__("programa.escenas", fromlist=["x"]).MODOS_CON_ENTORNO)
        self.assertTrue(any("E09-003" in a for a in ep.avisos))
        self.assertEqual(ep.esperas(f["E09-006"]), ["E09-001", "E09-L01"])
        # el CSV de siempre (sin la columna) sigue valiendo
        self.assertEqual(len(leer_escenas(CSV_EP01)[0]), 79)
        # un entorno que apunta a una escena normal es un error
        malo = CSV_ENTORNOS.replace(",,E09-L01\nE09-002", ",,E09-005\nE09-002")
        with self.assertRaises(ErrorCSV):
            episodio_con_entornos(self.cfg, malo)

    def test_entorno_del_episodio_se_genera_primero(self):
        ep = episodio_con_entornos(self.cfg)
        filas = {f["id"]: f for f in plan(ep, self.cfg)}
        self.assertEqual(filas["E09-L01"]["estado"], "sin_imagen")
        self.assertEqual(filas["E09-L01"]["usan_entorno"], ["E09-001", "E09-002", "E09-006"])
        self.assertEqual((filas["E09-001"]["estado"], filas["E09-001"]["espera_a"]), ("espera", "E09-L01"))
        self.assertIn("ENTORNO", filas["E09-001"]["bloques"])
        self.assertIn("entorno E09-L01 (cuando lo apruebes)", filas["E09-001"]["referencias"])
        listos, espera = por_generar(list(filas.values()))
        self.assertIn("E09-L01", listos)
        self.assertEqual(set(espera), {"E09-001", "E09-002", "E09-006"})
        with self.assertRaises(ValueError):
            self.gen(ep, "E09-001")
        # el entorno: vacío, con su plantilla y referencias de estilo (aquí, la maestra)
        self.gen(ep, "E09-L01")
        texto = self.cli.llamadas[-1]["input"][-1]["text"]
        self.assertTrue(texto.startswith("Draw an empty 16:9 wide shot of this place with no characters"))
        ep.aprobar("E09-L01")
        ruta = self.gen(ep, "E09-001")
        partes = self.cli.llamadas[-1]["input"]
        self.assertEqual([x["type"] for x in partes], ["image", "image", "image", "text"])  # Gus, hoja de vistas y entorno
        self.assertIn("This scene takes place in the place shown in the attached reference image", partes[-1]["text"])
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["entorno"], "E09-L01: E09-L01_v1.png")
        self.assertFalse({f["id"]: f for f in plan(ep, self.cfg)}["E09-001"]["prompt_cambiado"])

    def test_elementos_fijos(self):
        ep = episodio_con_entornos(self.cfg)
        filas = {f["id"]: f for f in plan(ep, self.cfg)}
        # sin imágenes todavía: avisa y no añade sus frases
        self.assertTrue(any("Mochila de Gus" in a for a in filas["E09-004"]["avisos"]))
        self.assertTrue(any("Salón de Gus" in a for a in filas["E09-004"]["avisos"]))
        self.assertNotIn("ENTORNO", filas["E09-004"]["bloques"])
        self.poner_elemento("mochila")
        self.poner_elemento("salon", "#D5E8C8")
        self.poner_elemento("movil", "#333333")
        self.gen(ep, "E09-004")
        partes = self.cli.llamadas[-1]["input"]
        self.assertEqual(len([x for x in partes if x["type"] == "image"]), 4)  # Gus, hoja, mochila, salón
        texto = partes[-1]["text"]
        self.assertIn("Gus's backpack is the red backpack in the attached reference image", texto)
        self.assertIn("This scene takes place in the place shown", texto)
        self.assertLess(texto.index("backpack is the red"), texto.index("This scene takes place"))
        self.assertLess(texto.index("This scene takes place"), texto.index("The background color is #D5E8C8."))
        self.assertNotIn("two or three simple shapes", texto)  # con entorno, el fondo es solo el color
        self.gen(ep, "E09-005")
        self.assertIn("Gus's phone is the one in the attached reference image", self.cli.llamadas[-1]["input"][-1]["text"])
        # en el Laboratorio, el salón entra por la palabra «living room»
        generar_prueba(self.cfg, self.cli, "escena", "#D5E8C8", "Gus standing in his living room", tamano="1K", aviso=nada, dormir=nada)
        self.assertIn("This scene takes place", self.cli.llamadas[-1]["input"][-1]["text"])

    def test_aviso_si_se_pega_el_prompt_entero(self):
        b = prompts.cargar(self.cfg.ruta_bloques)
        pegado = ("Using the attached images as the exact reference for character and drawing style, draw a 16:9 scene: "
                  "Gus standing in his living room. Draw it in the same crude meme-comic style as the attached reference: "
                  "very thick outlines. A few grey scribbles under the feet as a shadow.")
        m = montar(self.cfg, "escena", pegado, "#D5E8C8", "", b)
        self.assertTrue(any("ya trae texto del prompt" in a for a in m.avisos))
        m2 = montar(self.cfg, "escena", "Gus standing in the middle of his living room, overjoyed, arms up in the air", "#D5E8C8", "", b)
        self.assertFalse(any("ya trae texto del prompt" in a for a in m2.avisos))

    def test_revision_de_prompts_22_10(self):
        b = prompts.cargar(self.cfg.ruta_bloques)
        Image.new("RGB", (20, 20), "#3E9B4F").save(self.cfg.raiz / "refs" / "fernando.jpg")
        # sin Gus: la imagen maestra va solo como estilo y se dice
        m = montar(self.cfg, "escena", "a row of faceless human silhouettes waving from the door of a boxy research station", "#B8C7D3", "", b)
        self.assertEqual([r.name for r in m.refs], ["gus-master.jpg"])
        self.assertIn("SOLO ESTILO", m.bloques)
        self.assertIn("do not draw the capybara", m.prompt)
        self.assertIn("Adults are about 1.7 m tall.", m.prompt)
        self.assertTrue(m.prompt.startswith("Draw a 16:9 medium-wide shot that shows the place: a row of faceless"))
        self.assertNotIn("reference for character", m.prompt)
        self.assertIn("There is no capybara in this image.", m.prompt)
        self.assertEqual(m.bloques[0], "plantilla escena (solo estilo)")
        m = montar(self.cfg, "objeto", "three chunky generators side by side", "#B8C7D3", "", b)
        self.assertTrue(m.prompt.startswith("Draw the object or objects as the main subject of a 16:9 shot, in the place where they are"))
        self.assertIn("two or three simple shapes that suggest the place", m.prompt)
        self.assertNotIn("no objects or shapes", m.prompt)
        self.assertIn("SOLO ESTILO", m.bloques)
        # con Gus no hace falta
        m = montar(self.cfg, "escena", "Gus on a treadmill", "#B8C7D3", "", b)
        self.assertNotIn("SOLO ESTILO", m.bloques)
        self.assertTrue(m.prompt.startswith("Using the attached images as the exact reference for character"))
        # Gus y Fernando juntos: Fernando a escala
        m = montar(self.cfg, "escena", "Gus hugging Fernando", "#7D90A3", "", b)
        self.assertIn("GUS y FERNANDO", m.bloques)
        self.assertIn("less than half of Gus's height", m.prompt)
        m = montar(self.cfg, "escena", "Fernando alone on a desk", "#7D90A3", "", b)
        self.assertNotIn("GUS y FERNANDO", m.bloques)
        self.assertNotIn("Gus", m.prompt.split("Draw it in the same")[0])
        # Fernando solo en primer plano: su referencia, sin «head and shoulders» ni frase de estilo
        m = montar(self.cfg, "primer_plano", "Fernando alone, losing his first frond", "#7D90A3", "", b)
        self.assertEqual([r.name for r in m.refs], ["fernando.jpg"])
        self.assertNotIn("head and shoulders", m.prompt)
        self.assertNotIn("GUS en primer_plano", m.bloques)
        self.assertIn("Fernando is the potted fern in the attached reference image", m.prompt)
        self.assertNotIn("SOLO ESTILO", m.bloques)
        # Gus en primer plano: del pecho para arriba
        m = montar(self.cfg, "primer_plano", "Gus facing the viewer", "#D5E8C8", "", b)
        self.assertIn("GUS en primer_plano", m.bloques)
        self.assertIn("show Gus from the chest up", m.prompt)
        # la hoja de estados de Fernando lleva su referencia
        m = montar(self.cfg, "hoja_fernando", "", "#F4EBCF", "", b)
        self.assertEqual([r.name for r in m.refs], ["fernando.jpg"])
        self.assertIn("four times side by side", m.prompt)
        # un objeto en casa lleva el salón (y el móvil, si hay imagen)
        self.poner_elemento("salon", "#D5E8C8")
        self.poner_elemento("movil", "#333333")
        m = montar(self.cfg, "objeto", "a smartphone vibrating on a couch cushion at home", "#D5E8C8", "", b)
        self.assertEqual([r.name for r in m.refs], ["gus-master.jpg", "movil.png", "salon.png"])
        self.assertIn("ENTORNO", m.bloques)
        self.assertIn("BACKGROUND con entorno", m.bloques)
        # «at home» activa el salón
        self.poner_elemento("salon", "#D5E8C8")
        m = montar(self.cfg, "escena", "Gus on his couch at home with a blanket", "#D5E8C8", "", b)
        self.assertIn("salon.png", [r.name for r in m.refs])
        self.assertIn("BACKGROUND con entorno", m.bloques)

    def test_exportar_sin_entornos(self):
        ep = episodio_con_entornos(self.cfg)
        self.poner_elemento("salon")
        self.gen(ep, "E09-L01")
        ep.aprobar("E09-L01")
        for i in ("E09-001", "E09-002", "E09-003", "E09-004", "E09-005"):
            self.gen(ep, i)
            ep.aprobar(i)
        self.gen(ep, "E09-006")
        ep.aprobar("E09-006")
        r = exportar(ep)
        nombres = sorted(x.name for x in ep.exportadas.iterdir())
        self.assertNotIn("E09-L01.png", nombres)
        self.assertEqual(r["imagenes"], 6)
        lista = (ep.exportadas / "lista-montaje.csv").read_text(encoding="utf-8-sig")
        self.assertNotIn("E09-L01", lista)

    def test_guardar_elemento_desde_el_estudio(self):
        from programa import estudio as est

        self.assertIn("elemento:mochila", est.destinos(self.cfg))
        origen = self.tmp / "m.png"
        Image.new("RGB", (30, 30), "#C8413B").save(origen)
        final = est.guardar_como(self.cfg, origen, "elemento:mochila")
        self.assertEqual(final, self.cfg.carpeta_elementos / "mochila.png")
        Image.new("RGB", (30, 30), "#AA0000").save(origen, format="JPEG")
        final2 = est.guardar_como(self.cfg, origen, "elemento:mochila")
        self.assertEqual(final2.name, "mochila.jpg")
        self.assertFalse(final.exists())
        self.assertEqual(len(list((self.tmp / "refs" / "anteriores").glob("mochila-*.png"))), 1)
        with self.assertRaises(ValueError):
            est.guardar_como(self.cfg, origen, "elemento:no-existe")


CSV_ELEMENTOS = """id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos
E08-L01,entornos,entorno,#1F2838,,"a small station bedroom: a bed and a desk with a drawer",Habitación,,
E08-O01,elementos,elemento,#F4EBCF,,"the golden chocolate bar alone, front view: a thick chocolate bar in a golden wrapper (#E8B923)",Chocolatina dorada,,
E08-O02,elementos,elemento,#F4EBCF,,"Gus alone, standing, front view, wearing his polar outfit over his usual clothes: a mustard parka (#E3B23C)",Gus con el traje polar,,
E08-O03,elementos,elemento,#F4EBCF,,"the doctor alone, standing, front view: a faceless dark grey human silhouette in a white coat",La médica,,
E08-O04,elementos,elemento,#F4EBCF,,"the chef alone, standing, front view: a faceless dark grey human silhouette in a chef's hat",El cocinero,,
E08-001,a,escena,#1F2838,2,Gus in his polar outfit putting the golden chocolate bar into the desk drawer,,E08-L01,E08-O02|E08-O01
E08-002,a,primer_plano,#1F2838,2,"Gus in his polar outfit, proud",,,E08-O02
E08-003,a,objeto,#1F2838,2,the golden chocolate bar on the desk of Gus's station bedroom,,E08-L01,E08-O01
E08-004,a,escena,#1F2838,2,Gus in his polar outfit between the doctor silhouette and the chef silhouette,,,E08-O02 | E08-O03|E08-O04
E08-005,a,escena,#1F2838,2,"same shot as E08-004, but Gus waves",,,
E08-006,a,solo_texto,#1F2838,2,,Rótulo,,
E08-007,a,primer_plano,#1F2838,2,Gus facing the viewer,,,
"""
CSV_EP01_V3 = RAIZ / "tests" / "fixtures" / "escenas-ep01-v3.csv"


def episodio_con_elementos(cfg, texto=CSV_ELEMENTOS):
    carpeta = cfg.carpeta_episodios / "ep08"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "escenas-ep08.csv").write_text(texto, encoding="utf-8")
    dar_estilo(cfg, carpeta)
    return abrir_episodio(cfg, "ep08")


class PruebaElementosDelVideo(unittest.TestCase):
    """v0.5: columna «elementos» y modo «elemento» (guion v3 del ep. 1)."""

    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.cli = ClienteFalso()

    def gen(self, ep, id_):
        return generar_escena(ep, self.cfg, self.cli, id_, aviso=nada, dormir=nada)

    def aprobar_todo(self, ep, ids):
        for i in ids:
            self.gen(ep, i)
            ep.aprobar(i)

    def test_csv_v3_del_ep01(self):
        filas, avisos = leer_escenas(CSV_EP01_V3)
        self.assertEqual(avisos, [])
        self.assertEqual(len(filas), 205)
        self.assertEqual(sum(f.es_generable for f in filas), 201)
        self.assertEqual(sum(f.es_elemento for f in filas), 9)
        self.assertEqual(sum(f.es_entorno for f in filas), 7)
        f = {x.id: x for x in filas}
        self.assertEqual(f["E01-011"].elementos, ["E01-O03", "E01-O09"])
        self.assertEqual(f["E01-011"].entorno, "E01-L02")
        self.assertIsNone(f["E01-O02"].depende_de)  # «E01-O02» no es un «same shot as»
        # y su plan: 16 referencias y 61 escenas empiezan ya; el resto espera
        tmp = self.cfg.carpeta_episodios / "ep03"
        tmp.mkdir(parents=True)
        shutil.copy(CSV_EP01_V3, tmp / "escenas-ep03.csv")
        filas_plan = plan(abrir_episodio(self.cfg, "ep03"), self.cfg)
        listos, espera = por_generar(filas_plan)
        self.assertEqual((len(listos), len(espera)), (77, 124))
        self.assertTrue(all(x["cuenta"].get("personajes", 0) <= 4 for x in filas_plan))
        e011 = next(x for x in filas_plan if x["id"] == "E01-011")
        self.assertEqual(e011["esperas"], ["E01-L02", "E01-O03", "E01-O09"])

    def test_contrato_de_la_columna(self):
        ep = episodio_con_elementos(self.cfg)
        f = {x.id: x for x in ep.filas}
        self.assertEqual(f["E08-004"].elementos, ["E08-O02", "E08-O03", "E08-O04"])  # con espacios alrededor de «|»
        self.assertTrue(f["E08-O01"].es_elemento and f["E08-O01"].es_referencia)
        self.assertEqual(ep.esperas(f["E08-001"]), ["E08-L01", "E08-O02", "E08-O01"])
        self.assertEqual(ep.esperas(f["E08-005"]), ["E08-004"])
        # un elemento que no existe o que no es de modo elemento: error
        for malo, trozo in ((CSV_ELEMENTOS.replace("E08-O02|E08-O01", "E08-O02|E08-O09"), "E08-O09 no está en el CSV"),
                            (CSV_ELEMENTOS.replace("E08-O02|E08-O01", "E08-O02|E08-002"), "E08-002 no es una fila de modo elemento")):
            with self.assertRaises(ErrorCSV) as ctx:
                episodio_con_elementos(self.cfg, malo)
            self.assertIn(trozo, str(ctx.exception))
        # en un solo_texto se ignora, con aviso; un elemento que nadie cita, también avisa
        ep = episodio_con_elementos(self.cfg, CSV_ELEMENTOS.replace("E08-006,a,solo_texto,#1F2838,2,,Rótulo,,", "E08-006,a,solo_texto,#1F2838,2,,Rótulo,,E08-O01")
                                    .replace("E08-O02 | E08-O03|E08-O04", "E08-O02|E08-O03"))
        self.assertEqual(ep.fila("E08-006").elementos, [])
        self.assertTrue(any("E08-006" in a and "elementos" in a for a in ep.avisos))
        self.assertTrue(any(a.startswith("E08-O04: ninguna escena") for a in ep.avisos))
        # cabecera con solo «elementos» (sin «entorno») también vale
        sin_entorno = "id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,elementos\nE07-O01,elementos,elemento,#F4EBCF,,the red cup alone,Taza,\nE07-001,a,escena,#B8C7D3,2,Gus with the red cup,,E07-O01\n"
        p = self.tmp / "e.csv"
        p.write_text(sin_entorno, encoding="utf-8")
        filas, _ = leer_escenas(p)
        self.assertEqual(filas[1].elementos, ["E07-O01"])

    def test_elementos_se_generan_primero_en_1_1(self):
        ep = episodio_con_elementos(self.cfg)
        filas = {f["id"]: f for f in plan(ep, self.cfg)}
        for i in ("E08-L01", "E08-O01", "E08-O02", "E08-O03", "E08-O04", "E08-007"):
            self.assertEqual(filas[i]["estado"], "sin_imagen", i)
        self.assertEqual((filas["E08-001"]["estado"], filas["E08-001"]["espera_a"]), ("espera", "E08-L01"))
        self.assertEqual(filas["E08-O01"]["usan_elemento"], ["E08-001", "E08-003"])
        self.assertEqual((filas["E08-O02"]["tipo_elemento"], filas["E08-O03"]["tipo_elemento"], filas["E08-O01"]["tipo_elemento"]),
                         ("ropa", "personaje", "objeto"))
        self.assertIn("elemento E08-O02 (cuando lo apruebes)", filas["E08-001"]["referencias"])
        self.assertIn("ROPA DE GUS (E08-O02)", filas["E08-001"]["bloques"])
        with self.assertRaises(ValueError):
            self.gen(ep, "E08-002")
        # la ropa de Gus: plantilla con Gus, sus dos imágenes, GUS y fondo crema sin objetos, en 1:1
        self.gen(ep, "E08-O02")
        llamada = self.cli.llamadas[-1]
        self.assertEqual(llamada["response_format"]["aspect_ratio"], "1:1")
        texto = llamada["input"][-1]["text"]
        self.assertTrue(texto.startswith("Using the attached images as the exact reference for the character and the drawing style, draw a 1:1 reference image"))
        self.assertIn("Gus is the capybara in the attached reference images", texto)
        self.assertIn("The background is one flat solid color (#F4EBCF) with no objects or shapes", texto)
        self.assertNotIn("this is a medium-wide shot, not a close-up", texto)  # GUS en escena no va
        self.assertEqual(len([x for x in llamada["input"] if x["type"] == "image"]), 2)
        # un objeto o una silueta: la maestra solo por el estilo
        self.gen(ep, "E08-O01")
        texto = self.cli.llamadas[-1]["input"][-1]["text"]
        self.assertTrue(texto.startswith("Using the attached image only as a reference for the drawing style, draw a 1:1 reference image"))
        self.assertIn("There is no capybara in this image.", texto)
        self.assertIn("do not draw the capybara", texto)
        self.gen(ep, "E08-O03")
        self.assertIn("Adults are about 1.7 m tall.", self.cli.llamadas[-1]["input"][-1]["text"])
        # una corrección de un elemento sigue en 1:1
        corregir_escena(ep, self.cfg, self.cli, "E08-O03", "Make the coat whiter.", aviso=nada, dormir=nada)
        self.assertEqual(self.cli.llamadas[-1]["response_format"]["aspect_ratio"], "1:1")
        # las escenas siguen en 16:9
        self.gen(ep, "E08-007")
        self.assertEqual(self.cli.llamadas[-1]["response_format"]["aspect_ratio"], "16:9")

    def test_escena_con_sus_elementos_aprobados(self):
        ep = episodio_con_elementos(self.cfg)
        self.aprobar_todo(ep, ["E08-L01", "E08-O02"])
        with self.assertRaises(ValueError) as ctx:
            self.gen(ep, "E08-001")
        self.assertIn("E08-O01", str(ctx.exception))
        self.aprobar_todo(ep, ["E08-O01"])
        ruta = self.gen(ep, "E08-001")
        partes = self.cli.llamadas[-1]["input"]
        self.assertEqual(len([x for x in partes if x["type"] == "image"]), 5)  # Gus, hoja, traje, chocolatina, habitación
        texto = partes[-1]["text"]
        self.assertIn("In this scene Gus wears the outfit shown in the attached reference image of Gus with the cream background", texto)
        self.assertIn("The golden chocolate bar is the one in the attached reference image with the cream background", texto)
        self.assertLess(texto.index("In this scene Gus wears"), texto.index("This scene takes place"))
        self.assertLess(texto.index("The golden chocolate bar is"), texto.index("This scene takes place"))
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["elementos"], ["E08-O02: E08-O02_v1.png", "E08-O01: E08-O01_v1.png"])
        self.assertFalse({f["id"]: f for f in plan(ep, self.cfg)}["E08-001"]["prompt_cambiado"])
        # un primer plano también lleva su elemento
        self.gen(ep, "E08-002")
        self.assertIn("In this scene Gus wears", self.cli.llamadas[-1]["input"][-1]["text"])

    def test_objeto_no_mete_a_gus(self):
        b = prompts.cargar(self.cfg.ruta_bloques)
        m = montar(self.cfg, "objeto", "a paper plane ticket lying on the desk of Gus's station bedroom, next to his phone", "#B8C7D3", "", b)
        self.assertNotIn("GUS", m.bloques)
        self.assertIn("SOLO ESTILO", m.bloques)
        self.assertEqual([r.name for r in m.refs], ["gus-master.jpg"])
        self.assertNotIn("Gus is the capybara", m.prompt)
        m = montar(self.cfg, "fondo", "flat snow with a silhouette far away", "#B8C7D3", "", b)
        self.assertNotIn("HUMANS", m.bloques)
        # Fernando sí, porque puede ser el objeto protagonista
        Image.new("RGB", (20, 20), "#3E9B4F").save(self.cfg.raiz / "refs" / "fernando.jpg")
        m = montar(self.cfg, "objeto", "Fernando, wilting, on the desk of Gus's station bedroom", "#7D90A3", "", b)
        self.assertIn("FERNANDO", m.bloques)
        self.assertNotIn("GUS y FERNANDO", m.bloques)
        # en una escena, «Gus's paw» sigue siendo Gus
        m = montar(self.cfg, "escena", "extreme close-up of Gus's paw over his phone", "#D5E8C8", "", b)
        self.assertIn("GUS", m.bloques)

    def test_limite_de_imagenes_de_personajes(self):
        ep = episodio_con_elementos(self.cfg)
        self.aprobar_todo(ep, ["E08-O02", "E08-O03", "E08-O04"])
        f = {x["id"]: x for x in plan(ep, self.cfg)}["E08-004"]
        self.assertEqual(f["estado"], "sin_imagen")
        self.assertTrue(any("se quita la hoja de vistas" in a for a in f["avisos"]))
        self.assertNotIn("gus-turnaround.jpg", f["referencias"])
        self.assertEqual(f["cuenta"], {"personajes": 4, "objetos": 0, "total": 4})
        # una más ya no cabe: avisa
        b = prompts.cargar(self.cfg.ruta_bloques)
        from programa.generar import ElementoVideo, elementos_de
        extra = elementos_de(ep, self.cfg, ep.fila("E08-004"), b) + [ElementoVideo("E08-O09", "Otra", "personaje", "The nurse", ep.aprobada("E08-O03"))]
        m = montar(self.cfg, "escena", ep.fila("E08-004").escena_en, "#1F2838", "", b, None, extra)
        self.assertTrue(any("5 imágenes de personajes" in a for a in m.avisos))

    def test_exportar_sin_elementos(self):
        ep = episodio_con_elementos(self.cfg)
        self.aprobar_todo(ep, ["E08-L01", "E08-O01", "E08-O02", "E08-O03", "E08-O04", "E08-001", "E08-002", "E08-003",
                               "E08-004", "E08-005", "E08-007"])
        r = exportar(ep)
        nombres = sorted(x.name for x in ep.exportadas.iterdir())
        self.assertFalse([n for n in nombres if "-O0" in n or "-L0" in n])
        self.assertEqual(r["imagenes"], 6)
        lista = (ep.exportadas / "lista-montaje.csv").read_text(encoding="utf-8-sig")
        self.assertNotIn("E08-O01", lista)

    def test_aprobar_elementos_encarga_las_escenas(self):
        from programa.galeria import App

        app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)
        ep = episodio_con_elementos(self.cfg)
        r = app.generar_todo("ep08")
        self.assertEqual(r["encolados"], 6)  # el entorno, los 4 elementos y el primer plano sin nada
        self.esperar(app, "ep08")
        for i in ("E08-L01", "E08-O02"):
            self.assertEqual(app.aprobar("ep08", i)["siguientes"], ["E08-002"] if i == "E08-O02" else [])
        self.esperar(app, "ep08")
        self.assertEqual(app.aprobar("ep08", "E08-O01")["siguientes"], ["E08-001", "E08-003"])
        self.esperar(app, "ep08")
        self.assertIsNotNone(ep.actual("E08-001"))
        with self.assertRaises(ValueError) as ctx:
            app.una("ep08", "E08-004", "regenerar", {})
        self.assertIn("el elemento E08-O03", str(ctx.exception))

    def esperar(self, app, grupo):
        for _ in range(400):
            if not app.gestor.de(grupo)["trabajos"]:
                return
            time.sleep(0.02)
        self.fail("no termina")

    def test_laboratorio_con_una_fila_del_episodio(self):
        from programa.galeria import App, grupo_lab

        app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)
        episodio_con_elementos(self.cfg)
        lab = app.laboratorio("ep08")
        ids = [f["id"] for f in lab["filas"]]
        self.assertIn("E08-O02", ids)
        self.assertNotIn("E08-005", ids)  # las «same shot as» se prueban en el episodio
        fila = {"id": "E08-001"}
        r = app.lab_prompt("ep08", "escena", "#1F2838", "Gus in his polar outfit putting the golden chocolate bar into the desk drawer", "", fila)
        self.assertTrue(any("E08-O02" in a and "genérala antes aquí" in a for a in r["avisos"]))
        self.assertNotIn("ROPA DE GUS (E08-O02)", r["bloques"])
        # prueba del traje en el Laboratorio del episodio: 1:1, en su carpeta y guarda de qué fila es
        app.lab_generar("ep08", "elemento", "#F4EBCF", lab["filas"][2]["escena_en"], "", "1K", {"id": "E08-O02"})
        self.esperar(app, grupo_lab("ep08"))
        self.assertEqual(self.cli.llamadas[-1]["response_format"]["aspect_ratio"], "1:1")
        prueba = app.laboratorio("ep08")["pruebas"][0]
        self.assertEqual((prueba["fila"], prueba["al_episodio"], prueba["formato"], prueba["grupo"]),
                         ("ep08/E08-O02", True, "1:1", "lab:ep08"))
        self.assertTrue((self.cfg.carpeta_episodios / "ep08" / "laboratorio" / prueba["archivo"]).exists())
        self.assertEqual(app.laboratorio("ep01")["pruebas"], [])  # cada episodio, su Laboratorio
        # la escena ya lo lleva en el Laboratorio
        r = app.lab_prompt("ep08", "escena", "#1F2838", "Gus in his polar outfit putting the golden chocolate bar into the desk drawer", "", fila)
        self.assertIn("ROPA DE GUS (E08-O02)", r["bloques"])
        self.assertIn(f"E08-O02: {prueba['archivo']}", r["referencias"])
        # y pasa al episodio como aprobada, sin volver a generarla
        n = len(self.cli.llamadas)
        with self.assertRaises(ValueError):
            app.lab_al_episodio("ep01", "lab:ep08", prueba["archivo"])  # desde otro episodio, no
        res = app.lab_al_episodio("ep08", "lab:ep08", prueba["archivo"])
        self.assertEqual(len(self.cli.llamadas), n)
        ep = abrir_episodio(self.cfg, "ep08")
        self.assertEqual(ep.aprobada("E08-O02").name, res["archivo"])
        f = {x["id"]: x for x in plan(ep, self.cfg.para_episodio(ep.carpeta))}["E08-O02"]
        self.assertEqual(f["estado"], "aprobada")
        self.assertFalse(f["prompt_cambiado"])
        # una escena no pasa al episodio desde el Laboratorio
        app.lab_generar("ep08", "escena", "#1F2838", "Gus in his polar outfit, proud", "", "1K", {"id": "E08-002"})
        self.esperar(app, grupo_lab("ep08"))
        with self.assertRaises(ValueError):
            app.lab_al_episodio("ep08", "lab:ep08", app.laboratorio("ep08")["pruebas"][0]["archivo"])
        # el gasto del Laboratorio cuenta en el episodio
        self.assertIn("ep08", app.inicio()["gasto"]["por_grupo"])


class PruebaCortesDelNavegador(unittest.TestCase):
    def test_un_corte_no_escribe_el_error(self):
        from programa.galeria import ServidorWeb

        salida = io.StringIO()
        servidor = ServidorWeb.__new__(ServidorWeb)
        try:
            raise ConnectionAbortedError(10053, "Se ha anulado una conexión")
        except ConnectionAbortedError:
            with unittest.mock.patch("sys.stderr", salida):
                ServidorWeb.handle_error(servidor, None, ("127.0.0.1", 1))
        self.assertEqual(salida.getvalue(), "")


class PruebaGasto(unittest.TestCase):
    """Lo gastado en Gemini, con los tokens que devuelve Google en cada imagen."""

    USO = {"total_input_tokens": 3743, "total_output_tokens": 1606, "total_thought_tokens": 1811,
           "output_tokens_by_modality": [{"modality": "image", "tokens": 1120}]}

    def setUp(self):
        self.tmp, self.cfg = entorno()

    def test_coste_de_una_imagen(self):
        from programa.precios import coste_de

        # 3743×1,5 + (486 + 1811)×7,5 + 1120×30, por millón
        self.assertAlmostEqual(coste_de({"uso": self.USO, "modelo": "gemini-nano-banana-2.1"}), 0.056442, places=6)
        self.assertEqual(coste_de({"coste_estimado_usd": 0.05}), 0.05)
        self.assertEqual(coste_de({}), 0)

    def _imagen(self, carpeta, nombre, meta):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / f"{nombre}.png").write_bytes(b"png")
        (carpeta / f"{nombre}.json").write_text(json.dumps(meta), encoding="utf-8")

    def test_resumen_suma_episodios_laboratorio_y_estudio(self):
        from programa import gasto

        hoy = datetime.date.today().isoformat()
        base = {"uso": self.USO, "modelo": "gemini-nano-banana-2.1", "formato_respuesta": {"image_size": "1K"}}
        img = self.cfg.carpeta_episodios / "ep09" / "imagenes"
        self._imagen(img, "E09-001_v1", {**base, "fecha": hoy + "T10:00:00"})
        self._imagen(img, "E09-002_v1", {**base, "fecha": "2026-01-05T10:00:00"})
        self._imagen(img, "E09-003_v1", {**base, "fecha": hoy, "origen": "laboratorio:prueba"})  # ya contada
        (img / "E09-004_v1.json").write_text(json.dumps(base), encoding="utf-8")  # falló: sin imagen
        self._imagen(self.cfg.carpeta_pruebas, "prueba1", {**base, "fecha": hoy})
        self._imagen(self.cfg.carpeta_estudio, "estudio1", {**base, "fecha": hoy})

        r = gasto.resumen(self.cfg)
        una = 0.056442
        self.assertEqual(r["imagenes"], 4)
        self.assertAlmostEqual(r["total_usd"], 4 * una, places=4)
        self.assertAlmostEqual(r["hoy_usd"], 3 * una, places=4)
        self.assertEqual(r["por_grupo"]["ep09"]["imagenes"], 2)
        self.assertEqual(r["por_grupo"]["laboratorio"]["imagenes"], 1)
        self.assertIn("2026-01", r["por_mes"])
        self.assertAlmostEqual(gasto.media_por_imagen(self.cfg, "1K"), una, places=4)
        self.assertIsNone(gasto.media_por_imagen(self.cfg, "2K"))


class PruebaAjusteConSaldo(unittest.TestCase):
    """Lo gastado se ajusta con lo que dice Google que llevas gastado."""

    def setUp(self):
        self.tmp, self.cfg = entorno()

    def test_ajuste_cambia_los_precios_y_se_quita(self):
        from programa import moneda

        self.assertIsNone(moneda.para_la_web(self.cfg)["ajuste"])
        moneda.ajustar_con_saldo(self.cfg, 16.98, 16.6686, "EUR")
        web = moneda.para_la_web(self.cfg)
        self.assertAlmostEqual(web["por_usd"], 16.98 / 16.6686, places=5)
        self.assertIn("saldo de Google", web["texto"])
        self.assertEqual(web["ajuste"]["gastado"], 16.98)
        moneda.quitar_ajuste(self.cfg)
        self.assertIsNone(moneda.para_la_web(self.cfg)["ajuste"])

    def test_ajuste_de_otra_moneda_no_se_usa(self):
        from programa import moneda

        moneda.ajustar_con_saldo(self.cfg, 18.0, 16.0, "USD")
        self.assertIsNone(moneda.para_la_web(self.cfg)["ajuste"])  # la web está en euros

    def test_cifras_raras(self):
        from programa import moneda

        for gastado, calculado in ((0, 10), (10, 0), (100, 1)):
            with self.assertRaises(ValueError):
                moneda.ajustar_con_saldo(self.cfg, gastado, calculado, "EUR")

    def test_desde_la_web_con_coma(self):
        from programa.galeria import App

        img = self.cfg.carpeta_pruebas
        img.mkdir(parents=True, exist_ok=True)
        (img / "p.png").write_bytes(b"x")
        (img / "p.json").write_text(json.dumps({"coste_estimado_usd": 10.0}), encoding="utf-8")
        app = App(self.cfg, cliente=ClienteFalso(), aviso=lambda *a: None)
        r = app.ajustar_gasto({"gastado": "12,50 €"})
        self.assertAlmostEqual(r["ajuste"]["factor"], 1.25)
        with self.assertRaises(ValueError):
            app.ajustar_gasto({"gastado": "mucho"})


class PruebaRedoList(unittest.TestCase):
    """Lo que editas, regeneras o sustituyes va a la redo list hasta que lo apruebas."""

    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.cli = ClienteFalso()
        from programa.galeria import App
        self.app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)

    def esperar(self):
        for _ in range(200):
            if not self.app.gestor.de("ep01")["trabajos"]:
                return
            time.sleep(0.02)

    def fila(self, id_):
        return next(f for f in self.app.estado_ep("ep01")["filas"] if f["id"] == id_)

    def test_entrar_y_salir_de_la_redo_list(self):
        r = self.app.una("ep01", "E01-002", "regenerar", {})  # primera imagen: no va a la redo list
        self.assertFalse(r["redo"])
        self.esperar()
        self.assertFalse(self.fila("E01-002")["redo"])
        r = self.app.una("ep01", "E01-002", "corregir", {"instruccion": "Make it darker."})
        self.assertTrue(r["redo"])
        self.esperar()
        f = self.fila("E01-002")
        self.assertTrue(f["redo"])
        self.assertEqual(self.app.estado_ep("ep01")["resumen"]["redo"], 1)
        self.app.aprobar("ep01", "E01-002")
        self.assertFalse(self.fila("E01-002")["redo"])
        # regenerar con el prompt editado y subir una imagen también la mandan a la lista
        self.app.una("ep01", "E01-002", "regenerar", {"prompt": "Gus waving."})
        self.esperar()
        self.assertTrue(self.fila("E01-002")["redo"])
        self.app.aprobar("ep01", "E01-002")
        buf = io.BytesIO()
        Image.new("RGB", (1600, 900), "#FFFFFF").save(buf, "PNG")
        self.app.subir("ep01", "E01-002", "mia.png", base64.b64encode(buf.getvalue()).decode())
        self.assertTrue(self.fila("E01-002")["redo"])


class PruebaGuion(unittest.TestCase):
    """El guion plano a plano (guion-epNN.csv): solo para leer la historia al revisar."""

    def setUp(self):
        self.tmp, self.cfg = entorno()

    def test_guion_del_ep01(self):
        from programa.guion import leer_guion, separar_audio

        planos = leer_guion(RAIZ / "tests" / "fixtures" / "guion-ep01.csv")
        self.assertEqual(len(planos), 306)
        self.assertEqual(sum(p.es_ilustracion for p in planos), 189)
        e034 = next(p for p in planos if p.id == "E01-034")
        self.assertEqual(separar_audio(e034.audio), ("NARRATOR", "The air is so dry"))
        self.assertEqual(planos[0].tipo, "Foto real")

    def test_episodio_con_guion(self):
        from programa.galeria import App

        carpeta = self.cfg.carpeta_episodios / "ep03"
        carpeta.mkdir(parents=True)
        shutil.copy(CSV_EP01_V3, carpeta / "escenas-ep03.csv")
        shutil.copy(RAIZ / "tests" / "fixtures" / "guion-ep01.csv", carpeta / "guion-ep03.csv")
        ep = abrir_episodio(self.cfg, "ep03")
        self.assertEqual(ep.csv.name, "escenas-ep03.csv")  # el guion no se confunde con el CSV de escenas
        self.assertEqual(len(ep.guion), 306)
        self.assertEqual(ep.avisos, [])
        d = App(self.cfg, cliente=ClienteFalso(), aviso=nada, dormir=nada, abrir_carpeta=nada).estado_ep("ep03")
        self.assertEqual(len(d["guion"]), 306)
        f = {x["id"]: x for x in d["filas"]}
        self.assertEqual(f["E01-034"]["audio"], "NARRATOR: The air is so dry")
        self.assertIsNone(f["E01-O02"]["plano"])
        prompt = f["E01-034"]["prompt"]
        self.assertNotIn("The air is so dry", prompt)  # nunca va al prompt
        # un guion que no cuadra con el CSV avisa, pero no impide trabajar
        texto = (carpeta / "guion-ep03.csv").read_text(encoding="utf-8").replace("E01-034", "E01-999")
        (carpeta / "guion-ep03.csv").write_text(texto, encoding="utf-8")
        ep = abrir_episodio(self.cfg, "ep03")
        self.assertTrue(any("E01-999" in a for a in ep.avisos))
        self.assertTrue(any("E01-034" in a for a in ep.avisos))
        # se sube desde «Añadir episodio» con su nombre de archivo
        ep = crear_episodio(self.cfg, "ep03", "guion-ep03.csv", (RAIZ / "tests" / "fixtures" / "guion-ep01.csv").read_text(encoding="utf-8"))
        self.assertEqual(ep.avisos, [])
        with self.assertRaises(ValueError):
            crear_episodio(self.cfg, "ep04", "guion-ep04.csv", "plano,id,tipo,imagen,audio,seg\n1,,Motion,x,y,2\n")
        with self.assertRaises(ValueError):
            crear_episodio(self.cfg, "ep03", "guion-ep03.csv", "id,audio\nE01-001,x\n")


class PruebaMoneda(unittest.TestCase):
    XML = """<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
	<gesmes:subject>Reference rates</gesmes:subject>
	<Cube>
		<Cube time='2026-10-22'>
			<Cube currency='USD' rate='1.1205'/>
			<Cube currency='JPY' rate='170.12'/>
		</Cube>
	</Cube>
</gesmes:Envelope>"""

    def test_cambio_del_bce(self):
        from programa import moneda
        tmp = Path(tempfile.mkdtemp(prefix="moneda-"))
        cfg = Config(raiz=tmp)
        c = moneda.cargar(cfg)  # sin archivo: el valor de partida
        self.assertEqual((c.usd_por_eur, c.fecha), (1.1205, "2026-10-22"))
        c = moneda.actualizar(cfg, abrir=lambda url: self.XML.replace("1.1205", "1.1000").replace("2026-10-22", "2026-10-23"))
        self.assertEqual((c.usd_por_eur, c.fecha, c.fuente), (1.1, "2026-10-23", "BCE"))
        self.assertEqual(moneda.cargar(cfg).usd_por_eur, 1.1)
        web = moneda.para_la_web(cfg)
        self.assertEqual((web["codigo"], web["simbolo"]), ("EUR", "€"))
        self.assertAlmostEqual(web["por_usd"], 1 / 1.1, places=5)
        self.assertIn("1 € = 1,1 US$ (BCE, 23/10/2026)", web["texto"])
        self.assertAlmostEqual(moneda.en_euros(0.0504, cfg), 0.0458, places=3)
        cfg.moneda = "USD"
        self.assertEqual(moneda.para_la_web(cfg)["por_usd"], 1.0)
        # en fin de semana el BCE no publica: el cambio guardado es de otro día, pero hoy ya se consultó
        llamadas = []

        def abrir(url):
            llamadas.append(url)
            return self.XML.replace("2026-10-22", "2000-01-07")

        moneda.actualizar(cfg, abrir=abrir)
        for _ in range(5):
            moneda.actualizar_si_toca(cfg, aviso=nada, abrir=abrir)
        time.sleep(0.2)
        self.assertEqual(len(llamadas), 1)
        # sin conexión no insiste en cada refresco
        (tmp / "cambio.json").unlink()
        fallos = []

        def sin_red(url):
            fallos.append(url)
            raise OSError("getaddrinfo failed")

        for _ in range(5):
            moneda.actualizar_si_toca(cfg, aviso=nada, abrir=sin_red)
            time.sleep(0.05)
        self.assertEqual(len(fallos), 1)
        moneda._fallo.clear()
        with self.assertRaises(ValueError):
            moneda.leer_xml_bce("<html>mantenimiento</html>")
        self.assertEqual(moneda.leer_xml_bce(self.XML.replace("'", '"')).usd_por_eur, 1.1205)


class PruebaCLI(unittest.TestCase):
    def test_comprobar_guia(self):
        r = subprocess.run([sys.executable, str(RAIZ / "imagenes.py"), "comprobar-guia", str(GUIA)], capture_output=True, text=True, cwd=RAIZ)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("DISTINTO", r.stdout)


if __name__ == "__main__":
    unittest.main()
