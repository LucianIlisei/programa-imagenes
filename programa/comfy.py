"""Conexión con ComfyUI, en este ordenador, para los canales de ejercicios (desde la 0.10).

Solo biblioteca estándar (urllib), como gemini.py: en el ordenador del creador no se pueden instalar
dependencias compiladas. ComfyUI es gratis: aquí no hay nada que cobre.

Lo que se usa de su API (comprobado con ComfyUI 0.44.2, Comfy Desktop, el 16/11/2026):
  POST /prompt {prompt, client_id} → {prompt_id} (o node_errors)
  GET  /history/<prompt_id>         → {"<id>": {"status": {...}, "outputs": {"<nodo>": {...}}}}
  GET  /view?filename=&subfolder=&type=output
  POST /upload/image (multipart: image, subfolder, type=input, overwrite)
  POST /interrupt, POST /queue {"clear": true}, POST /free {"unload_models": true}
  GET  /system_stats

Flujos: la imagen (FLUX.2 klein 4B, 4 pasos, referencias con ReferenceLatent), los puntos del cuerpo y de
las manos (DWPose), la pasada de manos (un recorte rehecho con FLUX) y el juez visual (Qwen3-VL 4B con el
nodo TextGenerateV2). Para leer una imagen de la carpeta de salida de ComfyUI,
LoadImage admite «subcarpeta/archivo.png [output]».
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field

URL_POR_DEFECTO = "http://127.0.0.1:8188"
ID_CLIENTE = "imagenes-lucian"

MODELOS_IMAGEN = {
    "unet": "flux-2-klein-4b.safetensors",
    "clip": "qwen_3_4b.safetensors",
    "clip_tipo": "flux2",
    "vae": "flux2-vae.safetensors",
}
# El «type» del CLIPLoader del juez es «ideogram4», como en la plantilla oficial llm_qwen3vl_text_gen.
MODELOS_JUEZ = {"clip": "qwen3vl_4b_fp8_scaled.safetensors", "clip_tipo": "ideogram4"}

# ComfyUI hace una cosa cada vez: una escena entera (generar y juzgar sus candidatas) se hace de un
# tirón, para no cambiar de modelo a cada imagen (FLUX y Qwen3-VL no caben a la vez en 8 GB).
CERROJO = threading.RLock()


class ErrorComfy(Exception):
    """ComfyUI ha rechazado el flujo o ha fallado al hacerlo."""


class ComfyCerrado(ErrorComfy):
    """ComfyUI no responde: no está abierto o escucha en otra dirección."""


@dataclass
class Salida:
    """Una imagen que ComfyUI ha guardado en su carpeta de salida."""

    archivo: str
    subcarpeta: str = ""
    tipo: str = "output"

    @property
    def como_entrada(self) -> str:
        """Cómo se cita en un LoadImage para usarla de referencia sin volver a subirla."""
        sub = self.subcarpeta.replace("\\", "/").strip("/")
        return f"{sub + '/' if sub else ''}{self.archivo} [{self.tipo}]"


@dataclass
class Hecha:
    """Una imagen terminada: sus bytes y dónde la ha dejado ComfyUI."""

    datos: bytes
    salida: Salida
    prompt_id: str
    segundos: float
    semilla: int | None = None
    extra: dict = field(default_factory=dict)


# --------------------------------------------------------------------------
# Flujos (formato API)
# --------------------------------------------------------------------------
def flujo_imagen(prompt: str, referencias: list[str], semilla: int, ancho: int, alto: int, prefijo: str,
                 pasos: int = 4, modelos: dict | None = None) -> dict:
    """FLUX.2 klein 4B destilado: euler, cfg 1, `pasos` pasos. Cada referencia (nombre en la carpeta de
    entrada de ComfyUI, o «… [output]») entra con VAEEncode → ReferenceLatent en el positivo y en el
    negativo (que es el positivo a cero). La primera es «image 1», la segunda «image 2»…"""
    m = {**MODELOS_IMAGEN, **(modelos or {})}
    f = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_tipo"]}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
        "7": {"class_type": "RandomNoise", "inputs": {"noise_seed": int(semilla)}},
        "8": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "9": {"class_type": "Flux2Scheduler", "inputs": {"steps": int(pasos), "width": int(ancho), "height": int(alto)}},
        "10": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": int(ancho), "height": int(alto), "batch_size": 1}},
        "11": {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["7", 0], "guider": ["6", 0], "sampler": ["8", 0], "sigmas": ["9", 0], "latent_image": ["10", 0]}},
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}},
        "13": {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": prefijo}},
    }
    pos, neg = ["4", 0], ["5", 0]
    for i, ref in enumerate(referencias):
        b = 20 + 10 * i
        f[str(b)] = {"class_type": "LoadImage", "inputs": {"image": ref}}
        f[str(b + 1)] = {"class_type": "ImageScaleToTotalPixels", "inputs": {
            "image": [str(b), 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 1}}
        f[str(b + 2)] = {"class_type": "VAEEncode", "inputs": {"pixels": [str(b + 1), 0], "vae": ["3", 0]}}
        f[str(b + 3)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": pos, "latent": [str(b + 2), 0]}}
        f[str(b + 4)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": neg, "latent": [str(b + 2), 0]}}
        pos, neg = [str(b + 3), 0], [str(b + 4), 0]
    f["6"] = {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": pos, "negative": neg, "cfg": 1.0}}
    return f


# Qwen-Image-Edit-2511 (0.13, Apache 2.0; el creador quiere probarlo antes de alquilar una gráfica): la plantilla
# oficial de ComfyUI (image_qwen_image_edit_2511) con el acelerador Lightning de 8 pasos (cfg 1, euler, simple),
# ModelSamplingAuraFlow 3.1 y CFGNorm 1. Las referencias entran por TextEncodeQwenImageEditPlus («image 1», «image 2»,
# hasta 3) y por FluxKontextMultiReferenceLatentMethod «index_timestep_zero», en el positivo y en el negativo (vacío).
# Pesa mucho más que FLUX klein (20,5 GB + 9,4 GB): con 8 GB de VRAM, ComfyUI pasa parte a la RAM y tarda más.
MODELOS_QWEN = {
    "unet": "qwen_image_edit_2511_fp8mixed.safetensors",
    "clip": "qwen_2.5_vl_7b_fp8_scaled.safetensors",
    "clip_tipo": "qwen_image",
    "vae": "qwen_image_vae.safetensors",
    "lora": "Qwen-Image-Edit-2511-Lightning-8steps-V1.0-bf16.safetensors",
    # 0.13.5: el acelerador de 4 pasos (el «modo rápido»: el estilo con pasos = 4). Mismo autor y licencia (Apache 2.0).
    "lora_4": "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
}
PASOS_QWEN = 8
SHIFT_QWEN = 3.1


def flujo_qwen(prompt: str, referencias: list[str], semilla: int, ancho: int, alto: int, prefijo: str,
               pasos: int = PASOS_QWEN, modelos: dict | None = None, cfg: float | None = None,
               inicio: str | None = None, denoise: float = 1.0) -> dict:
    """Qwen-Image-Edit-2511: la imagen de ancho × alto con el prompt y hasta 3 referencias («image 1»…). Con el
    acelerador (lora), cfg 1; sin él (lora vacío), los 40 pasos y cfg 4 de la plantilla sin acelerar. Con 4 pasos o
    menos, el acelerador de 4 pasos (lora_4, 0.13.5); si no, el de 8."""
    m = {**MODELOS_QWEN, **(modelos or {})}
    con_lora = bool(m.get("lora"))
    if con_lora and pasos <= 4 and m.get("lora_4"):
        m["lora"] = m["lora_4"]
    cfg = float(cfg if cfg is not None else (1.0 if con_lora else 4.0))
    f = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_tipo"]}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
    }
    modelo = ["1", 0]
    if con_lora:
        f["4"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": modelo, "lora_name": m["lora"],
                                                                 "strength_model": 1.0}}
        modelo = ["4", 0]
    f["5"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": modelo, "shift": SHIFT_QWEN}}
    f["6"] = {"class_type": "CFGNorm", "inputs": {"model": ["5", 0], "strength": 1.0}}
    imagenes = {}
    for i, ref in enumerate(referencias[:3]):
        b = 20 + 10 * i
        f[str(b)] = {"class_type": "LoadImage", "inputs": {"image": ref}}
        f[str(b + 1)] = {"class_type": "ImageScaleToTotalPixels", "inputs": {
            "image": [str(b), 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 1}}
        imagenes[f"image{i + 1}"] = [str(b + 1), 0]
    f["7"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "prompt": prompt,
                                                                       "vae": ["3", 0], **imagenes}}
    f["8"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "prompt": "",
                                                                       "vae": ["3", 0], **imagenes}}
    f["9"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {
        "conditioning": ["7", 0], "reference_latents_method": "index_timestep_zero"}}
    f["10"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {
        "conditioning": ["8", 0], "reference_latents_method": "index_timestep_zero"}}
    if inicio:
        # 0.15.11, pasada de afinado: se parte de una imagen ya hecha (`inicio`, subida a ComfyUI) y solo se redibuja
        # una parte (denoise): la pose y el fondo se quedan; el detalle (las manos) se rehace
        f["90"] = {"class_type": "LoadImage", "inputs": {"image": inicio}}
        f["91"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["90", 0], "vae": ["3", 0]}}
        latente = ["91", 0]
    else:
        f["11"] = {"class_type": "EmptySD3LatentImage", "inputs": {"width": int(ancho), "height": int(alto),
                                                                   "batch_size": 1}}
        latente = ["11", 0]
    f["12"] = {"class_type": "KSampler", "inputs": {
        "model": ["6", 0], "seed": int(semilla), "steps": int(pasos), "cfg": cfg, "sampler_name": "euler",
        "scheduler": "simple", "positive": ["9", 0], "negative": ["10", 0], "latent_image": latente,
        "denoise": float(denoise) if inicio else 1.0}}
    f["13"] = {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}}
    f["14"] = {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": prefijo}}
    return f


def flujo_de(p: dict) -> dict:
    """El flujo de un pedido: Qwen-Image-Edit si p["motor"] == "qwen" (sin el acelerador si p["acelerador"] es
    False: la calidad completa de la plantilla); si no, FLUX.2 klein (el de siempre)."""
    if p.get("motor") == "qwen":
        return flujo_qwen(p["prompt"], p["referencias"], p["semilla"], p["ancho"], p["alto"], p["prefijo"],
                          p.get("pasos", PASOS_QWEN), modelos=None if p.get("acelerador", True) else {"lora": ""},
                          inicio=p.get("inicio"), denoise=p.get("denoise", 1.0))
    return flujo_imagen(p["prompt"], p["referencias"], p["semilla"], p["ancho"], p["alto"], p["prefijo"],
                        p.get("pasos", 4))


def flujo_mano(imagen: str, caja: tuple[int, int, int] | None, referencia: str, prompt: str, semilla: int,
               prefijo: str, lado_px: int = 768, pasos: int = 4, referencia_primero: bool = False,
               modelos: dict | None = None) -> dict:
    """Pasada de manos (manos.py): rehace con FLUX un recorte cuadrado («image 1»: `imagen` entera, o su cuadrado
    `caja` = (x, y, lado)) a lado_px, mirando también `referencia` («image 2»: la mano de la biblioteca ya
    alineada). Con referencia_primero, el orden es el contrario (probado: así FLUX tira lo que no está en la
    referencia, también la ropa; por eso no se usa)."""
    m = {**MODELOS_IMAGEN, **(modelos or {})}
    f = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_tipo"]}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
        "7": {"class_type": "RandomNoise", "inputs": {"noise_seed": int(semilla)}},
        "8": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "9": {"class_type": "Flux2Scheduler", "inputs": {"steps": int(pasos), "width": int(lado_px), "height": int(lado_px)}},
        "10": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": int(lado_px), "height": int(lado_px), "batch_size": 1}},
        "11": {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["7", 0], "guider": ["6", 0], "sampler": ["8", 0], "sigmas": ["9", 0], "latent_image": ["10", 0]}},
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}},
        "13": {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": prefijo}},
        # el recorte
        "20": {"class_type": "LoadImage", "inputs": {"image": imagen}},
        "22": {"class_type": "ImageScale", "inputs": {"image": ["21", 0] if caja else ["20", 0], "upscale_method": "lanczos",
                                                      "width": int(lado_px), "height": int(lado_px), "crop": "disabled"}},
        "23": {"class_type": "VAEEncode", "inputs": {"pixels": ["22", 0], "vae": ["3", 0]}},
        # la mano de la biblioteca, alineada
        "30": {"class_type": "LoadImage", "inputs": {"image": referencia}},
        "31": {"class_type": "ImageScale", "inputs": {"image": ["30", 0], "upscale_method": "lanczos",
                                                      "width": int(lado_px), "height": int(lado_px), "crop": "disabled"}},
        "32": {"class_type": "VAEEncode", "inputs": {"pixels": ["31", 0], "vae": ["3", 0]}},
    }
    if caja:
        x, y, lado = (int(v) for v in caja)
        f["21"] = {"class_type": "ImageCrop", "inputs": {"image": ["20", 0], "width": lado, "height": lado, "x": x, "y": y}}
    orden = ["32", "23"] if referencia_primero else ["23", "32"]
    pos, neg = ["4", 0], ["5", 0]
    for i, lat in enumerate(orden):
        b = 40 + 2 * i
        f[str(b)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": pos, "latent": [lat, 0]}}
        f[str(b + 1)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": neg, "latent": [lat, 0]}}
        pos, neg = [str(b), 0], [str(b + 1), 0]
    f["6"] = {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": pos, "negative": neg, "cfg": 1.0}}
    return f


def flujo_pose(imagen: str, caja: tuple[int, int, int, int] | None = None) -> dict:
    """DWPose (nodo «DWPose Estimator» de comfyui_controlnet_aux) sobre la imagen, recortada a `caja`
    (x, y, ancho, alto). Sin el recorte no encuentra al personaje: probado el 16/11/2026, con la imagen
    entera solo lo veía de espaldas. Sin detector de personas («None»): el recorte ya es el personaje.
    También da los puntos de las manos (para la pasada de manos, 0.10.3): apenas tarda más."""
    f = {"1": {"class_type": "LoadImage", "inputs": {"image": imagen}}}
    origen = ["1", 0]
    if caja:
        x, y, w, h = (int(v) for v in caja)
        f["4"] = {"class_type": "ImageCrop", "inputs": {"image": origen, "width": w, "height": h, "x": x, "y": y}}
        origen = ["4", 0]
    f["2"] = {"class_type": "DWPreprocessor", "inputs": {
        "image": origen, "detect_hand": "enable", "detect_body": "enable", "detect_face": "disable", "resolution": 768,
        "bbox_detector": "None", "pose_estimator": "dw-ll_ucoco_384_bs5.torchscript.pt", "scale_stick_for_xinsr_cn": "disable"}}
    f["3"] = {"class_type": "PreviewImage", "inputs": {"images": ["2", 0]}}
    return f


def flujo_juez(imagen: str, pregunta: str, max_tokens: int = 500, modelos: dict | None = None) -> dict:
    """Qwen3-VL 4B mira una imagen y contesta (sin muestreo: siempre lo mismo para lo mismo)."""
    m = {**MODELOS_JUEZ, **(modelos or {})}
    return {
        "1": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_tipo"]}},
        "2": {"class_type": "LoadImage", "inputs": {"image": imagen}},
        "3": {"class_type": "TextGenerateV2", "inputs": {
            "clip": ["1", 0], "prompt": pregunta, "max_length": int(max_tokens), "sampling_mode": "off",
            "images.image1": ["2", 0], "thinking": False, "use_default_template": True, "mtp": "auto"}},
        "4": {"class_type": "PreviewAny", "inputs": {"source": ["3", 0]}},
    }


# --------------------------------------------------------------------------
# Cliente
# --------------------------------------------------------------------------
def _multipart(campos: dict[str, str], archivo: tuple[str, str, bytes, str]) -> tuple[bytes, str]:
    frontera = "----imagenes-lucian-" + uuid.uuid4().hex
    partes = []
    for nombre, valor in campos.items():
        partes.append(f'--{frontera}\r\nContent-Disposition: form-data; name="{nombre}"\r\n\r\n{valor}\r\n'.encode())
    campo, nombre_archivo, datos, mime = archivo
    partes.append(
        f'--{frontera}\r\nContent-Disposition: form-data; name="{campo}"; filename="{nombre_archivo}"\r\n'
        f"Content-Type: {mime}\r\n\r\n".encode() + datos + b"\r\n")
    partes.append(f"--{frontera}--\r\n".encode())
    return b"".join(partes), f"multipart/form-data; boundary={frontera}"


class ClienteComfy:
    def __init__(self, url: str = URL_POR_DEFECTO, tiempo_max_s: int = 900, dormir=time.sleep, sondeo_s: float = 1.0):
        self.url = (url or URL_POR_DEFECTO).rstrip("/")
        self.tiempo_max_s = tiempo_max_s
        self.dormir = dormir
        self.sondeo_s = sondeo_s
        self._subidas: dict[tuple[str, str], str] = {}  # (subcarpeta, nombre) → nombre en ComfyUI
        self._ram_total: int | None = None  # la RAM y la tarjeta del ordenador de ComfyUI (memoria_justa)
        self._vram_total = 0

    # -- HTTP --------------------------------------------------------------
    def _http(self, metodo: str, ruta: str, datos: bytes | None = None, tipo: str | None = None, tiempo_s: float = 30) -> bytes:
        cabeceras = {"Content-Type": tipo} if tipo else {}
        pet = urllib.request.Request(self.url + ruta, data=datos, method=metodo, headers=cabeceras)
        try:
            with urllib.request.urlopen(pet, timeout=tiempo_s) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            cuerpo = exc.read().decode("utf-8", "replace")[:2000]
            raise ErrorComfy(f"ComfyUI respondió {exc.code} a {ruta}: {cuerpo}") from exc
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as exc:
            raise ComfyCerrado(
                f"ComfyUI no responde en {self.url}. Ábrelo (Comfy Desktop) y espera a ver el lienzo; "
                f"si usa otro puerto, cámbialo en Ajustes. Detalle: {exc}") from exc

    def _json(self, metodo: str, ruta: str, cuerpo: dict | None = None, tiempo_s: float = 30) -> dict:
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        res = self._http(metodo, ruta, datos, "application/json" if datos is not None else None, tiempo_s)
        return json.loads(res.decode("utf-8") or "{}")

    # -- utilidades --------------------------------------------------------
    def vivo(self) -> dict:
        """Datos de ComfyUI (versión, tarjeta). Lanza ComfyCerrado si no responde."""
        return self._json("GET", "/system_stats", tiempo_s=5)

    def modelos(self, carpeta: str) -> list[str]:
        try:
            return list(self._json("GET", f"/models/{urllib.parse.quote(carpeta)}", tiempo_s=10))
        except ErrorComfy:
            return []

    def parar(self) -> None:
        self._json("POST", "/queue", {"clear": True})
        self._http("POST", "/interrupt", b"", "application/json")

    def memoria_justa(self) -> bool:
        """¿Va justa de memoria la máquina de ComfyUI? Con Qwen, entonces hay que vaciarla al cambiar de modelo (en el
        portátil del creador, 8 GB de tarjeta y 34 GB de RAM, ComfyUI se cerraba). Con una tarjeta de 40 GB o más
        (la A40 alquilada: 48 GB, con 50 GB de RAM) caben Qwen y el juez a la vez, y vaciarla obligaba a volver a
        cargar 30 GB en cada escena; con mucha RAM (64 GB o más), tampoco hace falta."""
        if self._ram_total is None:
            try:
                s = self._json("GET", "/system_stats", tiempo_s=20)
                self._ram_total = int((s.get("system") or {}).get("ram_total") or 0)
                self._vram_total = int(((s.get("devices") or [{}])[0] or {}).get("vram_total") or 0)
            except (ErrorComfy, ValueError, TypeError, IndexError, AttributeError):
                self._ram_total, self._vram_total = 0, 0
        if self._vram_total >= 40 * 10 ** 9:
            return False
        return not self._ram_total or self._ram_total < 64 * 10 ** 9

    def liberar(self) -> None:
        try:
            self._json("POST", "/free", {"unload_models": True, "free_memory": True})
        except ErrorComfy:
            pass

    def subir(self, datos: bytes, nombre: str, subcarpeta: str = "imagenes-lucian", mime: str = "image/png") -> str:
        """Sube una imagen a la carpeta de entrada de ComfyUI y devuelve cómo citarla en un LoadImage.
        El nombre debería llevar una huella del contenido: así nunca se usa una versión vieja."""
        clave = (subcarpeta, nombre)
        if clave in self._subidas:
            return self._subidas[clave]
        cuerpo, tipo = _multipart({"subfolder": subcarpeta, "type": "input", "overwrite": "true"},
                                  ("image", nombre, datos, mime))
        r = json.loads(self._http("POST", "/upload/image", cuerpo, tipo, tiempo_s=120).decode("utf-8"))
        cita = (f"{r['subfolder']}/" if r.get("subfolder") else "") + r["name"]
        self._subidas[clave] = cita.replace("\\", "/")
        return self._subidas[clave]

    def descargar(self, s: Salida) -> bytes:
        q = urllib.parse.urlencode({"filename": s.archivo, "subfolder": s.subcarpeta, "type": s.tipo})
        return self._http("GET", f"/view?{q}", tiempo_s=120)

    # -- flujos ------------------------------------------------------------
    def encolar(self, flujo: dict) -> str:
        r = self._json("POST", "/prompt", {"prompt": flujo, "client_id": ID_CLIENTE})
        if not r.get("prompt_id"):
            raise ErrorComfy(f"ComfyUI no acepta el flujo: {json.dumps(r.get('node_errors') or r.get('error') or r)[:1500]}")
        return r["prompt_id"]

    def esperar(self, prompt_id: str, tiempo_max_s: float | None = None) -> dict:
        limite = time.monotonic() + (tiempo_max_s or self.tiempo_max_s)
        while True:
            h = self._json("GET", f"/history/{prompt_id}")
            e = h.get(prompt_id)
            if e:
                st = e.get("status") or {}
                if st.get("status_str") == "error" or (st.get("completed") is False and st.get("status_str")):
                    msg = next((m[1] for m in st.get("messages", []) if m and m[0] == "execution_error"), {})
                    raise ErrorComfy(f"ComfyUI falló en el nodo {msg.get('node_type', '?')}: "
                                     f"{msg.get('exception_message', st.get('status_str'))}".strip())
                return e
            if time.monotonic() > limite:
                raise ErrorComfy(f"ComfyUI tarda demasiado (más de {int(tiempo_max_s or self.tiempo_max_s)} s).")
            self.dormir(self.sondeo_s)

    @staticmethod
    def _nodo_guardar(flujo: dict) -> str:
        """El nodo SaveImage del flujo: el 13 en FLUX, el 14 en Qwen (0.13.3: se buscaba siempre en el 13)."""
        return next((k for k, v in flujo.items() if v.get("class_type") == "SaveImage"), "13")

    @staticmethod
    def _imagenes(entrada: dict, nodo: str = "13") -> list[Salida]:
        ims = ((entrada.get("outputs") or {}).get(nodo) or {}).get("images") or []
        return [Salida(i["filename"], i.get("subfolder", ""), i.get("type", "output")) for i in ims]

    @staticmethod
    def _texto(entrada: dict, nodo: str = "4") -> str:
        t = ((entrada.get("outputs") or {}).get(nodo) or {}).get("text") or [""]
        return t[0] if isinstance(t, list) else str(t)

    def generar_varias(self, pedidos: list[dict]) -> list[Hecha]:
        """Encola todas y espera a todas (ComfyUI las hace seguidas, sin cambiar de modelo).
        Cada pedido: prompt, referencias, semilla, ancho, alto, prefijo (y pasos, y motor: «qwen» o FLUX)."""
        enviados = []
        for p in pedidos:
            flujo = flujo_de(p)
            enviados.append((p, self.encolar(flujo), time.monotonic(), self._nodo_guardar(flujo)))
        hechas = []
        for p, pid, t0, nodo in enviados:
            e = self.esperar(pid)
            ims = self._imagenes(e, nodo)
            if not ims:
                raise ErrorComfy("ComfyUI terminó sin guardar ninguna imagen.")
            hechas.append(Hecha(self.descargar(ims[0]), ims[0], pid, round(time.monotonic() - t0, 1), p["semilla"]))
        return hechas

    def tiene_pose(self) -> bool:
        """¿Está el nodo de DWPose (comfyui_controlnet_aux) en este ComfyUI?"""
        try:
            return "DWPreprocessor" in self._json("GET", "/object_info/DWPreprocessor", tiempo_s=20)
        except ErrorComfy:
            return False

    def poses_varias(self, imagenes: list[str], cajas: list[tuple | None]) -> list[str]:
        """Los puntos del cuerpo (JSON de OpenPose, coordenadas del recorte) de cada imagen."""
        pids = [self.encolar(flujo_pose(im, caja)) for im, caja in zip(imagenes, cajas)]
        res = []
        for pid in pids:
            e = self.esperar(pid)
            js = ((e.get("outputs") or {}).get("2") or {}).get("openpose_json") or []
            res.append(js[0] if js else "[]")
        return res

    def manos_varias(self, pedidos: list[dict]) -> list[Hecha]:
        """Pasada de manos: encola todos los recortes y espera a todos. Cada pedido: imagen, referencia, prompt,
        semilla, prefijo (y caja, lado_px, pasos, referencia_primero). Devuelve los recortes rehechos."""
        enviados = []
        for p in pedidos:
            flujo = flujo_mano(p["imagen"], p.get("caja"), p["referencia"], p["prompt"], p["semilla"], p["prefijo"],
                               p.get("lado_px", 768), p.get("pasos", 4), p.get("referencia_primero", False))
            enviados.append((p, self.encolar(flujo), time.monotonic(), self._nodo_guardar(flujo)))
        hechas = []
        for p, pid, t0, nodo in enviados:
            ims = self._imagenes(self.esperar(pid), nodo)
            if not ims:
                raise ErrorComfy("ComfyUI terminó la mano sin guardar ninguna imagen.")
            hechas.append(Hecha(self.descargar(ims[0]), ims[0], pid, round(time.monotonic() - t0, 1), p["semilla"]))
        return hechas

    def preguntar_varias(self, imagenes: list[str], preguntas: list[str], max_tokens: int = 500) -> list[str]:
        """Juez visual: una pregunta por imagen (citada como en LoadImage). Devuelve los textos."""
        pids = [self.encolar(flujo_juez(im, pr, max_tokens)) for im, pr in zip(imagenes, preguntas)]
        return [self._texto(self.esperar(pid)) for pid in pids]
