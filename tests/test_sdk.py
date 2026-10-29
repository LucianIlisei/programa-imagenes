"""Prueba de la conexión directa con la API de Gemini contra un servidor falso local.

Comprueba que lo que el programa envía tiene la forma de la documentación REST
(y la misma que enviaba el SDK google-genai 2.32.0) y que la respuesta se lee
bien. No gasta nada: nunca sale del ordenador.
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from PIL import Image  # noqa: E402

from programa import gemini  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from programa.gemini import ClienteREST, ErrorFatal, ErrorImagen, crear_cliente, extraer_imagen, llamar  # noqa: E402
from programa.generar import corregir_escena, generar_escena  # noqa: E402
from test_programa import entorno  # noqa: E402

nada = lambda *a, **k: None  # noqa: E731


def png_b64() -> str:
    b = io.BytesIO()
    Image.new("RGB", (32, 18), (213, 232, 200)).save(b, format="PNG")
    return base64.b64encode(b.getvalue()).decode()


class ServidorFalso:
    def __init__(self):
        self.peticiones: list[dict] = []
        self.guion: list[tuple[int, dict]] = []
        self.n = 0
        falso = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _responder(self, codigo, datos):
                salida = json.dumps(datos).encode()
                self.send_response(codigo)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(salida)))
                self.end_headers()
                self.wfile.write(salida)

            def do_GET(self):  # noqa: N802
                falso.peticiones.append({"metodo": "GET", "ruta": self.path, "clave": self.headers.get("x-goog-api-key")})
                if self.path.endswith("/models/gemini-nano-banana-2.1"):
                    self._responder(200, {"name": "models/gemini-nano-banana-2.1", "displayName": "Nano Banana 2.1"})
                else:
                    self._responder(404, {"error": {"code": 404, "message": "model not found", "status": "NOT_FOUND"}})

            def do_POST(self):  # noqa: N802
                largo = int(self.headers.get("Content-Length") or 0)
                cuerpo = json.loads(self.rfile.read(largo) or b"{}")
                falso.peticiones.append({"metodo": "POST", "ruta": self.path, "cuerpo": cuerpo,
                                         "clave": self.headers.get("x-goog-api-key"), "tipo": self.headers.get("Content-Type")})
                falso.n += 1
                if falso.guion:
                    codigo, datos = falso.guion.pop(0)
                else:
                    codigo, datos = 200, {
                        "id": f"int-{falso.n}",
                        "status": "completed",
                        "model": cuerpo.get("model"),
                        "steps": [{"type": "model_output", "content": [
                            {"type": "text", "text": "Here you go."},
                            {"type": "image", "data": png_b64(), "mime_type": "image/png"},
                        ]}],
                        "usage": {"total_tokens": 1500},
                    }
                self._responder(codigo, datos)

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.servidor.server_address[1]}/v1beta"
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def cerrar(self):
        self.servidor.shutdown()
        self.servidor.server_close()


def error(codigo, estado, mensaje=None):
    return codigo, {"error": {"code": codigo, "message": mensaje or f"prueba {estado}", "status": estado}}


class PruebaAPI(unittest.TestCase):
    def setUp(self):
        gemini._OMITIR_MIME = False
        self.falso = ServidorFalso()
        self.cliente = ClienteREST("clave-de-prueba", base_url=self.falso.url, tiempo_max_s=10)
        self.tmp, self.cfg = entorno()
        self.ep = abrir_episodio(self.cfg, "ep01")

    def tearDown(self):
        self.falso.cerrar()

    def generar(self, *ids):
        return [generar_escena(self.ep, self.cfg, self.cliente, i, aviso=nada, dormir=nada) for i in ids]

    def corregir(self, id_, instruccion):
        return corregir_escena(self.ep, self.cfg, self.cliente, id_, instruccion, aviso=nada, dormir=nada)

    def test_peticion_y_respuesta(self):
        self.generar("E01-001")
        p = self.falso.peticiones[0]
        self.assertEqual((p["metodo"], p["ruta"], p["clave"]), ("POST", "/v1beta/interactions", "clave-de-prueba"))
        self.assertEqual(p["tipo"], "application/json")
        cuerpo = p["cuerpo"]
        self.assertEqual(set(cuerpo), {"model", "input", "response_format"})
        self.assertEqual(cuerpo["model"], "gemini-nano-banana-2.1")
        self.assertEqual(cuerpo["response_format"], {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "16:9", "image_size": "2K"})
        self.assertEqual([parte["type"] for parte in cuerpo["input"]], ["image", "image", "text"])
        self.assertEqual(cuerpo["input"][0]["mime_type"], "image/jpeg")
        self.assertTrue(cuerpo["input"][2]["text"].startswith("Using the attached images"))
        with Image.open(self.ep.imagenes / "E01-001_v1.png") as im:
            self.assertEqual(im.size, (32, 18))
        meta = json.loads((self.ep.imagenes / "E01-001_v1.json").read_text(encoding="utf-8"))
        self.assertEqual((meta["interaction_id"], meta["uso"], meta["texto_modelo"]), ("int-1", {"total_tokens": 1500}, "Here you go."))

    def test_razonamiento(self):
        r = llamar(self.cliente, modelo="m", entrada="x", formato_respuesta={"type": "image"}, razonamiento="minimal", aviso=nada, dormir=nada)
        self.assertEqual(self.falso.peticiones[-1]["cuerpo"]["generation_config"], {"thinking_level": "minimal"})
        self.assertEqual(r.interaction_id, "int-1")

    def test_correccion_en_la_misma_conversacion(self):
        self.generar("E01-002")
        self.corregir("E01-002", "Make the outlines thicker.")
        cuerpo = self.falso.peticiones[-1]["cuerpo"]
        self.assertEqual(cuerpo["previous_interaction_id"], "int-1")
        self.assertEqual(cuerpo["input"], "Make the outlines thicker.")

    def test_conversacion_caducada(self):
        self.generar("E01-002")
        self.falso.guion = [error(404, "NOT_FOUND")]
        nueva = self.corregir("E01-002", "Remove the text.")
        self.assertEqual(nueva.name, "E01-002_v1_c1.png")
        cuerpo = self.falso.peticiones[-1]["cuerpo"]
        self.assertNotIn("previous_interaction_id", cuerpo)
        self.assertEqual([p["type"] for p in cuerpo["input"]], ["image", "image", "image", "text"])

    def test_limite_de_ritmo_y_clave(self):
        self.falso.guion = [error(429, "RESOURCE_EXHAUSTED"), error(503, "UNAVAILABLE")]
        self.assertEqual(len(self.generar("E01-003")), 1)
        self.falso.guion = [error(403, "PERMISSION_DENIED")]
        with self.assertRaises(ErrorFatal) as ctx:
            self.generar("E01-004")
        self.assertIn("clave", str(ctx.exception))
        self.falso.guion = [error(404, "NOT_FOUND")]
        with self.assertRaises(ErrorFatal) as ctx:
            self.generar("E01-005")
        self.assertIn("modelo", str(ctx.exception))

    def test_sin_mime_png(self):
        """Si la API no acepta el formato pedido, se repite sin mime_type y se recuerda."""
        self.cfg.mime = "image/png"
        self.falso.guion = [error(400, "INVALID_ARGUMENT", "response_format.mime_type image/png is not supported")]
        self.assertEqual(len(self.generar("E01-005", "E01-007")), 2)
        cuerpos = [p["cuerpo"] for p in self.falso.peticiones]
        self.assertEqual(cuerpos[0]["response_format"].get("mime_type"), "image/png")
        self.assertNotIn("mime_type", cuerpos[1]["response_format"])
        self.assertNotIn("mime_type", cuerpos[2]["response_format"])

    def test_comprobar_modelo_gratis(self):
        self.assertEqual(self.cliente.modelo("gemini-nano-banana-2.1")["displayName"], "Nano Banana 2.1")
        with self.assertRaises(gemini.ErrorAPI) as ctx:
            self.cliente.modelo("no-existe")
        self.assertEqual(ctx.exception.code, 404)
        self.assertEqual(self.falso.peticiones[0]["metodo"], "GET")

    def test_sin_conexion(self):
        muerto = ClienteREST("x", base_url="http://127.0.0.1:9/v1beta", tiempo_max_s=2)
        with self.assertRaises(ErrorImagen) as ctx:
            llamar(muerto, modelo="m", entrada="x", formato_respuesta={"type": "image"}, intentos=2, aviso=nada, dormir=nada)
        self.assertIn("conexión", str(ctx.exception))

    def test_crear_cliente(self):
        anterior = os.environ.pop("GEMINI_API_KEY", None)
        anterior2 = os.environ.pop("GOOGLE_API_KEY", None)
        try:
            with self.assertRaises(ErrorFatal):
                crear_cliente(300)
            os.environ["GEMINI_API_KEY"] = "clave"
            c = crear_cliente(120)
            self.assertEqual((c.clave, c.tiempo_max_s, c.base_url), ("clave", 120, "https://generativelanguage.googleapis.com/v1beta"))
        finally:
            os.environ.pop("GEMINI_API_KEY", None)
            if anterior is not None:
                os.environ["GEMINI_API_KEY"] = anterior
            if anterior2 is not None:
                os.environ["GOOGLE_API_KEY"] = anterior2

    def test_formas_de_respuesta(self):
        datos = base64.b64encode(b"\x89PNG\r\n\x1a\nresto").decode()
        self.assertEqual(extraer_imagen({"outputs": [{"type": "image", "data": datos, "mime_type": "image/png"}]})[0][:4], b"\x89PNG")
        with self.assertRaises(ErrorImagen) as ctx:
            extraer_imagen({"steps": [{"type": "model_output", "content": [{"type": "text", "text": "I can't."}]}]})
        self.assertIn("I can't.", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
