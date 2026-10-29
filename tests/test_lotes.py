"""Pruebas del modo por lotes (Batch API de Gemini) con un Google falso: no sale del ordenador ni gasta."""

from __future__ import annotations

import base64
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from PIL import Image  # noqa: E402

from programa import gasto, por_lotes  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from programa.galeria import App  # noqa: E402
from programa.gemini import ClienteREST, ErrorAPI  # noqa: E402
from programa.generar import preparar_escena  # noqa: E402
from programa.precios import coste_de  # noqa: E402
from test_programa import entorno, png  # noqa: E402

nada = lambda *a, **k: None  # noqa: E731


def respuesta_con_imagen(texto="Here you go.", tamano=(64, 36)) -> dict:
    """Una GenerateContentResponse como las del archivo de resultados (con un borrador del razonamiento)."""
    return {
        "candidates": [{"content": {"role": "model", "parts": [
            {"text": "Thinking about it…", "thought": True},
            {"text": texto},
            {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(png(tamano=tamano)).decode()}},
        ]}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 3600, "candidatesTokenCount": 1700, "thoughtsTokenCount": 900,
                          "totalTokenCount": 6200, "candidatesTokensDetails": [{"modality": "TEXT", "tokenCount": 20},
                                                                               {"modality": "IMAGE", "tokenCount": 1680}]},
        "responseId": "resp-1",
    }


class GoogleFalso:
    """Imita los métodos de lotes de ClienteREST (Files API y Batch API)."""

    def __init__(self):
        self.subidas: list[tuple[str, str, int]] = []  # (nombre, mime, bytes)
        self.jsonl = ""
        self.creados: list[tuple[str, str, str]] = []
        self.estado = "BATCH_STATE_PENDING"
        self.resultados: list[dict] = []
        self.forma_mala = None
        self.cancelados = []
        self.interactions = self

    def create(self, **kwargs):  # el modo normal no se usa en estas pruebas
        raise AssertionError("no debería generar en el modo normal")

    def subir_archivo(self, datos, mime, nombre):
        self.subidas.append((nombre, mime, len(datos)))
        if mime == "application/jsonl":
            self.jsonl = datos.decode("utf-8")
        n = len(self.subidas)
        return {"name": f"files/f{n}", "uri": f"https://falso/v1beta/files/f{n}", "mimeType": mime, "state": "ACTIVE"}

    def archivo(self, nombre):
        return {"name": nombre, "uri": f"https://falso/v1beta/{nombre}", "state": "ACTIVE"}

    def contar_tokens(self, modelo, peticion):
        if self.forma_mala:
            raise self.forma_mala
        return {"totalTokens": 3600}

    def crear_lote(self, modelo, archivo, nombre):
        self.creados.append((modelo, archivo, nombre))
        return {"name": "batches/b1", "metadata": {"displayName": nombre, "state": self.estado}}

    def leer_lote(self, nombre):
        lote = {"name": nombre, "metadata": {"state": self.estado,
                                             "batchStats": {"requestCount": "2", "successfulRequestCount": "1",
                                                            "pendingRequestCount": "1"}}}
        if self.estado.endswith(("SUCCEEDED", "CANCELLED")) and self.resultados:
            lote["metadata"]["output"] = {"responsesFile": "files/resultados"}
        return lote

    def listar_lotes(self):
        return {"operations": [{"name": "batches/b1", "metadata": {"displayName": n}} for _, _, n in self.creados]}

    def cancelar_lote(self, nombre):
        self.cancelados.append(nombre)
        return {}

    def descargar(self, nombre, destino):
        destino.write_text("\n".join(json.dumps(r) for r in self.resultados) + "\n", encoding="utf-8")
        return destino


def esperar(condicion, segundos=10):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        if condicion():
            return True
        time.sleep(0.02)
    return False


