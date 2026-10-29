"""Abre la web con un Gemini FALSO, para probar cambios sin gastar dinero.

Uso (desde la carpeta del programa):
    .venv\\Scripts\\python herramientas\\demo_sin_gastar.py [carpeta-demo] [puerto]

- Copia a `carpeta-demo` (por defecto, %TEMP%\\21daysin-demo) los refs, los episodios y
  bloques-prompt.toml la primera vez, y trabaja SOLO sobre esa copia: nunca toca las imágenes
  ni el estado de verdad.
- Cada «generación» tarda ~1 s y devuelve una imagen de color plano con Gus pegado encima
  (el color sale del #RRGGBB que traiga el prompt). No llama a Google.
- Abre http://127.0.0.1:<puerto> (8799 por defecto; el programa de verdad usa el 8765).
"""

from __future__ import annotations

import base64
import io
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

destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / "21daysin-demo"
puerto = int(sys.argv[2]) if len(sys.argv) > 2 else 8799
retraso = 1.0

if not destino.exists():
    destino.mkdir(parents=True)
    for nombre in ("refs", "episodios", "bloques-prompt.toml"):
        origen = RAIZ / nombre
        if origen.is_dir():
            shutil.copytree(origen, destino / nombre)
        elif origen.exists():
            shutil.copy(origen, destino / nombre)

maestra = next((p for p in (RAIZ / "refs").glob("gus-master.*")), None)
recorte = None
if maestra:
    recorte = Image.open(quitar_fondo(maestra, Path(tempfile.mkdtemp()) / "gus.png")).convert("RGBA")


class ClienteFalso:
    """Imita client.interactions.create: devuelve una imagen inventada y un uso de tokens realista."""

    def __init__(self):
        self.interactions = self
        self.n = 0

    def create(self, **kw):
        self.n += 1
        time.sleep(retraso * random.uniform(0.7, 1.3))
        partes = kw["input"] if isinstance(kw["input"], list) else [{"type": "text", "text": kw["input"]}]
        texto = partes[-1].get("text", "")
        m = re.search(r"#([0-9A-Fa-f]{6})", texto)
        color = "#" + (m.group(1) if m else random.choice(["D5E8C8", "B8C7D3", "1F2838"]))
        cuadrada = (kw.get("response_format") or {}).get("aspect_ratio") == "1:1"
        ancho, alto = (1024, 1024) if cuadrada else (1376, 768)
        im = Image.new("RGBA", (ancho, alto), color)
        if recorte is not None:
            g = recorte.copy()
            e = random.uniform(0.22, 0.3)
            g = g.resize((int(g.width * e), int(g.height * e)))
            im.alpha_composite(g, (random.randint(60, max(61, ancho - g.width - 60)), alto - g.height - 30))
        b = io.BytesIO()
        im.convert("RGB").save(b, "PNG")
        uso = {"total_input_tokens": 3743, "total_output_tokens": 1606, "total_thought_tokens": 1811,
               "output_tokens_by_modality": [{"modality": "image", "tokens": 1120}]}
        return SimpleNamespace(
            id=f"falsa-{self.n}",
            output_image=SimpleNamespace(data=base64.b64encode(b.getvalue()).decode(), mime_type="image/png"),
            output_text="", usage=uso,
        )


os.environ["GEMINI_API_KEY"] = "AIzaFALSA-DE-PRUEBA-0000"  # solo para que la web no pida clave
cfg = Config(raiz=destino, paralelo=4)
servidor, url, app = servir(cfg, puerto=puerto, abrir=True, cliente=ClienteFalso(),
                            aviso=lambda *a: None, dormir=lambda s: None)
print(f"Demo SIN GASTAR en {url} (datos en {destino}). Ctrl+C para cerrar.", flush=True)
servidor.serve_forever()
