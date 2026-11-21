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


if __name__ == "__main__":
    unittest.main()