class PruebaPorLotes(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno()
        self.google = GoogleFalso()
        self.app = App(self.cfg, cliente=self.google, aviso=nada, dormir=nada, abrir_carpeta=nada)  # le da estilo a ep01
        self.ep = abrir_episodio(self.cfg, "ep01")

    def mandar(self, **kw):
        r = self.app.generar_por_lotes("ep01", **kw)
        self.assertTrue(esperar(lambda: por_lotes.buscar(self.ep, r["lote"])["estado"] != "preparando"))
        return r, por_lotes.buscar(self.ep, r["lote"])

    def test_forma_de_la_peticion(self):
        cfg = self.app.cfg_de(self.ep)
        pet = preparar_escena(self.ep, cfg, "E01-001")
        cuerpo = por_lotes.peticion_rest(pet.texto, [("https://x/files/a", "image/jpeg"), ("https://x/files/b", "image/jpeg")],
                                         pet.formato, pet.tamano, "minimal")
        partes = cuerpo["contents"][0]["parts"]
        self.assertEqual(partes[0], {"fileData": {"mimeType": "image/jpeg", "fileUri": "https://x/files/a"}})
        self.assertEqual(partes[-1], {"text": pet.texto})
        self.assertTrue(pet.texto.startswith("Using the attached images"))
        self.assertEqual(cuerpo["generationConfig"], {"responseModalities": ["TEXT", "IMAGE"],
                                                      "imageConfig": {"aspectRatio": "16:9", "imageSize": "2K"},
                                                      "thinkingConfig": {"thinkingLevel": "Minimal"}})
        self.assertNotIn("thinkingConfig", por_lotes.peticion_rest("x", [], "16:9", "2K")["generationConfig"])

    def test_lote_completo(self):
        listos = self.app.estado_ep("ep01")["por_generar"]
        r, lote = self.mandar(cuantas=2)
        primera, segunda = listos[:2]
        self.assertEqual((r["enviadas"], lote["estado"], lote["nombre"]), (2, "enviado", "batches/b1"))
        # Cada referencia se sube una sola vez, y después el archivo con las peticiones.
        mimes = [m for _, m, _ in self.google.subidas]
        self.assertEqual(mimes.count("application/jsonl"), 1)
        nombres = [n for n, m, _ in self.google.subidas if m != "application/jsonl"]
        self.assertEqual(len(nombres), len(set(nombres)))
        lineas = [json.loads(x) for x in self.google.jsonl.splitlines()]
        self.assertEqual([x["key"] for x in lineas], [primera, segunda])
        self.assertEqual(self.google.creados[0][0], "gemini-nano-banana-2.1")
        # Mientras tanto, esas escenas están «en lote»: no se generan otra vez ni se pueden tocar.
        d = self.app.estado_ep("ep01")
        filas = {f["id"]: f for f in d["filas"]}
        self.assertEqual(filas[primera]["trabajo"]["estado"], "lote")
        self.assertNotIn(primera, d["por_generar"])
        self.assertEqual([x["estado"] for x in d["lotes_google"]], ["enviado"])
        with self.assertRaises(ValueError):
            self.app.una("ep01", primera, "regenerar", {})
        with self.assertRaises(ValueError):
            self.app.generar_por_lotes("ep01", ids=[primera])
        self.assertEqual(self.app.inicio()["episodios"][[e["nombre"] for e in self.app.inicio()["episodios"]].index("ep01")]["en_lote"], 2)
        # Comprobar mientras sigue en Google no cambia nada (y es gratis).
        self.app.comprobar_lotes("ep01")
        self.assertEqual(por_lotes.buscar(self.ep, r["lote"])["cuenta"], {"total": 2, "hechas": 1, "fallos": 0, "pendientes": 1})
        self.assertIsNone(self.ep.actual(primera))
        # Termina: una con imagen y otra con error.
        self.google.estado = "BATCH_STATE_SUCCEEDED"
        self.google.resultados = [{"key": primera, "response": respuesta_con_imagen()},
                                  {"key": segunda, "error": {"code": 400, "message": "Request contains an invalid argument."}}]
        self.app.comprobar_lotes("ep01")
        lote = por_lotes.buscar(self.ep, r["lote"])
        self.assertEqual(lote["estado"], "terminado")
        self.assertEqual(lote["guardadas"], {primera: f"{primera}_v1.jpg"})
        self.assertIn("invalid argument", lote["fallos"][segunda])
        self.assertEqual(lote["peticiones"], {})  # los prompts ya están en el .json de la imagen
        self.assertFalse(list(self.ep.carpeta.glob(".*-resultados.jsonl")))  # el temporal se borra
        imagen = self.ep.imagenes / f"{primera}_v1.jpg"
        with Image.open(imagen) as im:
            self.assertEqual((im.format, im.size), ("JPEG", (64, 36)))
        meta = json.loads(imagen.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tipo"], meta["por_lotes"], meta["lote"], meta["variante"], meta["texto_modelo"]),
                         ("nueva", True, "batches/b1", 1, "Here you go."))
        self.assertTrue(meta["prompt"].startswith("Using the attached images"))
        self.assertEqual(meta["uso"]["output_tokens_by_modality"][-1], {"modality": "image", "tokens": 1680})
        normal = coste_de({**meta, "por_lotes": False})
        self.assertAlmostEqual(coste_de(meta), normal / 2)
        self.assertAlmostEqual(normal, (3600 * 1.5 + (20 + 900) * 7.5 + 1680 * 30) / 1_000_000)
        self.assertEqual(self.ep.actual(primera).name, f"{primera}_v1.jpg")
        # La web lo enseña: la imagen, el error de la otra y el aviso del lote hasta que lo marcas como visto.
        d = self.app.estado_ep("ep01")
        filas = {f["id"]: f for f in d["filas"]}
        self.assertEqual((filas[primera]["estado"], filas[primera]["trabajo"]), ("pendiente", None))
        self.assertIn("Por lotes:", filas[segunda]["error"]["error"])
        self.assertIn(segunda, d["por_generar"])
        self.assertEqual((d["lotes_google"][0]["hechas"], d["lotes_google"][0]["fallos"]), (1, 1))
        self.app.lote_visto("ep01", r["lote"])
        d = self.app.estado_ep("ep01")
        self.assertEqual(d["lotes_google"], [])
        self.assertIsNone({f["id"]: f for f in d["filas"]}[segunda]["error"])
        # Lo gastado cuenta la mitad, y la media para los cálculos sigue siendo la del precio normal.
        self.assertAlmostEqual(gasto.de_episodio(self.cfg, "ep01"), round(normal / 2, 4))
        self.assertAlmostEqual(gasto.media_por_imagen(self.cfg, "2K", minimo=1), normal)

    def test_aprobar_no_lanza_las_que_esperan_en_el_modo_por_lotes(self):
        self.mandar(cuantas=1)
        estado = self.ep.leer_estado()
        self.assertTrue(estado["generacion"]["por_lotes"])
        self.assertEqual(estado["aprobaciones"][-1]["escenas"], 1)

    def test_si_google_no_entiende_la_forma_no_se_crea_el_lote(self):
        self.google.forma_mala = ErrorAPI(400, "INVALID_ARGUMENT", 'Invalid JSON payload received. Unknown name "imageConfig"')
        r, lote = self.mandar(cuantas=2)
        self.assertEqual(lote["estado"], "error_envio")
        self.assertIn("no se ha mandado nada", lote["error"])
        self.assertEqual(self.google.creados, [])
        d = self.app.estado_ep("ep01")
        self.assertFalse(any(f["trabajo"] for f in d["filas"]))  # las escenas quedan libres
        self.assertEqual(d["lotes_google"][0]["estado"], "error_envio")
        # Otros errores de countTokens (que no sepa contar este modelo, por ejemplo) no paran el lote.
        self.google.forma_mala = ErrorAPI(400, "INVALID_ARGUMENT", "countTokens is not supported for this model")
        _, lote = self.mandar(cuantas=1)
        self.assertEqual(lote["estado"], "enviado")

    def test_cancelar_y_lote_a_medias(self):
        r, _ = self.mandar(cuantas=2)
        primera = por_lotes.buscar(self.ep, r["lote"])["ids"][0]
        self.app.cancelar_lote("ep01", r["lote"])
        self.assertEqual(self.google.cancelados, ["batches/b1"])
        # cancelar_lote mira enseguida en segundo plano: se espera a que acabe.
        self.assertTrue(esperar(lambda: not any(t.name == "lotes-ahora" for t in threading.enumerate())))
        self.google.estado = "JOB_STATE_CANCELLED"
        self.google.resultados = [{"key": primera, "response": respuesta_con_imagen()}]
        self.app.comprobar_lotes("ep01")
        lote = por_lotes.buscar(self.ep, r["lote"])
        self.assertEqual((lote["estado"], len(lote["guardadas"])), ("cancelado", 1))
        self.assertIn("Cancelaste", list(lote["fallos"].values())[0])

    def test_rescatar_un_lote_que_se_quedo_a_medias(self):
        cfg = self.app.cfg_de(self.ep)
        registro = por_lotes.nuevo(self.ep, self.cfg, [preparar_escena(self.ep, cfg, "E01-001")])
        self.app.comprobar_lotes("ep01")  # nadie lo estaba enviando: se cerró el programa a medias
        lote = por_lotes.buscar(self.ep, registro["id"])
        self.assertEqual(lote["estado"], "error_envio")
        self.assertIn("No ha llegado a Google ni se ha cobrado", lote["error"])
        # Si sí llegó a Google (ya tenía el archivo subido y Google lo tiene), se sigue.
        registro = por_lotes.nuevo(self.ep, self.cfg, [preparar_escena(self.ep, cfg, "E01-001")])
        por_lotes._cambiar(self.ep, registro["id"], archivo_entrada="files/f1")
        self.google.creados.append(("m", "files/f1", registro["id"]))
        self.app.comprobar_lotes("ep01")
        lote = por_lotes.buscar(self.ep, registro["id"])
        self.assertEqual((lote["estado"], lote["nombre"]), ("enviado", "batches/b1"))

    def test_lectura_de_respuestas(self):
        self.assertEqual(por_lotes.estado_de({"metadata": {"state": "BATCH_STATE_RUNNING"}}), "RUNNING")
        self.assertEqual(por_lotes.estado_de({"state": "JOB_STATE_SUCCEEDED"}), "SUCCEEDED")
        self.assertEqual(por_lotes.estado_de({"done": True, "error": {"message": "x"}}), "FAILED")
        self.assertEqual(por_lotes.archivo_resultados({"dest": {"fileName": "files/a"}}), "files/a")
        self.assertEqual(por_lotes.archivo_resultados({"response": {"responsesFile": "files/b"}}), "files/b")
        self.assertIsNone(por_lotes.archivo_resultados({"metadata": {"inputConfig": {"fileName": "files/entrada"}}}))
        res = por_lotes.leer_resultado({"key": "x", "response": respuesta_con_imagen()}, "2K")
        self.assertEqual((res.mime, res.texto, res.extra["response_id"]), ("image/png", "Here you go.", "resp-1"))
        sin = {"candidates": [{"content": {"parts": [{"text": "I can't."}]}, "finishReason": "IMAGE_SAFETY"}]}
        with self.assertRaises(Exception) as ctx:
            por_lotes.leer_resultado({"key": "x", "response": sin}, "2K")
        self.assertIn("IMAGE_SAFETY", str(ctx.exception))
        # Sin tokens por tipo, la imagen cuenta como imagen (no a precio de texto).
        uso = por_lotes.uso_de({"promptTokenCount": 10, "candidatesTokenCount": 1700}, "2K")
        self.assertEqual(uso["output_tokens_by_modality"], [{"modality": "image", "tokens": 1680}])


class ServidorLotes:
    """Servidor falso local que responde como la Files API y la Batch API."""

    def __init__(self):
        self.peticiones: list[dict] = []
        falso = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, datos, cabeceras=None):
                salida = json.dumps(datos).encode()
                self.send_response(200)
                for k, v in (cabeceras or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(salida)))
                self.end_headers()
                self.wfile.write(salida)

            def _anotar(self, metodo):
                largo = int(self.headers.get("Content-Length") or 0)
                cuerpo = self.rfile.read(largo) if largo else b""
                # self.headers: sin distinguir mayúsculas (urllib manda «X-goog-upload-protocol»)
                falso.peticiones.append({"metodo": metodo, "ruta": self.path, "cabeceras": self.headers, "cuerpo": cuerpo})
                return cuerpo

            def do_POST(self):  # noqa: N802
                cuerpo = self._anotar("POST")
                ruta = urlparse(self.path)
                if ruta.path == "/upload/v1beta/files" and not ruta.query:
                    puerto = self.server.server_address[1]
                    self._json({}, {"X-Goog-Upload-URL": f"http://127.0.0.1:{puerto}/upload/v1beta/files?upload_id=7"})
                elif ruta.path == "/upload/v1beta/files":
                    self._json({"file": {"name": "files/f7", "uri": "https://g/v1beta/files/f7", "mimeType": "image/jpeg",
                                         "state": "ACTIVE", "sizeBytes": str(len(cuerpo))}})
                elif ruta.path.endswith(":batchGenerateContent"):
                    self._json({"name": "batches/b9", "metadata": {"state": "BATCH_STATE_PENDING"}})
                else:
                    self._json({"totalTokens": 10})

            def do_GET(self):  # noqa: N802
                self._anotar("GET")
                if self.path.startswith("/download/"):
                    salida = b'{"key": "E01-001"}\n'
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(salida)))
                    self.end_headers()
                    self.wfile.write(salida)
                else:
                    self._json({"name": "batches/b9", "metadata": {"state": "BATCH_STATE_RUNNING"}})

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.servidor.server_address[1]}/v1beta"
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def cerrar(self):
        self.servidor.shutdown()
        self.servidor.server_close()


