"""Pruebas de la «foto»: cada archivo se mira una vez por petición, sin enseñar nunca datos viejos."""

from __future__ import annotations

import json
import shutil
import sys
import threading
import unittest
import unittest.mock
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import archivos  # noqa: E402
from programa.archivos import con_foto, escribir_json, existe, foto, leer_json, versiones_de  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from programa.galeria import App  # noqa: E402
from programa.generar import estados_de, generar_escena, plan  # noqa: E402
from test_plano_escala import CSV  # noqa: E402
from test_programa import ClienteFalso, dar_estilo, entorno, nada, png  # noqa: E402
from programa.episodios import crear_episodio  # noqa: E402


class PruebaFoto(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno(plano_escala=True)
        self.carpeta = self.tmp / "imgs"
        self.carpeta.mkdir()

    def imagen(self, nombre, fecha="2026-11-01"):
        (self.carpeta / nombre).write_bytes(png())
        (self.carpeta / nombre).with_suffix(".json").write_text(json.dumps({"fecha": fecha}), encoding="utf-8")

    def test_dentro_recuerda_y_fuera_no(self):
        ruta = self.tmp / "a.json"
        ruta.write_text('{"n": 1}', encoding="utf-8")
        with foto():
            self.assertEqual(leer_json(ruta), {"n": 1})
            self.assertTrue(existe(ruta))
            ruta.write_text('{"n": 2}', encoding="utf-8")  # lo cambia otro hilo o programa
            self.assertEqual(leer_json(ruta), {"n": 1})
            ruta.unlink()
            self.assertTrue(existe(ruta))
        self.assertFalse(existe(ruta))  # al salir, se mira de verdad
        self.assertEqual(leer_json(ruta), {})

    def test_escribir_olvida_lo_recordado(self):
        ruta = self.tmp / "a.json"
        escribir_json(ruta, {"n": 1})
        with foto():
            self.assertEqual(leer_json(ruta), {"n": 1})
            escribir_json(ruta, {"n": 2})
            self.assertEqual(leer_json(ruta), {"n": 2})

    def test_otros_hilos_no_la_ven(self):
        ruta = self.tmp / "a.json"
        escribir_json(ruta, {"n": 1})
        visto = []
        with foto():
            leer_json(ruta)
            ruta.write_text('{"n": 2}', encoding="utf-8")
            hilo = threading.Thread(target=lambda: visto.append(leer_json(ruta)))
            hilo.start()
            hilo.join()
        self.assertEqual(visto, [{"n": 2}])

    def test_versiones_iguales_dentro_y_fuera(self):
        self.imagen("E01-L03_v1.jpg", "2026-11-02")
        self.imagen("E01-L03_v2.jpg", "2026-11-01")
        self.imagen("E01-L03-E_v1.jpg")  # otra escena, aunque su nombre empiece igual
        (self.carpeta / "E01-L03_v1_sinfondo.png").write_bytes(png())
        (self.carpeta / "suelto.jpg").write_bytes(png())
        for id_ in ("E01-L03", "E01-L03-E", "E01-999"):
            fuera = versiones_de(self.carpeta, id_)
            with foto():
                self.assertEqual(versiones_de(self.carpeta, id_), fuera)
        self.assertEqual([p.name for p in versiones_de(self.carpeta, "E01-L03")], ["E01-L03_v2.jpg", "E01-L03_v1.jpg"])

    def test_la_carpeta_se_recorre_una_vez(self):
        self.imagen("E01-001_v1.jpg")
        with unittest.mock.patch.object(archivos, "_versiones_por_id", wraps=archivos._versiones_por_id) as recorrer, foto():
            for _ in range(5):
                versiones_de(self.carpeta, "E01-001")
                versiones_de(self.carpeta, "E01-002")
        self.assertEqual(recorrer.call_count, 1)

    def test_con_foto_se_puede_anidar(self):
        @con_foto
        def interior():
            return getattr(archivos._hilo, "foto", None)

        with foto():
            exterior = archivos._hilo.foto
            self.assertIs(interior(), exterior)
        self.assertIsNone(archivos._hilo.foto)


class PruebaEpisodioRapido(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno(plano_escala=True)
        crear_episodio(self.cfg, "ep05", "escenas-ep05.csv", CSV)
        dar_estilo(self.cfg, self.cfg.carpeta_episodios / "ep05")
        self.cli = ClienteFalso()
        self.app = App(self.cfg, cliente=self.cli, aviso=nada, dormir=nada, abrir_carpeta=nada)
        self.ep = abrir_episodio(self.cfg, "ep05")
        self.cfg_ep = self.cfg.para_episodio(self.ep.carpeta)

    def cuentas_iguales(self):
        ligero = self.app.resumen_ep(self.ep, estados_de(self.ep, self.cfg_ep))
        completo = self.app.resumen_ep(self.ep, plan(self.ep, self.cfg_ep))
        self.assertEqual(ligero, completo)
        return ligero

    def test_la_lista_cuenta_igual_que_la_pagina_del_episodio(self):
        self.assertEqual(self.cuentas_iguales()["sin_imagen"], 3)
        generar_escena(self.ep, self.cfg_ep, self.cli, "E05-L01", aviso=nada, dormir=nada)
        self.assertEqual(self.cuentas_iguales()["pendientes"], 1)
        self.ep.aprobar("E05-L01")
        c = self.cuentas_iguales()
        self.assertEqual((c["aprobadas"], c["espera"] > 0), (1, True))
        generar_escena(self.ep, self.cfg_ep, self.cli, "E05-L01-E", aviso=nada, dormir=nada)
        self.ep.aprobar("E05-L01-E")
        generar_escena(self.ep, self.cfg_ep, self.cli, "E05-001", aviso=nada, dormir=nada)
        self.ep.marcar_redo("E05-001")
        self.assertEqual(self.cuentas_iguales()["redo"], 1)

    def test_la_lista_avisa_de_los_mismos_fallos_del_estilo(self):
        (self.ep.carpeta / "refs" / "gus-master.jpg").unlink()
        fila = next(e for e in self.app.inicio()["episodios"] if e["nombre"] == "ep05")
        self.assertIn("imagen maestra", fila["error"])
        shutil.copy(self.cfg.gus_maestra, self.ep.carpeta / "refs" / "gus-master.jpg")
        (self.ep.carpeta / "bloques-prompt.toml").write_text("esto no es = = toml", encoding="utf-8")
        fila = next(e for e in self.app.inicio()["episodios"] if e["nombre"] == "ep05")
        self.assertTrue(fila["error"])

    def test_cada_peticion_ve_lo_ultimo(self):
        """La foto dura una petición: la siguiente ya ve lo que acaba de cambiar."""
        estado = lambda: {f["id"]: f["estado"] for f in self.app.estado_ep("ep05")["filas"]}  # noqa: E731
        self.assertEqual(estado()["E05-L01"], "sin_imagen")
        generar_escena(self.ep, self.cfg_ep, self.cli, "E05-L01", aviso=nada, dormir=nada)
        self.assertEqual(estado()["E05-L01"], "pendiente")
        self.app.aprobar("ep05", "E05-L01")
        self.assertEqual(estado()["E05-L01"], "aprobada")
        self.assertEqual(next(e for e in self.app.inicio()["episodios"] if e["nombre"] == "ep05")["aprobadas"], 1)
        self.app.desaprobar("ep05", "E05-L01")
        self.assertEqual(estado()["E05-L01"], "pendiente")


if __name__ == "__main__":
    unittest.main()
