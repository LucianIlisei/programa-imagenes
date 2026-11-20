"""Abre la web con un Gemini FALSO, para probar cambios sin gastar dinero.

Uso (desde la carpeta del programa):
    .venv\\Scripts\\python herramientas\\demo_sin_gastar.py [carpeta-demo] [puerto] [--no-abrir]

- Copia a `carpeta-demo` (por defecto, %TEMP%\\21daysin-demo) los refs, los episodios y
  bloques-prompt.toml la primera vez, y trabaja SOLO sobre esa copia: nunca toca las imágenes
  ni el estado de verdad.
- Cada «generación» tarda ~1 s y devuelve una imagen de color plano con Gus pegado encima
  (el color sale del #RRGGBB que traiga el prompt). No llama a Google.
- «Por lotes» también es de mentira: el lote pasa 10 s en cola, 30 s «haciéndose» y luego
  termina (la web lo mira cada 10 s; el programa de verdad, cada 5 min).
- Abre http://127.0.0.1:<puerto> (8799 por defecto; el programa de verdad usa el 8765).
"""

from __future__ import annotations

import base64
import io
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from PIL import Image  # noqa: E402

from programa.config import Config  # noqa: E402
from programa.fondo import quitar_fondo  # noqa: E402
from programa.galeria import servir  # noqa: E402

abrir = "--no-abrir" not in sys.argv  # --no-abrir: no abre el navegador (para verla en otro)
argumentos = [a for a in sys.argv[1:] if a != "--no-abrir"]
destino = Path(argumentos[0]) if argumentos else Path(tempfile.gettempdir()) / "21daysin-demo"
puerto = int(argumentos[1]) if len(argumentos) > 1 else 8799
retraso = 1.0

if not destino.exists():
    destino.mkdir(parents=True)
    for nombre in ("refs", "episodios", "bloques-prompt.toml"):
        origen = RAIZ / nombre
        if origen.is_dir():
            shutil.copytree(origen, destino / nombre)
        elif origen.exists():
            shutil.copy(origen, destino / nombre)

# la imagen maestra de Gus: la de refs/ o, si no está (el creador la quitó el 20/11/2026), la de un episodio
maestra = next((p for c in [RAIZ / "refs", *sorted((RAIZ / "episodios").glob("ep*/refs"))]
                for p in c.glob("gus-master.*")), None)
recorte = None
if maestra:
    recorte = Image.open(quitar_fondo(maestra, Path(tempfile.mkdtemp()) / "gus.png")).convert("RGBA")


def imagen_falsa(texto: str, cuadrada: bool) -> bytes:
    m = re.search(r"#([0-9A-Fa-f]{6})", texto)
    color = "#" + (m.group(1) if m else random.choice(["D5E8C8", "B8C7D3", "1F2838"]))
    ancho, alto = (1024, 1024) if cuadrada else (1376, 768)
    im = Image.new("RGBA", (ancho, alto), color)
    if recorte is not None:
        g = recorte.copy()
        e = random.uniform(0.22, 0.3)
        g = g.resize((int(g.width * e), int(g.height * e)))
        im.alpha_composite(g, (random.randint(60, max(61, ancho - g.width - 60)), alto - g.height - 30))
    b = io.BytesIO()
    im.convert("RGB").save(b, "PNG")
    return b.getvalue()


