"""Pruebas del plano de escala (bloques del 30/10/2026) con un Gemini falso: no sale del ordenador ni gasta."""

from __future__ import annotations

import base64
import json
import sys
import time
import unittest
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import prompts  # noqa: E402
from programa.episodios import abrir_episodio, copiar_estilo, crear_episodio  # noqa: E402
from programa.escenas import ErrorCSV  # noqa: E402
from programa.exportar import exportar, faltan_por_aprobar  # noqa: E402
from programa.galeria import ESTILO_BASE, App  # noqa: E402
from programa.generar import contexto_lab, generar_escena, generar_prueba, plan, preparar_escena  # noqa: E402
from test_programa import ClienteFalso, dar_estilo, entorno, nada, png  # noqa: E402

CSV = """id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos
E05-L01,entornos,entorno,#B8C7D3,,"a small room with a desk and a door",Habitación,,
E05-L02,entornos,entorno,#B8C7D3,,"an empty hangar",Hangar,,
E05-001,intro,escena,#B8C7D3,4,"Gus standing next to the 75 cm desk",,E05-L01,
E05-002,intro,escena,#B8C7D3,4,"Gus looking at Fernando, healthy, on the 75 cm desk",,E05-L01,
E05-003,intro,objeto,#B8C7D3,4,"the desk of Gus's room",,E05-L01,
E05-004,intro,escena,#B8C7D3,4,"a faceless silhouette next to the door",,E05-L01,
E05-005,intro,escena,#B8C7D3,4,"Gus sitting on the floor",,E05-L01,
E05-006,intro,escena,#B8C7D3,4,"same shot as E05-001, but Gus smiling",,E05-L01,
E05-007,intro,escena,#B8C7D3,4,"a faceless silhouette in the hangar",,E05-L02,
E05-008,intro,primer_plano,#B8C7D3,4,"Gus worried",,,
"""


class ClienteDistinto(ClienteFalso):
    """Cada imagen sale de otro color, para saber cuál se adjunta en cada petición."""

    def create(self, **kwargs):
        res = super().create(**kwargs)
        n = len(self.llamadas)
        res.output_image.data = base64.b64encode(png(color=(n * 7 % 256, n * 13 % 256, 90))).decode()
        return res


def esperar(condicion, segundos=10):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        if condicion():
            return True
        time.sleep(0.02)
    return False


def imagenes_de(llamada: dict) -> list[bytes]:
    return [base64.b64decode(p["data"]) for p in llamada["input"] if p["type"] == "image"]


def texto_de(llamada: dict) -> str:
    return [p["text"] for p in llamada["input"] if p["type"] == "text"][-1]