class PruebaRESTDeLotes(unittest.TestCase):
    """Lo que ClienteREST manda a la Files API y a la Batch API tiene la forma de la documentación."""

    def setUp(self):
        self.falso = ServidorLotes()
        self.cliente = ClienteREST("clave-de-prueba", base_url=self.falso.url, tiempo_max_s=10)

    def tearDown(self):
        self.falso.cerrar()

    def test_subir_crear_leer_y_descargar(self):
        archivo = self.cliente.subir_archivo(b"\xff\xd8\xff datos", "image/jpeg", "gus-master.jpg")
        self.assertEqual(archivo["name"], "files/f7")
        inicio, subida = self.falso.peticiones[:2]
        self.assertEqual(inicio["ruta"], "/upload/v1beta/files")
        self.assertEqual((inicio["cabeceras"]["X-Goog-Upload-Protocol"], inicio["cabeceras"]["X-Goog-Upload-Command"],
                          inicio["cabeceras"]["X-Goog-Upload-Header-Content-Type"], inicio["cabeceras"]["X-Goog-Upload-Header-Content-Length"]),
                         ("resumable", "start", "image/jpeg", "9"))
        self.assertEqual(json.loads(inicio["cuerpo"]), {"file": {"display_name": "gus-master.jpg"}})
        self.assertEqual(inicio["cabeceras"]["x-goog-api-key"], "clave-de-prueba")
        self.assertEqual((subida["ruta"], subida["cabeceras"]["X-Goog-Upload-Command"], subida["cuerpo"]),
                         ("/upload/v1beta/files?upload_id=7", "upload, finalize", b"\xff\xd8\xff datos"))
        lote = self.cliente.crear_lote("gemini-nano-banana-2.1", "files/f7", "ep01-prueba")
        crear = self.falso.peticiones[-1]
        self.assertEqual(crear["ruta"], "/v1beta/models/gemini-nano-banana-2.1:batchGenerateContent")
        self.assertEqual(json.loads(crear["cuerpo"]),
                         {"batch": {"display_name": "ep01-prueba", "input_config": {"file_name": "files/f7"}}})
        self.assertEqual(por_lotes.estado_de(lote), "PENDING")
        self.assertEqual(por_lotes.estado_de(self.cliente.leer_lote("batches/b9")), "RUNNING")
        self.assertEqual(self.falso.peticiones[-1]["ruta"], "/v1beta/batches/b9")
        self.cliente.contar_tokens("gemini-nano-banana-2.1", {"contents": []})
        self.assertEqual(json.loads(self.falso.peticiones[-1]["cuerpo"]),
                         {"generateContentRequest": {"model": "models/gemini-nano-banana-2.1", "contents": []}})
        destino = Path(tempfile.mkdtemp()) / "r.jsonl"
        self.cliente.descargar("files/res", destino)
        self.assertEqual(self.falso.peticiones[-1]["ruta"], "/download/v1beta/files/res:download?alt=media")
        self.assertEqual(destino.read_bytes(), b'{"key": "E01-001"}\n')
        self.cliente.cancelar_lote("batches/b9")
        self.assertEqual(self.falso.peticiones[-1]["ruta"], "/v1beta/batches/b9:cancel")


if __name__ == "__main__":
    unittest.main()