class ClienteFalso:
    """Imita client.interactions.create (y los lotes): devuelve imágenes inventadas y un uso de tokens realista."""

    def __init__(self):
        self.interactions = self
        self.n = 0
        self.archivos: dict[str, bytes] = {}
        self.lotes: dict[str, dict] = {}

    def create(self, **kw):
        self.n += 1
        time.sleep(retraso * random.uniform(0.7, 1.3))
        partes = kw["input"] if isinstance(kw["input"], list) else [{"type": "text", "text": kw["input"]}]
        datos = imagen_falsa(partes[-1].get("text", ""), (kw.get("response_format") or {}).get("aspect_ratio") == "1:1")
        uso = {"total_input_tokens": 3743, "total_output_tokens": 1606, "total_thought_tokens": 1811,
               "output_tokens_by_modality": [{"modality": "image", "tokens": 1120}]}
        return SimpleNamespace(
            id=f"falsa-{self.n}",
            output_image=SimpleNamespace(data=base64.b64encode(datos).decode(), mime_type="image/png"),
            output_text="", usage=uso,
        )

    # -- lotes (Files API y Batch API de mentira) ----------------------------------
    def subir_archivo(self, datos, mime, nombre):
        time.sleep(0.2)
        clave = f"files/demo{len(self.archivos) + 1}"
        self.archivos[clave] = datos
        return {"name": clave, "uri": f"https://demo/{clave}", "mimeType": mime, "state": "ACTIVE"}

    def archivo(self, nombre):
        return {"name": nombre, "uri": f"https://demo/{nombre}", "state": "ACTIVE"}

    def contar_tokens(self, modelo, peticion):
        return {"totalTokens": 3743}

    def crear_lote(self, modelo, archivo, nombre):
        clave = f"batches/demo{len(self.lotes) + 1}"
        lineas = [json.loads(x) for x in self.archivos[archivo].decode("utf-8").splitlines() if x.strip()]
        self.lotes[clave] = {"creado": time.monotonic(), "lineas": lineas, "nombre": nombre, "cancelado": False}
        return {"name": clave, "metadata": {"displayName": nombre, "state": "BATCH_STATE_PENDING"}}

    def leer_lote(self, nombre):
        lote = self.lotes[nombre]
        t = time.monotonic() - lote["creado"]
        total = len(lote["lineas"])
        hechas = 0 if t < 10 else total if t >= 40 else int(total * (t - 10) / 30)
        estado = "CANCELLED" if lote["cancelado"] else "PENDING" if t < 10 else "RUNNING" if t < 40 else "SUCCEEDED"
        datos = {"name": nombre, "metadata": {"displayName": lote["nombre"], "state": f"BATCH_STATE_{estado}",
                                              "batchStats": {"requestCount": str(total), "successfulRequestCount": str(hechas),
                                                             "pendingRequestCount": str(total - hechas)}}}
        if estado in ("SUCCEEDED", "CANCELLED"):
            lote["hechas"] = lote.get("hechas", hechas)
            datos["metadata"]["output"] = {"responsesFile": f"files/resultados-{nombre.rsplit('/', 1)[-1]}"}
        return datos

    def listar_lotes(self):
        return {"operations": [{"name": k, "metadata": {"displayName": v["nombre"]}} for k, v in self.lotes.items()]}

    def cancelar_lote(self, nombre):
        self.lotes[nombre]["cancelado"] = True
        return {}

    def descargar(self, nombre, destino):
        lote = self.lotes["batches/" + nombre.rsplit("resultados-", 1)[-1]]
        with open(destino, "w", encoding="utf-8") as f:
            for i, linea in enumerate(lote["lineas"][: lote.get("hechas", len(lote["lineas"]))]):
                peticion = linea["request"]
                texto = peticion["contents"][0]["parts"][-1]["text"]
                cuadrada = peticion["generationConfig"]["imageConfig"]["aspectRatio"] == "1:1"
                if i == 1:  # una con error, para ver cómo queda
                    f.write(json.dumps({"key": linea["key"], "error": {"code": 400, "message": "Demo: esta falla a propósito."}}) + "\n")
                    continue
                f.write(json.dumps({"key": linea["key"], "response": {
                    "candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png",
                                                                          "data": base64.b64encode(imagen_falsa(texto, cuadrada)).decode()}}]}}],
                    "usageMetadata": {"promptTokenCount": 3743, "candidatesTokenCount": 1700, "thoughtsTokenCount": 1811,
                                      "candidatesTokensDetails": [{"modality": "IMAGE", "tokenCount": 1680}]}}}) + "\n")
        return destino


os.environ["GEMINI_API_KEY"] = "AIzaFALSA-DE-PRUEBA-0000"  # solo para que la web no pida clave
cfg = Config(raiz=destino, paralelo=4)
servidor, url, app = servir(cfg, puerto=puerto, abrir=abrir, cliente=ClienteFalso(), vigilar_cada_s=10,
                            aviso=lambda *a: None, dormir=lambda s: None)
print(f"Demo SIN GASTAR en {url} (datos en {destino}). Ctrl+C para cerrar.", flush=True)
servidor.serve_forever()
