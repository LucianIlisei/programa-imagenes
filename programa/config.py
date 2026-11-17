"""Ajustes del programa: config.toml y la clave de API del archivo .env."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

from .archivos import existe

RAIZ = Path(__file__).resolve().parent.parent

TAMANOS_VALIDOS = ("1K", "2K", "4K")
RAZONAMIENTO_VALIDO = ("", "minimal", "low", "medium", "high")
MODELOS_CONOCIDOS = ("gemini-nano-banana-2.1", "gemini-3-pro-image", "gemini-3.1-flash-lite-image", "gemini-3.1-flash-image")


@dataclass
class Config:
    raiz: Path = RAIZ
    modelo: str = "gemini-nano-banana-2.1"
    tamano: str = "2K"
    formato: str = "16:9"
    mime: str = "image/jpeg"  # la API rechazó image/png (21/10/2026)
    paralelo: int = 2
    razonamiento: str = ""
    adjuntar_hoja_de_vistas: bool = True
    max_referencias_estilo: int = 2
    tiempo_max_s: int = 300
    reintentos: int = 5
    puerto: int = 8765
    moneda: str = "EUR"  # «EUR» (con el cambio del BCE) o «USD»
    comfy_url: str = "http://127.0.0.1:8188"  # ComfyUI, para los canales de ejercicios (0.10)
    rutas: dict = field(default_factory=dict)

    # --- rutas resueltas -------------------------------------------------
    def ruta(self, clave: str, defecto: str) -> Path:
        valor = self.rutas.get(clave, defecto)
        p = Path(valor)
        return p if p.is_absolute() else self.raiz / p

    def ruta_imagen(self, clave: str, defecto: str) -> Path:
        """Como ruta(), pero si no existe vale el mismo nombre con otra extensión
        (por ejemplo, gus-master.png en lugar de gus-master.jpg)."""
        p = self.ruta(clave, defecto)
        if existe(p):
            return p
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            otra = p.with_suffix(ext)
            if existe(otra):
                return otra
        return p

    @property
    def gus_maestra(self) -> Path:
        return self.ruta_imagen("gus_maestra", "refs/gus-master.jpg")

    @property
    def gus_hoja(self) -> Path:
        return self.ruta_imagen("gus_hoja", "refs/gus-turnaround.jpg")

    @property
    def fernando(self) -> Path:
        return self.ruta_imagen("fernando", "refs/fernando.png")

    @property
    def carpeta_estilo(self) -> Path:
        return self.ruta("estilo", "refs/estilo")

    @property
    def carpeta_elementos(self) -> Path:
        """Referencias de los elementos fijos del canal (mochila, salón…)."""
        return self.ruta("elementos", "refs/elementos")

    def imagen_elemento(self, id_: str) -> Path | None:
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p = self.carpeta_elementos / f"{id_}{ext}"
            if existe(p):
                return p
        return None

    @property
    def carpeta_episodios(self) -> Path:
        return self.ruta("episodios", "episodios")

    @property
    def carpeta_pruebas(self) -> Path:
        return self.ruta("pruebas", "pruebas")

    @property
    def carpeta_estudio(self) -> Path:
        return self.ruta("estudio", "estudio")

    @property
    def ruta_bloques(self) -> Path:
        return self.ruta("bloques", "bloques-prompt.toml")

    @property
    def ruta_env(self) -> Path:
        return self.raiz / ".env"

    def para_episodio(self, carpeta: Path) -> "Config":
        """Los ajustes de un episodio: su estilo (refs/ y bloques-prompt.toml) y su Laboratorio
        están dentro de su carpeta. El resto (modelo, resolución, clave…) es el de Ajustes."""
        refs = carpeta / "refs"
        rutas = dict(
            self.rutas, gus_maestra=str(refs / "gus-master.jpg"), gus_hoja=str(refs / "gus-turnaround.jpg"),
            fernando=str(refs / "fernando.png"), estilo=str(refs / "estilo"), elementos=str(refs / "elementos"),
            bloques=str(carpeta / "bloques-prompt.toml"), pruebas=str(carpeta / "laboratorio"),
        )
        return replace(self, rutas=rutas)

    def formato_respuesta(self, tamano: str | None = None, formato: str | None = None) -> dict:
        return {
            "type": "image",
            "mime_type": self.mime,
            "aspect_ratio": formato or self.formato,
            "image_size": tamano or self.tamano,
        }

    def validar(self) -> list[str]:
        errores = []
        if self.tamano not in TAMANOS_VALIDOS:
            errores.append(f'Resolución «{self.tamano}» no válida: usa 1K, 2K o 4K (con K mayúscula).')
        if self.razonamiento not in RAZONAMIENTO_VALIDO:
            errores.append(f'Razonamiento «{self.razonamiento}» no válido.')
        if not isinstance(self.paralelo, int) or not 1 <= self.paralelo <= 6:
            errores.append("Imágenes a la vez: entre 1 y 6.")
        if not str(self.modelo).strip():
            errores.append("Falta el modelo.")
        if self.moneda not in ("EUR", "USD"):
            errores.append("Moneda no válida: EUR o USD.")
        if not str(self.comfy_url).startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
            errores.append("La dirección de ComfyUI tiene que ser de este ordenador (http://127.0.0.1:…).")
        return errores


def cargar_config(ruta: Path | None = None, raiz: Path | None = None) -> Config:
    raiz = raiz or RAIZ
    ruta = ruta or raiz / "config.toml"
    datos: dict = {}
    if ruta.exists():
        with open(ruta, "rb") as f:
            datos = tomllib.load(f)
    cfg = Config(raiz=raiz)
    for clave, valor in datos.items():
        if clave == "rutas" and isinstance(valor, dict):
            cfg.rutas = dict(valor)
        elif clave == "puerto_galeria":
            cfg.puerto = valor
        elif hasattr(cfg, clave) and clave != "raiz":
            setattr(cfg, clave, valor)
    return cfg


def _toml(valor) -> str:
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, int):
        return str(valor)
    return '"' + str(valor).replace("\\", "\\\\").replace('"', '\\"') + '"'


def guardar_config(cfg: Config) -> Path:
    """Reescribe config.toml con los valores actuales (lo usa la página Ajustes)."""
    lineas = [
        "# Ajustes de Imágenes-Lucian (el estilo de cada episodio va en su carpeta).",
        "# Se cambian desde la página Ajustes de la web (o aquí, con el Bloc de notas).",
        "",
        "# Modelo de Gemini (comprobado el 21/10/2026 en https://ai.google.dev/gemini-api/docs/image-generation).",
        '# Alternativas: "gemini-3-pro-image" (escenas complejas, más caro) y',
        '# "gemini-3.1-flash-lite-image" (más barato, solo 1K).',
        f"modelo = {_toml(cfg.modelo)}",
        "",
        '# Resolución: "1K", "2K" o "4K" (con K mayúscula). Formato y tipo de archivo.',
        f"tamano = {_toml(cfg.tamano)}",
        f"formato = {_toml(cfg.formato)}",
        f"mime = {_toml(cfg.mime)}",
        "",
        "# Imágenes que se piden a la vez (1-6).",
        f"paralelo = {cfg.paralelo}",
        "",
        '# Razonamiento del modelo: "" (por defecto), "minimal" (más rápido y barato) o "high".',
        f"razonamiento = {_toml(cfg.razonamiento)}",
        "",
        "# La hoja de vistas de Gus tiene marca de agua de Higgsfield. Si aparece algo",
        "# parecido a una marca de agua en las imágenes, pon false.",
        f"adjuntar_hoja_de_vistas = {_toml(cfg.adjuntar_hoja_de_vistas)}",
        "",
        "# Cuántas escenas de refs/estilo se adjuntan en objetos, fondos y escenas sin Gus.",
        f"max_referencias_estilo = {cfg.max_referencias_estilo}",
        "",
        "# Segundos máximos por petición, reintentos ante errores y puerto de la web.",
        f"tiempo_max_s = {cfg.tiempo_max_s}",
        f"reintentos = {cfg.reintentos}",
        f"puerto = {cfg.puerto}",
        "",
        '# Moneda de los precios en la web: "EUR" (cambio diario del BCE) o "USD".',
        f"moneda = {_toml(cfg.moneda)}",
        "",
        "# ComfyUI (canales de ejercicios, gratis): Comfy Desktop suele usar el 8188 o el 8000.",
        f"comfy_url = {_toml(cfg.comfy_url)}",
    ]
    if cfg.rutas:
        lineas += ["", "[rutas]"] + [f"{k} = {_toml(v)}" for k, v in cfg.rutas.items()]
    ruta = cfg.raiz / "config.toml"
    tmp = ruta.with_name("config.toml.tmp")
    tmp.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    os.replace(tmp, ruta)
    return ruta


def cargar_env(ruta: Path | None = None) -> None:
    """Lee KEY=VALOR de .env sin pisar variables que ya existan."""
    ruta = ruta or RAIZ / ".env"
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")
        if clave and valor and clave not in os.environ:
            os.environ[clave] = valor


def clave_actual() -> str:
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""


def guardar_clave(clave: str, ruta: Path | None = None) -> None:
    """Guarda la clave en .env (sustituye la anterior) y la activa ya."""
    clave = clave.strip().strip('"').strip("'")
    if not clave or any(c.isspace() for c in clave):
        raise ValueError("La clave no puede estar vacía ni tener espacios.")
    ruta = ruta or RAIZ / ".env"
    lineas = []
    if ruta.exists():
        lineas = [
            l for l in ruta.read_text(encoding="utf-8-sig").splitlines()
            if not l.strip().startswith(("GEMINI_API_KEY", "GOOGLE_API_KEY"))
        ]
    if not any(l.startswith("#") for l in lineas):
        lineas.insert(0, "# Clave de la API de Gemini. No la compartas ni la subas a ningún sitio.")
    lineas.append(f"GEMINI_API_KEY={clave}")
    tmp = ruta.with_name(".env.tmp")
    tmp.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    os.replace(tmp, ruta)
    os.environ["GEMINI_API_KEY"] = clave
    os.environ.pop("GOOGLE_API_KEY", None)


def clave_oculta(clave: str) -> str:
    if not clave:
        return ""
    return clave[:4] + "…" + clave[-4:] if len(clave) > 10 else "…" + clave[-2:]
