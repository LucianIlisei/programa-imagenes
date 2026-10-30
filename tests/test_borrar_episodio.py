"""Pruebas de borrar un episodio: pasa entero a la papelera, sin gastar ni salir del ordenador."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import gasto  # noqa: E402
from programa.episodios import CARPETA_PAPELERA, abrir_episodio, crear_episodio, listar_episodios  # noqa: E402
from programa.galeria import App  # noqa: E402
from programa.generar import generar_escena  # noqa: E402
from test_lotes import GoogleFalso, esperar  # noqa: E402
from test_programa import ClienteFalso, dar_estilo, entorno, nada  # noqa: E402

CSV = """id,seccion,modo,fondo_hex,seg,escena_en,en_edicion
E05-001,intro,escena,#B8C7D3,4,"Gus waving",
E05-002,intro,escena,#B8C7D3,4,"Gus sitting",
"""


class PruebaBorrarEpisodio(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.carpeta = self.cfg.carpeta_episodios / "ep05"
        crear_episodio(self.cfg, "ep05", "escenas-ep05.csv", CSV)
        dar_estilo(self.cfg, self.carpeta)
        self.cli = ClienteFalso()
        self.app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)

    def nombres(self):
        return [e["nombre"] for e in listar_episodios(self.cfg)]

    def test_pasa_entero_a_la_papelera(self):
        ep = abrir_episodio(self.cfg, "ep05")
        cfg_ep = self.cfg.para_episodio(ep.carpeta)
        imagen = generar_escena(ep, cfg_ep, self.cli, "E05-001", aviso=nada, dormir=nada)
        antes = gasto.resumen(self.cfg)["total_usd"]
        r = self.app.borrar_episodio("ep05", "ep05")
        destino = Path(r["papelera"])
        self.assertFalse(self.carpeta.exists())
        self.assertEqual(destino.parent, self.cfg.carpeta_episodios / CARPETA_PAPELERA)
        self.assertTrue(destino.name.startswith("ep05-"))
        self.assertTrue((destino / "imagenes" / imagen.name).exists())
        self.assertTrue((destino / "escenas-ep05.csv").exists())
        self.assertTrue((destino / "bloques-prompt.toml").exists())
        # La web ya no lo ve, ni la papelera sale como episodio.
        self.assertNotIn("ep05", self.nombres())
        self.assertNotIn(CARPETA_PAPELERA, self.nombres())
        self.assertNotIn("ep05", [e["nombre"] for e in self.app.inicio()["episodios"]])
        with self.assertRaises(FileNotFoundError):
            self.app.episodio("ep05")
        # Lo que costó sigue gastado, aparte.
        resumen = gasto.resumen(self.cfg)
        self.assertEqual(resumen["total_usd"], antes)
        self.assertEqual(resumen["por_grupo"]["borrados"]["imagenes"], 1)
        self.assertNotIn("ep05", resumen["por_grupo"])

    def test_el_nombre_se_puede_volver_a_usar(self):
        self.app.gestor.errores[("ep05", "E05-001")] = {"error": "viejo", "fecha": "", "fatal": False}
        self.app.borrar_episodio("ep05", "ep05")
        self.assertNotIn(("ep05", "E05-001"), self.app.gestor.errores)
        crear_episodio(self.cfg, "ep05", "escenas-ep05.csv", CSV)
        self.assertIn("ep05", self.nombres())
        self.assertEqual(abrir_episodio(self.cfg, "ep05").versiones("E05-001"), [])

    def test_hay_que_escribir_el_nombre(self):
        for mal in ("", "EP05", "ep06", "ep05 "):
            with self.assertRaises(ValueError):
                self.app.borrar_episodio("ep05", mal)
        self.assertTrue(self.carpeta.exists())

    def test_no_salen_de_la_carpeta_ni_la_biblioteca(self):
        for raro in ("..", "../refs", ".papelera", "ep05/../.."):
            with self.assertRaises(ValueError):
                self.app.borrar_episodio(raro, raro)
        with self.assertRaises(FileNotFoundError):
            self.app.borrar_episodio("ep99", "ep99")
        with self.assertRaises(ValueError) as ctx:
            self.app.borrar_episodio("biblioteca", "biblioteca")
        self.assertIn("biblioteca", str(ctx.exception))
        self.assertTrue((self.cfg.carpeta_episodios / "biblioteca").exists())

    def test_no_se_borra_con_algo_en_marcha(self):
        with self.app.gestor._cerrojo:
            self.app.gestor.trabajos[("ep05", "E05-001")] = {"accion": "generar", "estado": "generando", "lote": False}
        with self.assertRaises(ValueError) as ctx:
            self.app.borrar_episodio("ep05", "ep05")
        self.assertIn("generándose", str(ctx.exception))
        with self.app.gestor._cerrojo:
            self.app.gestor.trabajos.clear()
            self.app.gestor.trabajos[("lab:ep05", "P1")] = {"accion": "prueba", "estado": "generando", "lote": False}
        with self.assertRaises(ValueError):
            self.app.borrar_episodio("ep05", "ep05")
        with self.app.gestor._cerrojo:
            self.app.gestor.trabajos.clear()
        self.assertTrue(self.carpeta.exists())

    def test_no_se_borra_con_un_lote_en_google(self):
        app = App(self.cfg, cliente=GoogleFalso(), aviso=nada, dormir=nada, abrir_carpeta=nada)
        r = app.generar_por_lotes("ep05")
        ep = abrir_episodio(self.cfg, "ep05")
        from programa import por_lotes

        self.assertTrue(esperar(lambda: por_lotes.buscar(ep, r["lote"])["estado"] == "enviado"))
        with self.assertRaises(ValueError) as ctx:
            app.borrar_episodio("ep05", "ep05")
        self.assertIn("lote", str(ctx.exception))
        self.assertTrue(self.carpeta.exists())

    def test_con_el_csv_roto_tambien_se_puede(self):
        (self.carpeta / "escenas-ep05.csv").write_text("esto,no,es,el,contrato\n", encoding="utf-8")
        self.app.borrar_episodio("ep05", "ep05")
        self.assertFalse(self.carpeta.exists())

    def test_por_la_web(self):
        import urllib.error
        import urllib.request

        from programa.galeria import servir

        servidor, url, _ = servir(self.cfg, puerto=0, abrir=False, cliente=self.cli, aviso=nada, dormir=nada, vigilar_cada_s=None)
        import threading

        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            def post(datos):
                req = urllib.request.Request(url.rstrip("/") + "/api/ep/ep05/borrar", data=json.dumps(datos).encode(),
                                             headers={"Content-Type": "application/json", "X-21DaysIn": "1"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.loads(r.read())

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post({"confirmacion": "no"})
            self.assertEqual(ctx.exception.code, 400)
            ctx.exception.close()
            self.assertTrue(self.carpeta.exists())
            self.assertTrue(post({"confirmacion": "ep05"})["ok"])
            self.assertFalse(self.carpeta.exists())
        finally:
            servidor.shutdown()
            servidor.server_close()


if __name__ == "__main__":
    unittest.main()
