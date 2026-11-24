"""Qwen-Image-Edit-2511 en ComfyUI (0.13): el flujo, la elección del modelo desde el estilo y la comprobación sin
generar. Sin ComfyUI: ComfyFalso dibuja."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))
sys.path.insert(0, str(RAIZ / "herramientas"))

from programa import canal_ejercicios as ce  # noqa: E402
from programa.comfy import MODELOS_QWEN, flujo_de, flujo_qwen  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from test_ejercicios import ComfyFalso, entorno_ej  # noqa: E402
from test_flujo_simple import entorno_simple  # noqa: E402

import comprobar_qwen  # noqa: E402


def tipos(flujo: dict) -> dict[str, dict]:
    return {n["class_type"]: n for n in flujo.values()}


class PruebaFlujoQwen(unittest.TestCase):
    def test_flujo(self):
        f = flujo_qwen("draw it", ["personaje.png", "pose.png"], 7, 1344, 768, "x/y")
        t = tipos(f)
        for n in ("UNETLoader", "CLIPLoader", "VAELoader", "LoraLoaderModelOnly", "ModelSamplingAuraFlow", "CFGNorm",
                  "TextEncodeQwenImageEditPlus", "FluxKontextMultiReferenceLatentMethod", "EmptySD3LatentImage",
                  "KSampler", "VAEDecode", "SaveImage"):
            self.assertIn(n, t)
        self.assertEqual(t["UNETLoader"]["inputs"]["unet_name"], MODELOS_QWEN["unet"])
        self.assertEqual(t["CLIPLoader"]["inputs"]["type"], "qwen_image")
        k = t["KSampler"]["inputs"]
        self.assertEqual((k["steps"], k["cfg"], k["sampler_name"], k["scheduler"], k["seed"]), (8, 1.0, "euler", "simple", 7))
        self.assertEqual(t["ModelSamplingAuraFlow"]["inputs"]["shift"], 3.1)
        textos = [n for n in f.values() if n["class_type"] == "TextEncodeQwenImageEditPlus"]
        self.assertEqual(sorted(x["inputs"]["prompt"] for x in textos), ["", "draw it"])  # el negativo, vacío
        self.assertTrue(all("image1" in x["inputs"] and "image2" in x["inputs"] and "image3" not in x["inputs"]
                            for x in textos))
        self.assertEqual((t["EmptySD3LatentImage"]["inputs"]["width"], t["EmptySD3LatentImage"]["inputs"]["height"]),
                         (1344, 768))
        sin = tipos(flujo_qwen("x", ["a.png"], 1, 64, 64, "p", pasos=40, modelos={"lora": ""}))
        self.assertNotIn("LoraLoaderModelOnly", sin)
        self.assertEqual(sin["KSampler"]["inputs"]["cfg"], 4.0)  # sin acelerador, el cfg de la plantilla
        self.assertEqual(t["LoraLoaderModelOnly"]["inputs"]["lora_name"], MODELOS_QWEN["lora"])  # 8 pasos
        rapido = tipos(flujo_qwen("x", ["a.png"], 1, 64, 64, "p", pasos=4))  # 0.13.5: el acelerador de 4 pasos
        self.assertEqual(rapido["LoraLoaderModelOnly"]["inputs"]["lora_name"], MODELOS_QWEN["lora_4"])
        self.assertEqual((rapido["KSampler"]["inputs"]["steps"], rapido["KSampler"]["inputs"]["cfg"]), (4, 1.0))

    def test_elegir_el_flujo(self):
        p = dict(prompt="x", referencias=["a.png"], semilla=1, ancho=64, alto=64, prefijo="p", pasos=8)
        self.assertIn("TextEncodeQwenImageEditPlus", tipos(flujo_de({**p, "motor": "qwen"})))
        self.assertIn("Flux2Scheduler", tipos(flujo_de(p)))

    def test_comprobar_sin_generar(self):
        f = flujo_qwen("x", ["a.png", "b.png"], 1, 64, 64, "p")
        info = {}
        for n in f.values():
            info.setdefault(n["class_type"], {"input": {"required": {}, "optional": {}}})
            for k, v in n["inputs"].items():
                lista = isinstance(v, str) and k in ("unet_name", "clip_name", "vae_name", "lora_name", "type", "image",
                                                     "sampler_name", "scheduler", "reference_latents_method",
                                                     "upscale_method")
                info[n["class_type"]]["input"]["required"][k] = (["?"] if isinstance(v, list) else [[v]] if lista else
                                                                 ["STRING"] if isinstance(v, str) else ["FLOAT"])
        self.assertEqual(comprobar_qwen.problemas(f, info), [])
        info["UNETLoader"]["input"]["required"]["unet_name"] = [["flux-2-klein-4b.safetensors"]]
        del info["CFGNorm"]
        fallos = comprobar_qwen.problemas(f, info)
        self.assertTrue(any("CFGNorm" in x for x in fallos))
        self.assertTrue(any("falta descargar" in x for x in fallos))


class PruebaEstiloQwen(unittest.TestCase):
    def test_estilo_del_canal(self):
        e = ce.cargar_estilo(RAIZ / "estilos" / "blue-gains-qwen")
        self.assertEqual((e.modelo, e.pasos, e.simple, e.canal), ("qwen", 8, True, "Blue Gains"))
        self.assertEqual(ce.cargar_estilo(RAIZ / "estilos" / "blue-gains").modelo, "flux")
        r = ce.cargar_estilo(RAIZ / "estilos" / "blue-gains-qwen-rapido")  # 0.13.5: el modo rápido
        self.assertEqual((r.modelo, r.pasos, r.semillas, r.acelerador, r.juez_visual), ("qwen", 4, 1, True, False))

    def test_genera_con_qwen(self):
        tmp, cfg, ep = entorno_simple()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("[generacion]", '[generacion]\nmodelo = "qwen"', 1),
                           encoding="utf-8")
        estilo = ce.cargar_estilo(ep.carpeta)
        self.assertEqual((estilo.modelo, estilo.pasos), ("qwen", 4))  # el estilo de las pruebas dice «pasos = 4»

        class ComfyQwen(ComfyFalso):
            liberadas = 0

            def liberar(self):
                ComfyQwen.liberadas += 1

        c = ComfyQwen(rojo="")
        ruta = ce.generar_escena_ejercicio(ep, cfg, c, "E09-001", aviso=lambda *_: None)
        self.assertTrue(all(p["motor"] == "qwen" for p in c.pedidos))
        self.assertEqual(ComfyQwen.liberadas, 2)  # antes y después del juez
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["modelo"], "Qwen-Image-Edit-2511 (ComfyUI)")
        ce.arreglar_zona(abrir_episodio(cfg, "ep09"), cfg, c, "E09-001", "fix", [500, 200, 100, 100], aviso=lambda *_: None)
        self.assertEqual(c.pedidos[-1]["motor"], "qwen")

    def test_en_la_lista_de_estilos(self):
        from programa.galeria import App
        tmp, cfg = entorno_ej()
        import shutil
        shutil.copytree(RAIZ / "estilos" / "blue-gains-qwen", tmp / "estilos" / "blue-gains-qwen")
        app = App(cfg, cliente=object(), aviso=lambda *_: None, dormir=lambda s: None, abrir_carpeta=lambda p: None,
                  comfy=ComfyFalso())
        modelos = {e["nombre"]: e["modelo"] for e in app.estilos_canal()}
        self.assertEqual((modelos["blue-gains"], modelos["blue-gains-qwen"]), ("flux", "qwen"))


class PruebaGraficaAlquilada(unittest.TestCase):
    """0.13.1: calidad completa, vaciar la memoria solo con poca RAM y el script de descarga de la gráfica."""

    def test_calidad_completa(self):
        p = dict(prompt="x", referencias=["a.png"], semilla=1, ancho=64, alto=64, prefijo="p", motor="qwen", pasos=40,
                 acelerador=False)
        t = tipos(flujo_de(p))
        self.assertNotIn("LoraLoaderModelOnly", t)
        self.assertEqual((t["KSampler"]["inputs"]["steps"], t["KSampler"]["inputs"]["cfg"]), (40, 4.0))
        self.assertIn("LoraLoaderModelOnly", tipos(flujo_de({**p, "acelerador": True, "pasos": 8})))
        e = ce.cargar_estilo(RAIZ / "estilos" / "blue-gains-qwen-calidad")
        self.assertEqual((e.modelo, e.acelerador, e.pasos), ("qwen", False, 40))

    def test_pasada_de_afinado(self):
        """0.15.11: la pasada de afinado parte de una imagen hecha (VAEEncode) y solo redibuja una parte (denoise)."""
        p = dict(prompt="x", referencias=["a.png"], semilla=1, ancho=64, alto=64, prefijo="p", motor="qwen", pasos=20,
                 acelerador=False, inicio="hecha.png", denoise=0.5)
        f = flujo_de(p)
        t = tipos(f)
        self.assertNotIn("EmptySD3LatentImage", t)
        self.assertEqual(t["VAEEncode"]["inputs"]["pixels"], ["90", 0])
        self.assertEqual(f["90"]["inputs"]["image"], "hecha.png")
        self.assertEqual((t["KSampler"]["inputs"]["denoise"], t["KSampler"]["inputs"]["latent_image"]), (0.5, ["91", 0]))
        sin = tipos(flujo_de({k: v for k, v in p.items() if k not in ("inicio", "denoise")}))
        self.assertEqual(sin["KSampler"]["inputs"]["denoise"], 1.0)  # sin «inicio», la imagen se dibuja entera
        self.assertIn("EmptySD3LatentImage", sin)

    def test_memoria_justa(self):
        from programa.comfy import ClienteComfy, ErrorComfy
        G = 10 ** 9
        for ram, vram, justa in ((34 * G, 8 * G, True), (128 * G, 8 * G, False), (50 * G, 48 * G, False), (None, 0, True)):
            c = ClienteComfy("http://127.0.0.1:1")

            def falso(metodo, ruta, *a, ram=ram, vram=vram, **k):
                if ram is None:
                    raise ErrorComfy("no contesta")
                return {"system": {"ram_total": ram}, "devices": [{"vram_total": vram}]}

            c._json = falso
            self.assertEqual(c.memoria_justa(), justa)
        tmp, cfg, ep = entorno_simple()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("[generacion]", '[generacion]\nmodelo = "qwen"', 1),
                           encoding="utf-8")

        class ComfyGrande(ComfyFalso):
            liberadas = 0

            def liberar(self):
                ComfyGrande.liberadas += 1

            def memoria_justa(self):
                return False  # una gráfica alquilada con mucha RAM: no se vacía

        ce.generar_escena_ejercicio(ep, cfg, ComfyGrande(rojo=""), "E09-001", aviso=lambda *_: None)
        self.assertEqual(ComfyGrande.liberadas, 0)

    def test_lee_la_imagen_del_nodo_que_la_guarda(self):
        """0.13.3: Qwen guarda en el nodo 14 (FLUX, en el 13). Antes se buscaba siempre en el 13 y fallaba con
        «ComfyUI terminó sin guardar ninguna imagen» (qw02 en la gráfica alquilada, 21/11/2026)."""
        from programa.comfy import ClienteComfy
        for motor, nodo in (("qwen", "14"), ("flux", "13")):
            c = ClienteComfy("http://127.0.0.1:1", dormir=lambda s: None)
            encolados = []
            c.encolar = lambda f: encolados.append(f) or "pid"
            c.esperar = lambda pid, *a, **k: {"outputs": {nodo: {"images": [
                {"filename": "x_00001_.png", "subfolder": "imagenes-lucian/qw02", "type": "output"}]}}}
            c.descargar = lambda s: b"png"
            hechas = c.generar_varias([dict(prompt="x", referencias=["a.png"], semilla=3, ancho=64, alto=64, prefijo="p",
                                            pasos=8, motor=motor)])
            self.assertEqual((hechas[0].salida.archivo, hechas[0].semilla, hechas[0].datos), ("x_00001_.png", 3, b"png"))
            self.assertEqual(ClienteComfy._nodo_guardar(encolados[0]), nodo)

    def test_mancuerna_de_muestra(self):
        """0.13.6: en el flujo simple, la mancuerna de muestra va la última en las escenas con mancuernas, con su frase."""
        from PIL import Image
        tmp, cfg, ep = entorno_simple()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        texto = archivo.read_text(encoding="utf-8")
        if 'mancuerna = "refs/mancuerna.png"' not in texto:
            texto = texto.replace("[referencias]", '[referencias]\nmancuerna = "refs/mancuerna.png"', 1)
            archivo.write_text(texto, encoding="utf-8")
        muestra = ep.carpeta / "refs" / "mancuerna.png"  # la copia temporal del estilo del canal la trae: fuera
        if muestra.exists():
            muestra.unlink()
        sin_muestra = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, sin_muestra, "E09-004", aviso=lambda *_: None)  # sin el archivo, nada
        self.assertNotIn("Every dumbbell", sin_muestra.pedidos[0]["prompt"])
        (ep.carpeta / "refs").mkdir(exist_ok=True)
        Image.new("RGB", (64, 40), "black").save(ep.carpeta / "refs" / "mancuerna.png")
        c = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c, "E09-004", aviso=lambda *_: None)  # «a dumbbell lateral raise»
        refs = c.pedidos[0]["referencias"]
        self.assertTrue(refs[-1].startswith("mancuerna") or "/mancuerna" in refs[-1], refs)
        self.assertIn(f"Every dumbbell looks exactly like the dumbbell in image {len(refs)}", c.pedidos[0]["prompt"])
        self.assertLessEqual(len(refs), ce.MAX_REFERENCIAS)
        ruta = ce.generar_escena_ejercicio(ep, cfg, ComfyFalso(rojo=""), "E09-004", aviso=lambda *_: None)
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertIn("mancuerna.png", meta["referencias"])  # el registro de la imagen también la apunta
        c2 = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c2, "E09-001", aviso=lambda *_: None)  # curl con barra: sin mancuerna
        self.assertFalse(any("mancuerna" in r for r in c2.pedidos[0]["referencias"]))
        self.assertNotIn("Every dumbbell", c2.pedidos[0]["prompt"])

    def test_primer_plano_sin_cuerpo_entero(self):
        """0.13.4: con «close-up» en el texto, la vista del prompt no dice «full body» (bg10: salía el cuerpo entero)."""
        from types import SimpleNamespace as N
        e = ce.cargar_estilo(RAIZ / "estilos" / "blue-gains-qwen")
        self.assertIn("full body", ce.vista_del_prompt(N(vista="frontal", fila=N(escena_en="standing tall")), e))
        for texto in ("close-up of his hand holding a dumbbell", "tight Close up crop of his arm"):
            v = ce.vista_del_prompt(N(vista="lateral", fila=N(escena_en=texto)), e)
            self.assertNotIn("full body", v.lower())
            self.assertTrue(v.startswith("Side profile view") and v.endswith(", close-up"), v)

    def test_comprobar_la_direccion_escrita(self):
        """0.13.3: «Comprobar» prueba la dirección escrita en Ajustes, aunque no esté guardada."""
        from programa.galeria import App
        tmp, cfg = entorno_ej()
        app = App(cfg, cliente=object(), aviso=lambda *_: None, dormir=lambda s: None, abrir_carpeta=lambda p: None,
                  comfy=ComfyFalso())
        self.assertTrue(app.comfy_vivo()["ok"])  # la guardada (aquí, el ComfyUI falso)
        self.assertTrue(app.comfy_vivo(cfg.comfy_url)["ok"])
        r = app.comfy_vivo("http://ejemplo.com:8188")
        self.assertFalse(r["ok"])
        self.assertIn("este ordenador", r["error"])
        r = app.comfy_vivo("http://127.0.0.1:1/")  # nadie escucha en el 1: prueba esa, no la guardada
        self.assertEqual((r["ok"], r["url"]), (False, "http://127.0.0.1:1"))

    def test_cabecera_con_qwen(self):
        """0.13.3: la cabecera del episodio dice el modelo del estilo, el flujo simple y su tiempo."""
        from programa.galeria import App
        tmp, cfg, ep = entorno_simple()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("[generacion]", '[generacion]\nmodelo = "qwen"', 1),
                           encoding="utf-8")
        app = App(cfg, cliente=object(), aviso=lambda *_: None, dormir=lambda s: None, abrir_carpeta=lambda p: None,
                  comfy=ComfyFalso())
        d = app.estado_ep("ep09")
        self.assertEqual(d["modelo"], "Qwen-Image-Edit-2511 (4 pasos, rápido) en ComfyUI")  # el estilo de las pruebas: 4
        g = d["generacion"]
        self.assertEqual((g["simple"], g["seg_imagen"], g["comfy_url"]), (True, 19, cfg.comfy_url))
        self.assertEqual(ce.segundos_por_imagen(ce.cargar_estilo(RAIZ / "estilos" / "blue-gains-qwen")), 31)
        self.assertEqual(ce.segundos_por_imagen(ce.cargar_estilo(RAIZ / "estilos" / "blue-gains-qwen-calidad")), 150)
        self.assertEqual(ce.segundos_por_imagen(ce.cargar_estilo(RAIZ / "estilos" / "blue-gains")), 14)
        archivo.write_text(archivo.read_text(encoding="utf-8").replace('modelo = "qwen"', 'modelo = "qwen"\nacelerador = false'),
                           encoding="utf-8")
        self.assertIn("calidad completa", app.estado_ep("ep09")["modelo"])

    def test_script_de_descarga(self):
        sys.path.insert(0, str(RAIZ / "herramientas" / "gpu_alquilada"))
        import bajar_modelos
        from programa.comfy import MODELOS_IMAGEN, MODELOS_JUEZ
        todos = bajar_modelos.QWEN + bajar_modelos.JUEZ + bajar_modelos.FLUX
        for carpeta, nombre, url, sha, gb in todos:
            self.assertIn(carpeta, ("diffusion_models", "text_encoders", "vae", "loras"))
            self.assertEqual(len(sha), 64)
            self.assertTrue(url.startswith("https://huggingface.co/") and url.endswith(nombre))
        nombres = {a[1] for a in todos}
        usados = {MODELOS_QWEN[k] for k in ("unet", "clip", "vae", "lora", "lora_4")} | {MODELOS_JUEZ["clip"]} | \
            {MODELOS_IMAGEN[k] for k in ("unet", "clip", "vae")}
        self.assertEqual(nombres, usados)  # baja justo lo que usa el programa
        self.assertEqual(bajar_modelos.carpeta_de_modelos("/tmp/x"), Path("/tmp/x"))


if __name__ == "__main__":
    unittest.main()