class PruebaPlanoEscala(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno(plano_escala=True)
        crear_episodio(self.cfg, "ep05", "escenas-ep05.csv", CSV)
        dar_estilo(self.cfg, self.cfg.carpeta_episodios / "ep05")
        self.ep = abrir_episodio(self.cfg, "ep05")
        self.cfg_ep = self.cfg.para_episodio(self.ep.carpeta)
        self.cli = ClienteDistinto()

    def gen(self, id_):
        return generar_escena(self.ep, self.cfg_ep, self.cli, id_, aviso=nada, dormir=nada)

    def aprobada(self, id_):
        ruta = self.gen(id_)
        self.ep.aprobar(id_)
        return ruta

    def test_filas_del_plano(self):
        ids = [f.id for f in self.ep.filas]
        self.assertEqual(ids[:3], ["E05-L01", "E05-L01-E", "E05-L02"])  # detrás de su entorno; el hangar no tiene a Gus
        self.assertNotIn("E05-L02-E", ids)
        plano = self.ep.fila("E05-L01-E")
        self.assertTrue(plano.es_referencia and plano.es_generable and plano.es_plano_escala)
        self.assertEqual((plano.entorno, plano.en_edicion), ("E05-L01", "Plano de escala: Habitación"))
        self.assertEqual(self.ep.esperas(plano), ["E05-L01"])
        self.assertEqual(self.ep.esperas(self.ep.fila("E05-001")), ["E05-L01", "E05-L01-E"])
        for sin_plano in ("E05-003", "E05-004", "E05-008"):  # objeto, sin Gus y primer plano
            self.assertEqual(self.ep.fila(sin_plano).plano_escala, "")
        self.assertEqual(self.ep.fila("E05-006").plano_escala, "")  # «same shot as»: edita la aprobada

    def test_bloques_anteriores_sin_plano(self):
        """Un episodio con bloques de antes del 30/10/2026, como el ep. 1, sigue igual."""
        tmp, cfg = entorno()
        crear_episodio(cfg, "ep06", "escenas-ep06.csv", CSV.replace("E05", "E06"))
        dar_estilo(cfg, cfg.carpeta_episodios / "ep06")
        ep = abrir_episodio(cfg, "ep06")
        self.assertFalse(any(f.es_plano_escala or f.plano_escala for f in ep.filas))
        filas = {f["id"]: f for f in plan(ep, cfg.para_episodio(ep.carpeta))}
        self.assertEqual(filas["E06-001"]["esperas"], ["E06-L01"])
        self.assertEqual(filas["E06-005"]["avisos"], [])  # los avisos nuevos, tampoco

    def test_prompt_de_bloques_anteriores(self):
        b = prompts.cargar(self.cfg_ep.ruta_bloques)
        viejos = replace(b, bloques={k: v for k, v in b.bloques.items() if k not in ("gus_escena_entorno", "escala", "plano_escala")})
        texto, usados = prompts.construir_prompt("escena", "Gus waving", "#112233", "", viejos, entorno=True)
        self.assertIn("about 40% of the image height", texto)
        self.assertNotIn("ESCALA", usados)

    def test_recorrido_entorno_plano_y_escena(self):
        with self.assertRaises(ValueError):
            preparar_escena(self.ep, self.cfg_ep, "E05-L01-E")  # falta aprobar el entorno
        entorno_img = self.aprobada("E05-L01")
        with self.assertRaises(ValueError) as ctx:
            preparar_escena(self.ep, self.cfg_ep, "E05-001")
        self.assertIn("E05-L01-E", str(ctx.exception))
        # El plano edita la imagen aprobada del entorno: va la primera, con Gus detrás, y con STYLE.
        plano_img = self.aprobada("E05-L01-E")
        llamada = self.cli.llamadas[-1]
        adjuntas = imagenes_de(llamada)
        self.assertEqual(adjuntas[0], entorno_img.read_bytes())
        self.assertEqual(adjuntas[1], self.cfg_ep.gus_maestra.read_bytes())
        self.assertEqual(len(adjuntas), 3)  # con la hoja de vistas
        texto = texto_de(llamada)
        self.assertTrue(texto.startswith("Edit the first attached image: add Gus"))
        self.assertIn("No shadows at all", texto)
        self.assertEqual(llamada["response_format"]["aspect_ratio"], "16:9")
        meta = json.loads(plano_img.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tipo"], meta["id"], meta["bloques"]), ("nueva", "E05-L01-E", ["PLANO DE ESCALA", "STYLE"]))
        # La escena lleva entorno y plano (el último), y los bloques nuevos en vez del 40 %.
        escena = self.gen("E05-001")
        llamada = self.cli.llamadas[-1]
        adjuntas = imagenes_de(llamada)
        self.assertEqual(adjuntas[-2:], [entorno_img.read_bytes(), plano_img.read_bytes()])
        texto = texto_de(llamada)
        self.assertIn("in the same positions, even if the description does not mention them", texto)
        self.assertIn("Do not copy his pose, position or clothes", texto)
        self.assertIn("Gus's size comes from the place", texto)
        self.assertNotIn("of the image height", texto)
        meta = json.loads(escena.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["plano_escala"], f"E05-L01-E: {plano_img.name}")
        self.assertIn("ESCALA", meta["bloques"])
        self.assertIn("GUS en escena con entorno", meta["bloques"])
        # Una escena sin Gus solo lleva el entorno, sin el bloque ESCALA.
        self.gen("E05-004")
        llamada = self.cli.llamadas[-1]
        self.assertIn(entorno_img.read_bytes(), imagenes_de(llamada))
        self.assertNotIn(plano_img.read_bytes(), imagenes_de(llamada))
        self.assertNotIn("Do not copy his pose", texto_de(llamada))
        # La escena hecha no sale con «prompt cambiado», y el plano sabe qué escenas lo usan.
        filas = {f["id"]: f for f in plan(self.ep, self.cfg_ep)}
        self.assertFalse(filas["E05-001"]["prompt_cambiado"])
        self.assertEqual(filas["E05-L01-E"]["usan_plano"], ["E05-001", "E05-002", "E05-005"])
        self.assertTrue(filas["E05-L01-E"]["es_plano_escala"])
        self.assertIn("E05-L01-E", self.ep.esperas(self.ep.fila("E05-002")))

    def test_avisos_de_continuidad(self):
        (self.ep.carpeta / "refs" / "fernando.png").write_bytes(png())  # sin ella, sale otro aviso
        filas = {f["id"]: f for f in plan(self.ep, self.cfg_ep)}
        self.assertEqual(filas["E05-001"]["avisos"], ["no dice dónde está Fernando, y otras escenas de este sitio sí lo nombran: si no se nombra, no sale"])
        self.assertEqual(filas["E05-002"]["avisos"], [])
        avisos = filas["E05-005"]["avisos"]
        self.assertEqual(len(avisos), 2)
        self.assertIn("ninguna medida", avisos[0])
        self.assertFalse([a for a in filas["E05-004"]["avisos"] if "medida" in a or "Fernando" in a])  # sin Gus, nada que medir

    def test_no_se_exporta_pero_hay_que_aprobarlo(self):
        self.assertIn("E05-L01-E", faltan_por_aprobar(self.ep))
        for f in self.ep.filas:
            if f.es_generable:
                self.aprobada(f.id)
        exportar(self.ep)
        exportadas = [p.name for p in self.ep.exportadas.iterdir()]
        self.assertFalse([n for n in exportadas if n.startswith(("E05-L01", "E05-L02"))])
        self.assertIn("E05-001", " ".join(exportadas))

    def test_en_el_laboratorio(self):
        with self.assertRaises(ValueError) as ctx:
            contexto_lab(self.ep, self.cfg_ep, "E05-L01-E")
        self.assertIn("E05-L01", str(ctx.exception))
        entorno_img = self.aprobada("E05-L01")
        ctx = contexto_lab(self.ep, self.cfg_ep, "E05-L01-E")
        fila = self.ep.fila("E05-L01-E")
        prueba = generar_prueba(self.cfg_ep, self.cli, fila.modo, fila.fondo_hex, fila.escena_en, ctx=ctx, aviso=nada, dormir=nada)
        self.assertEqual(imagenes_de(self.cli.llamadas[-1])[0], entorno_img.read_bytes())
        # Una escena usa la última prueba del plano si aún no está aprobado.
        ctx = contexto_lab(self.ep, self.cfg_ep, "E05-001")
        self.assertEqual(ctx.plano, ("E05-L01-E", prueba))
        self.assertFalse(ctx.avisos)
        e = self.ep.fila("E05-001")
        generar_prueba(self.cfg_ep, self.cli, e.modo, e.fondo_hex, e.escena_en, ctx=ctx, aviso=nada, dormir=nada)
        self.assertEqual(imagenes_de(self.cli.llamadas[-1])[-1], prueba.read_bytes())
        self.assertIn("Do not copy his pose", texto_de(self.cli.llamadas[-1]))

    def test_csv_no_puede_traer_el_modo(self):
        with self.assertRaises(ErrorCSV):
            crear_episodio(self.cfg, "ep07", "escenas-ep07.csv", CSV.replace("E05-L02,entornos,entorno", "E05-L02,entornos,plano_escala"))

    def test_generar_todo_por_pasos(self):
        app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)
        app.generar_todo("ep05")
        libre = lambda: not app.gestor.activos().get("ep05")  # noqa: E731
        self.assertTrue(esperar(libre))
        hechas = {f["id"] for f in app.estado_ep("ep05")["filas"] if f["actual"]}
        self.assertEqual(hechas, {"E05-L01", "E05-L02", "E05-008"})
        siguientes = app.aprobar("ep05", "E05-L01")["siguientes"]
        self.assertEqual(set(siguientes), {"E05-L01-E", "E05-003", "E05-004"})
        self.assertTrue(esperar(libre))
        siguientes = app.aprobar("ep05", "E05-L01-E")["siguientes"]
        self.assertEqual(set(siguientes), {"E05-001", "E05-002", "E05-005"})
        self.assertTrue(esperar(libre))
        d = app.estado_ep("ep05")
        self.assertEqual({f["id"]: f["estado"] for f in d["filas"] if f["es_plano_escala"]}, {"E05-L01-E": "aprobada"})

    def test_por_lotes_va_primero_el_plano(self):
        from test_lotes import GoogleFalso

        google = GoogleFalso()
        app = App(self.cfg, cliente=google, aviso=nada, dormir=nada, abrir_carpeta=nada)
        self.ep.imagenes.mkdir(parents=True, exist_ok=True)
        self.aprobada("E05-L01")
        r = app.generar_por_lotes("ep05")
        from programa import por_lotes

        self.assertTrue(esperar(lambda: por_lotes.buscar(self.ep, r["lote"])["estado"] != "preparando"))
        lineas = {json.loads(x)["key"]: json.loads(x)["request"] for x in google.jsonl.splitlines()}
        self.assertIn("E05-L01-E", lineas)
        self.assertNotIn("E05-001", lineas)  # espera a que apruebes el plano
        partes = lineas["E05-L01-E"]["contents"][0]["parts"]
        self.assertEqual(len(partes), 4)  # entorno, imagen maestra, hoja de vistas y texto
        self.assertTrue(partes[-1]["text"].startswith("Edit the first attached image"))

    def test_estilo_base_para_un_episodio_nuevo(self):
        app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)
        self.assertTrue(app.inicio()["estilo_base"])
        r = app.nuevo_episodio("ep08", "escenas-ep08.csv", CSV.replace("E05", "E08"), "21 Days In", "", ESTILO_BASE)
        self.assertEqual(r["nombre"], "ep08")
        nuevo = abrir_episodio(self.cfg, "ep08")
        self.assertTrue(nuevo.tiene_estilo and (nuevo.carpeta / "refs" / "gus-master.jpg").exists())
        self.assertEqual((nuevo.carpeta / "bloques-prompt.toml").read_bytes(), self.cfg.ruta_bloques.read_bytes())
        self.assertIn("E08-L01-E", nuevo.ids)
        # También desde la pestaña Estilo de un episodio sin estilo; nunca sustituye uno que ya exista.
        crear_episodio(self.cfg, "ep09", "escenas-ep09.csv", CSV.replace("E05", "E09"))
        app.copiar_estilo_ep("ep09", ESTILO_BASE)
        self.assertTrue(abrir_episodio(self.cfg, "ep09").tiene_estilo)
        with self.assertRaises(ValueError):
            app.copiar_estilo_ep("ep09", ESTILO_BASE)
        with self.assertRaises(ValueError):
            copiar_estilo(self.cfg.raiz, nuevo.carpeta)


if __name__ == "__main__":
    unittest.main()
