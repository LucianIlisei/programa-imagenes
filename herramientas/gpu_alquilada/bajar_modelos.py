"""Descarga en la gráfica alquilada (RunPod, Vast.ai…) los modelos que usa Imágenes-Lucian con ComfyUI (0.13.1):
Qwen-Image-Edit-2511 (con su acelerador), el juez (Qwen3-VL 4B) y, para comparar, FLUX.2 klein 4B. Todos de
Hugging Face (Comfy-Org y lightx2v, Apache 2.0), con la huella sha256 comprobada. Si se corta, al volver a lanzarlo
sigue por donde iba; lo que ya está bien no se vuelve a bajar.

Se ejecuta EN EL SERVIDOR (lo copia y lo lanza gpu-alquilada.bat), con el python3 que trae la plantilla de ComfyUI:
    python3 bajar_modelos.py [carpeta de modelos de ComfyUI] [--con-juez] [--con-flux]
Desde la 0.15.6 baja solo Qwen (unos 32 GB): el juez visual está apagado y FLUX se usa en el portátil.
Sin carpeta, busca la de ComfyUI en los sitios de siempre (/workspace/ComfyUI/models…). Solo la biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import sys
import time
import urllib.request
from pathlib import Path

HF = "https://huggingface.co"
QWEN = [  # (carpeta, nombre, url, sha256, GB)
    ("diffusion_models", "qwen_image_edit_2511_fp8mixed.safetensors",
     f"{HF}/Comfy-Org/Qwen-Image-Edit_ComfyUI/resolve/main/split_files/diffusion_models/qwen_image_edit_2511_fp8mixed.safetensors",
     "c9fdc158e46d3b61ef75f21ae866ca2fe808bf4a53643120d1c1e87c19280a4e", 20.5),
    ("text_encoders", "qwen_2.5_vl_7b_fp8_scaled.safetensors",
     f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors",
     "cb5636d852a0ea6a9075ab1bef496c0db7aef13c02350571e388aea959c5c0b4", 9.4),
    ("vae", "qwen_image_vae.safetensors",
     f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors",
     "a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f", 0.25),
    ("loras", "Qwen-Image-Edit-2511-Lightning-8steps-V1.0-bf16.safetensors",
     f"{HF}/lightx2v/Qwen-Image-Edit-2511-Lightning/resolve/main/Qwen-Image-Edit-2511-Lightning-8steps-V1.0-bf16.safetensors",
     "a9e81a58a78f260f67b337a6f615e8fa4cd3bc79847c77b7d61a581b789b1ba8", 0.85),
    ("loras", "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",  # el modo rápido (0.13.5)
     f"{HF}/lightx2v/Qwen-Image-Edit-2511-Lightning/resolve/main/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
     "22226e8d05d354bb356627d428809f5afd7819399b077238a2b70a82883a904f", 0.85),
]
JUEZ = [
    ("text_encoders", "qwen3vl_4b_fp8_scaled.safetensors",
     f"{HF}/Comfy-Org/Qwen3-VL/resolve/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors",
     "54bd5144df0bbc25dd6ccadfcb826b521445a1b06ae5a42570bdd2974ca87094", 5.24),
]
FLUX = [
    ("diffusion_models", "flux-2-klein-4b.safetensors",
     f"{HF}/Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/diffusion_models/flux-2-klein-4b.safetensors",
     "ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343", 7.75),
    ("text_encoders", "qwen_3_4b.safetensors",
     f"{HF}/Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors",
     "6c671498573ac2f7a5501502ccce8d2b08ea6ca2f661c458e708f36b36edfc5a", 8.04),
    ("vae", "flux2-vae.safetensors",
     f"{HF}/Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/vae/flux2-vae.safetensors",
     "868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3", 0.34),
]
SITIOS = ["/workspace/ComfyUI/models", "/workspace/runpod-slim/ComfyUI/models", "/ComfyUI/models",
          "/opt/ComfyUI/models", "~/ComfyUI/models", "/root/ComfyUI/models", "/workspace/comfyui/models"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for trozo in iter(lambda: f.read(16 * 1024 * 1024), b""):
            h.update(trozo)
    return h.hexdigest()


def bajar(base: Path, carpeta: str, nombre: str, url: str, sha: str, gb: float) -> bool:
    destino = base / carpeta / nombre
    if destino.exists():
        if huella(destino) == sha:
            print(f"  {nombre}: ya estaba, bien", flush=True)
            return True
        print(f"  {nombre}: ya estaba pero con otra huella; lo dejo y bajo el bueno aparte", flush=True)
        destino = destino.with_name(destino.stem + "_imagenes-lucian" + destino.suffix)
    destino.parent.mkdir(parents=True, exist_ok=True)
    parte = destino.with_name(destino.name + ".part")
    for intento in range(1, 6):
        hecho = parte.stat().st_size if parte.exists() else 0
        cab = dict(UA, **({"Range": f"bytes={hecho}-"} if hecho else {}))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=60) as r:
                if hecho and r.status != 206:
                    hecho = 0
                    parte.unlink()
                total = hecho + int(r.headers.get("Content-Length") or 0)
                t0, ultimo, al_empezar = time.monotonic(), -1, hecho  # la velocidad, sin lo que ya estaba bajado
                with parte.open("ab") as f:
                    while True:
                        trozo = r.read(8 * 1024 * 1024)
                        if not trozo:
                            break
                        f.write(trozo)
                        hecho += len(trozo)
                        pct = int(hecho * 100 / total) if total else 0
                        if pct // 5 != ultimo:
                            ultimo = pct // 5
                            pasado = time.monotonic() - t0
                            vel = (hecho - al_empezar) / max(1.0, pasado) / 1e6
                            falta = (total - hecho) / 1e6 / vel / 60 if vel > 0 else 0
                            print(f"  {nombre}: {pct} % de {gb} GB ({vel:.0f} MB/s, faltan unos {falta:.0f} min)",
                                  flush=True)
            break
        except Exception as exc:  # noqa: BLE001
            print(f"  {nombre}: corte ({type(exc).__name__}: {exc}); vuelvo a intentarlo", flush=True)
            time.sleep(5)
    else:
        print(f"  {nombre}: NO SE HA PODIDO DESCARGAR", flush=True)
        return False
    if huella(parte) != sha:
        print(f"  {nombre}: HUELLA DISTINTA: se queda como .part y no se usa", flush=True)
        return False
    parte.rename(destino)
    print(f"  {nombre}: LISTO", flush=True)
    return True


def carpeta_de_modelos(argumento: str | None) -> Path | None:
    if argumento:
        return Path(argumento).expanduser()
    for s in SITIOS:
        p = Path(s).expanduser()
        if p.is_dir():
            return p
    return None


def main(argv: list[str]) -> int:
    con_juez, con_flux = "--con-juez" in argv, "--con-flux" in argv  # 0.15.6: por defecto, solo Qwen
    args = [a for a in argv if not a.startswith("--")]
    base = carpeta_de_modelos(args[0] if args else None)
    if base is None:
        print("No encuentro la carpeta de modelos de ComfyUI. Pásamela: python3 bajar_modelos.py /ruta/ComfyUI/models")
        return 1
    lista = QWEN + (JUEZ if con_juez else []) + (FLUX if con_flux else [])
    print(f"Modelos en {base}: {len(lista)} archivos, {sum(a[4] for a in lista):.0f} GB como mucho", flush=True)
    bien = all([bajar(base, *a) for a in lista])
    print("TODO LISTO" if bien else "FALTA ALGO: mira lo de arriba y vuelve a lanzarlo (sigue por donde iba)", flush=True)
    return 0 if bien else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
