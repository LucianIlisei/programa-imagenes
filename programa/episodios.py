"""Episodios: una carpeta por episodio con su CSV, sus imágenes y su estado.

    episodios/
      ep01/
        escenas-ep01.csv      el CSV que descargas del proyecto (cualquier nombre .csv)
        episodio.json         canal y título
        bloques-prompt.toml   el estilo del episodio: sus bloques de prompt…
        refs/                 …y sus referencias (gus-master, gus-turnaround, fernando, estilo/, elementos/)
        laboratorio/          las pruebas del Laboratorio de este episodio
        imagenes/             E01-006_v1.png + E01-006_v1.json (y versiones nuevas)
        estado.json           qué versión está en uso y cuál está aprobada
        exportadas/           una imagen por plano + lista-montaje.csv
      biblioteca/
        biblioteca.csv
      .papelera/              los episodios borrados desde la web, enteros
"""

from __future__ import annotations

import re
import shutil
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .archivos import ahora, escribir_json, escribir_seguro, existe, leer_json, versiones_de
from .config import Config
from .escenas import MODO_PLANO_ESCALA, MODOS_BIBLIOTECA, ErrorCSV, Fila, leer_escenas
from .guion import ErrorGuion, Plano, avisos_del_guion, buscar_guion, es_archivo_de_guion, leer_guion, leer_guion_texto
from .prompts import ErrorBloques, cargar

_RE_NOMBRE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\- ]{0,40}$")
ARCHIVO_DATOS = "episodio.json"
ARCHIVO_BLOQUES = "bloques-prompt.toml"
ARCHIVO_ESTILO_EJERCICIOS = "estilo-ejercicios.toml"  # canales de ejercicios con ComfyUI (0.10)
CANAL_ANTIGUO = "21 Days In"  # el de los episodios de antes de la 0.7
# Hasta la 0.6, las referencias y los bloques eran comunes a toda la web. Cuando existe
# esta marca, ya se copiaron a cada episodio y no se vuelve a hacer.
MARCA_ESTILO = ".estilo-por-episodio"
CARPETA_PAPELERA = ".papelera"  # los episodios borrados, por si hay que recuperarlos
_cerrojos: dict[Path, threading.RLock] = {}
_cerrojo_global = threading.Lock()


def cerrojo_de(carpeta: Path) -> threading.RLock:
    with _cerrojo_global:
        return _cerrojos.setdefault(carpeta.resolve(), threading.RLock())


def nombre_valido(nombre: str) -> str:
    nombre = (nombre or "").strip()
    if not _RE_NOMBRE.match(nombre):
        raise ValueError(f"«{nombre}» no vale como nombre de episodio (usa letras, números y guiones, p. ej. ep02).")
    return nombre


def nombre_desde_archivo(nombre_archivo: str) -> str:
    """escenas-ep02.csv -> ep02"""
    stem = Path(nombre_archivo).stem
    m = re.search(r"ep\d+", stem, re.IGNORECASE)
    if m:
        return m.group(0).lower()
    return re.sub(r"^escenas[-_ ]*", "", stem, flags=re.IGNORECASE) or stem


# --------------------------------------------------------------------------
@dataclass
class Episodio:
    nombre: str
    carpeta: Path
    csv: Path
    filas: list[Fila]
    avisos: list[str]
    guion: list[Plano] = field(default_factory=list)  # opcional: todos los planos del guion, para leer la historia

    @property
    def imagenes(self) -> Path:
        return self.carpeta / "imagenes"

    @property
    def exportadas(self) -> Path:
        return self.carpeta / "exportadas"

    @property
    def ruta_estado(self) -> Path:
        return self.carpeta / "estado.json"

    @property
    def es_biblioteca(self) -> bool:
        return self.nombre.lower() == "biblioteca"

    @property
    def tiene_estilo(self) -> bool:
        return tiene_estilo(self.carpeta)

    @property
    def es_ejercicios(self) -> bool:
        """Canal de ejercicios: se genera con ComfyUI, gratis (0.10)."""
        return es_ejercicios(self.carpeta)

    @property
    def motor(self) -> str:
        return "comfyui" if self.es_ejercicios else "gemini"

    @property
    def datos(self) -> dict:
        """Canal y título del episodio (episodio.json)."""
        return leer_datos(self.carpeta)

    def guardar_datos(self, canal: str, titulo: str) -> dict:
        canal, titulo = " ".join((canal or "").split()), " ".join((titulo or "").split())
        if len(canal) > 60 or len(titulo) > 160:
            raise ValueError("El canal o el título son demasiado largos.")
        datos = dict(leer_datos(self.carpeta), canal=canal, titulo=titulo)
        escribir_json(self.carpeta / ARCHIVO_DATOS, datos)
        return datos

    @property
    def ids(self) -> set[str]:
        return {f.id for f in self.filas}

    def fila(self, id_: str) -> Fila:
        for f in self.filas:
            if f.id == id_.upper():
                return f
        raise KeyError(f"{id_} no está en {self.csv.name}")

    def dependencia(self, fila: Fila) -> str | None:
        dep = fila.depende_de
        return dep if dep and dep in self.ids else None

    def esperas(self, fila: Fila) -> list[str]:
        """Lo que hay que aprobar antes de generar esta escena: la escena de la que
        sale («same shot as …»), el entorno del episodio en el que pasa, su plano de
        escala y todos los elementos del episodio que cita."""
        salida = []
        dep = self.dependencia(fila)
        if dep:
            salida.append(dep)
        ids = self.ids
        for x in [fila.entorno, fila.plano_escala, *fila.elementos]:
            if x and x in ids and x not in salida:
                salida.append(x)
        return salida

    # -- estado -------------------------------------------------------------
    def leer_estado(self) -> dict:
        with cerrojo_de(self.carpeta):
            datos = leer_json(self.ruta_estado)
        datos.setdefault("escenas", {})
        return datos

    @contextmanager
    def cambiar_estado(self):
        with cerrojo_de(self.carpeta):
            datos = self.leer_estado()
            yield datos
            escribir_json(self.ruta_estado, datos)

    def versiones(self, id_: str) -> list[Path]:
        return versiones_de(self.imagenes, id_)

    def actual(self, id_: str, estado: dict | None = None) -> Path | None:
        """La versión en uso: la última creada, salvo que elijas otra del historial."""
        estado = estado if estado is not None else self.leer_estado()
        nombre = (estado["escenas"].get(id_) or {}).get("actual")
        if nombre and existe(self.imagenes / nombre):
            return self.imagenes / nombre
        versiones = self.versiones(id_)
        return versiones[-1] if versiones else None

    def aprobada(self, id_: str, estado: dict | None = None) -> Path | None:
        """La versión aprobada, solo si sigue siendo la que está en uso."""
        estado = estado if estado is not None else self.leer_estado()
        nombre = (estado["escenas"].get(id_) or {}).get("aprobada")
        actual = self.actual(id_, estado)
        if nombre and actual is not None and actual.name == nombre:
            return actual
        return None

    def usar(self, id_: str, nombre: str) -> None:
        with self.cambiar_estado() as estado:
            escena = estado["escenas"].setdefault(id_, {})
            escena["actual"] = nombre

    def aprobar(self, id_: str) -> Path:
        with self.cambiar_estado() as estado:
            actual = self.actual(id_, estado)
            if actual is None:
                raise ValueError(f"{id_} no tiene imagen que aprobar.")
            escena = estado["escenas"].setdefault(id_, {})
            escena.update(actual=actual.name, aprobada=actual.name, fecha_aprobada=ahora())
            escena.pop("redo", None)  # aprobada: sale de la redo list
            return actual

    def marcar_redo(self, id_: str) -> None:
        """La escena pasa a la redo list (la has editado, regenerado o sustituido) hasta que la apruebes."""
        with self.cambiar_estado() as estado:
            escena = estado["escenas"].setdefault(id_, {})
            escena["redo"] = ahora()

    def en_redo(self, id_: str, estado: dict | None = None) -> bool:
        estado = estado if estado is not None else self.leer_estado()
        return bool((estado["escenas"].get(id_) or {}).get("redo"))

    def desaprobar(self, id_: str) -> None:
        with self.cambiar_estado() as estado:
            escena = estado["escenas"].setdefault(id_, {})
            escena.pop("aprobada", None)
            escena.pop("fecha_aprobada", None)


# --------------------------------------------------------------------------
def leer_datos(carpeta: Path) -> dict:
    datos = leer_json(carpeta / ARCHIVO_DATOS)
    return {"canal": str(datos.get("canal") or ""), "titulo": str(datos.get("titulo") or ""),
            **{k: v for k, v in datos.items() if k not in ("canal", "titulo")}}


def tiene_estilo(carpeta: Path) -> bool:
    return (carpeta / ARCHIVO_BLOQUES).is_file() or (carpeta / ARCHIVO_ESTILO_EJERCICIOS).is_file()


def es_ejercicios(carpeta: Path) -> bool:
    return (carpeta / ARCHIVO_ESTILO_EJERCICIOS).is_file()


def _copiar_refs(origen: Path, destino: Path) -> None:
    """Copia una carpeta refs/ sin las versiones anteriores ni las miniaturas."""
    shutil.copytree(origen, destino, ignore=shutil.ignore_patterns("anteriores", ".miniaturas"), dirs_exist_ok=True)


def copiar_estilo(origen: Path, destino: Path) -> None:
    """Copia el estilo (bloques-prompt.toml y refs/) de la carpeta `origen` a la de un episodio
    que todavía no tiene. No sustituye nada."""
    if not tiene_estilo(origen):
        raise ValueError(f"{origen.name} no tiene estilo que copiar.")
    if tiene_estilo(destino) or (destino / "refs").exists():
        raise ValueError(f"{destino.name} ya tiene estilo: no lo sustituyo.")
    if (origen / "refs").is_dir():
        _copiar_refs(origen / "refs", destino / "refs")
    for archivo in (ARCHIVO_BLOQUES, ARCHIVO_ESTILO_EJERCICIOS):
        if (origen / archivo).is_file():
            shutil.copy2(origen / archivo, destino / archivo)


def migrar_estilo_por_episodio(cfg: Config) -> list[str]:
    """0.7: el estilo (refs/ y bloques-prompt.toml) pasa a ir dentro de cada episodio.
    Una sola vez: copia los comunes a los episodios que había (son de 21 Days In) y les pone
    ese canal. No borra ni sustituye nada: refs/ y bloques-prompt.toml se quedan donde estaban."""
    raiz = cfg.carpeta_episodios
    marca = raiz / MARCA_ESTILO
    if marca.exists() or not raiz.exists():
        return []
    bloques, refs = cfg.raiz / ARCHIVO_BLOQUES, cfg.raiz / "refs"
    hechos = []
    for carpeta in sorted(p for p in raiz.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if buscar_csv(carpeta)[0] is None:
            continue
        if not (carpeta / ARCHIVO_DATOS).exists():
            escribir_json(carpeta / ARCHIVO_DATOS, {"canal": CANAL_ANTIGUO, "titulo": ""})
        if tiene_estilo(carpeta) or not bloques.is_file():
            continue
        if refs.is_dir() and not (carpeta / "refs").exists():
            _copiar_refs(refs, carpeta / "refs")
        shutil.copy2(bloques, carpeta / ARCHIVO_BLOQUES)
        hechos.append(f"estilo de {CANAL_ANTIGUO} (refs y bloques) copiado a episodios/{carpeta.name}/")
    marca.write_text("El estilo ya se copió a cada episodio (versión 0.7). No borres este archivo.\n", encoding="utf-8")
    return hechos


def mover_a_papelera(cfg: Config, nombre: str) -> Path:
    """Borrar un episodio: su carpeta entera pasa a episodios/.papelera/<nombre>-<fecha>/.
    No se pierde nada y se puede recuperar a mano; la web ya no lo ve (ignora las carpetas con punto)."""
    nombre = nombre_valido(nombre)
    carpeta = cfg.carpeta_episodios / nombre
    if not carpeta.is_dir():
        raise FileNotFoundError(f"No existe la carpeta del episodio: {carpeta}")
    destino = cfg.carpeta_episodios / CARPETA_PAPELERA / f"{nombre}-{datetime.now():%Y%m%d-%H%M%S}"
    with cerrojo_de(carpeta):
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            carpeta.rename(destino)
        except OSError as exc:
            raise ValueError(f"Windows no deja mover la carpeta de {nombre}: cierra lo que tengas abierto de ella "
                             f"(una imagen, el Explorador…) y vuelve a probar. Detalle: {exc}") from exc
    return destino


def buscar_csv(carpeta: Path) -> tuple[Path | None, list[str]]:
    csvs = sorted(p for p in carpeta.glob("*.csv") if p.is_file() and not p.name.startswith("~$") and not es_archivo_de_guion(p))
    if not csvs:
        return None, []
    if len(csvs) == 1:
        return csvs[0], []
    preferidos = [p for p in csvs if p.name.lower().startswith(("escenas", "biblioteca"))]
    elegido = (preferidos or csvs)[0]
    return elegido, [f"Hay {len(csvs)} archivos .csv en la carpeta; uso {elegido.name}."]


def _con_planos_de_escala(filas: list[Fila], carpeta: Path) -> list[Fila]:
    """Si los bloques del episodio traen PLANO DE ESCALA, cada entorno del CSV en el que sale Gus
    lleva su plano de escala detrás (E01-L03 → E01-L03-E) y sus escenas con Gus lo citan. Los
    episodios con bloques anteriores siguen igual. El salón y los demás entornos fijos no lo llevan."""
    try:
        b = cargar(carpeta / ARCHIVO_BLOQUES) if (carpeta / ARCHIVO_BLOQUES).is_file() else None
    except ErrorBloques:
        return filas  # el error ya lo enseña la página del episodio
    if b is None or "plano_escala" not in b.bloques:
        return filas
    entornos = {f.id for f in filas if f.es_entorno}
    ids = {f.id for f in filas}
    usados = set()
    for f in filas:
        sale_de_otra = f.depende_de in ids  # «same shot as…»: edita esa imagen, no necesita el plano
        if f.modo == "escena" and f.entorno in entornos and not sale_de_otra and b.sale("gus", f.escena_en):
            f.plano_escala = f"{f.entorno}-E"
            usados.add(f.entorno)
    salida = []
    for f in filas:
        salida.append(f)
        if f.id in usados:
            salida.append(Fila(id=f"{f.id}-E", seccion=f.seccion, modo=MODO_PLANO_ESCALA, fondo_hex=f.fondo_hex, seg="",
                               escena_en=f.escena_en, en_edicion=f"Plano de escala: {f.en_edicion or f.id}", entorno=f.id))
    return salida


def abrir_episodio(cfg: Config, nombre: str) -> Episodio:
    nombre = nombre_valido(nombre)
    carpeta = cfg.carpeta_episodios / nombre
    if not carpeta.is_dir():
        raise FileNotFoundError(f"No existe la carpeta del episodio: {carpeta}")
    csv, avisos = buscar_csv(carpeta)
    if csv is None:
        raise ErrorCSV(f"La carpeta {nombre} no tiene ningún archivo .csv de escenas.")
    filas, avisos_csv = leer_escenas(csv, modos_extra=MODOS_BIBLIOTECA)
    guion: list[Plano] = []
    ruta_guion = buscar_guion(carpeta)
    if ruta_guion is not None:
        try:
            guion = leer_guion(ruta_guion)
            ilustraciones = [f.id for f in filas if f.es_generable and not f.es_referencia or f.repite or f.modo == "solo_texto"]
            avisos_csv = avisos_csv + avisos_del_guion(guion, ilustraciones)
        except ErrorGuion as exc:  # un guion roto no impide trabajar con las escenas
            avisos_csv = avisos_csv + [f"guion: {exc}"]
    return Episodio(nombre=nombre, carpeta=carpeta, csv=csv, filas=_con_planos_de_escala(filas, carpeta),
                    avisos=avisos + avisos_csv, guion=guion)


def _orden(nombre: str):
    m = re.match(r"ep(\d+)$", nombre, re.IGNORECASE)
    if m:
        return (0, int(m.group(1)), nombre)
    if nombre.lower() == "biblioteca":
        return (2, 0, nombre)
    return (1, 0, nombre.lower())


def listar_episodios(cfg: Config) -> list[dict]:
    raiz = cfg.carpeta_episodios
    if not raiz.exists():
        return []
    salida = []
    for carpeta in sorted((p for p in raiz.iterdir() if p.is_dir() and not p.name.startswith(".")), key=lambda p: _orden(p.name)):
        info = {"nombre": carpeta.name, "carpeta": str(carpeta), "csv": None, "error": None}
        try:
            nombre_valido(carpeta.name)
            csv, _ = buscar_csv(carpeta)
            if csv is None:
                info["error"] = "No hay ningún archivo .csv dentro."
            else:
                info["csv"] = csv.name
        except ValueError as exc:
            info["error"] = str(exc)
        salida.append(info)
    return salida


def crear_episodio(cfg: Config, nombre: str, nombre_archivo: str, texto: str) -> Episodio:
    """Crea episodios/<nombre>/ con el CSV subido desde la web. Si el archivo es el guion
    (guion-epNN.csv), lo guarda en un episodio que ya existe."""
    nombre = nombre_valido(nombre)
    carpeta = cfg.carpeta_episodios / nombre
    nombre_archivo = Path(nombre_archivo or f"escenas-{nombre}.csv").name
    if not nombre_archivo.lower().endswith(".csv"):
        raise ValueError("El archivo tiene que ser un .csv.")
    if es_archivo_de_guion(Path(nombre_archivo)):
        if not carpeta.is_dir():
            raise ValueError(f"Primero añade el CSV de escenas de {nombre}; después, su guion.")
        try:
            leer_guion_texto(texto, nombre_archivo)
        except ErrorGuion as exc:
            raise ValueError(str(exc))
        for viejo in carpeta.glob("*.csv"):
            if es_archivo_de_guion(viejo) and viejo.name != nombre_archivo:
                viejo.unlink()
        escribir_seguro(carpeta / nombre_archivo, texto.encode("utf-8"))
        return abrir_episodio(cfg, nombre)
    existente, _ = buscar_csv(carpeta) if carpeta.exists() else (None, [])
    if existente is not None and existente.name != nombre_archivo:
        raise ValueError(f"La carpeta {nombre} ya tiene otro CSV ({existente.name}).")
    datos = texto.encode("utf-8")
    prueba = cfg.carpeta_episodios / f".subida-{nombre}.csv"
    escribir_seguro(prueba, datos)
    try:
        leer_escenas(prueba, modos_extra=MODOS_BIBLIOTECA)  # comprueba el contrato antes de guardarlo
    finally:
        prueba.unlink(missing_ok=True)
    escribir_seguro(carpeta / nombre_archivo, datos)
    return abrir_episodio(cfg, nombre)


def migrar_v01(cfg: Config) -> list[str]:
    """Ordena lo que dejó la versión 0.1 (CSV sueltos en episodios/ y biblioteca/)."""
    hechos = []
    raiz = cfg.carpeta_episodios
    raiz.mkdir(parents=True, exist_ok=True)
    sueltos = list(raiz.glob("*.csv"))
    antigua = cfg.raiz / "biblioteca" / "biblioteca.csv"
    if antigua.exists():
        sueltos.append(antigua)
    for csv in sueltos:
        nombre = "biblioteca" if csv.name.lower() == "biblioteca.csv" else nombre_desde_archivo(csv.name)
        try:
            nombre_valido(nombre)
        except ValueError:
            continue
        destino = raiz / nombre / csv.name
        if destino.exists():
            if destino.read_bytes() == csv.read_bytes():
                csv.unlink()
                hechos.append(f"{csv.name}: ya estaba en {nombre}/, quito la copia suelta")
            continue
        existente, _ = buscar_csv(destino.parent) if destino.parent.exists() else (None, [])
        if existente is not None:
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(csv), str(destino))
        hechos.append(f"{csv.name} -> episodios/{nombre}/")
    vieja = cfg.raiz / "biblioteca"
    if vieja.is_dir() and not any(vieja.iterdir()):
        vieja.rmdir()
    return hechos


def migrar_errores_estudio(cfg: Config) -> list[str]:
    """Hasta la v0.4.1, los errores del Estudio se guardaban en episodios/estudio/errores.log
    y en la lista de episodios salía uno falso llamado «estudio». Los pasa a estudio/."""
    vieja = cfg.carpeta_episodios / "estudio"
    if not vieja.is_dir() or any(vieja.glob("*.csv")):
        return []
    log = vieja / "errores.log"
    if log.exists():
        destino = cfg.carpeta_estudio / "errores.log"
        destino.parent.mkdir(parents=True, exist_ok=True)
        with open(destino, "a", encoding="utf-8") as f:
            f.write(log.read_text(encoding="utf-8"))
        log.unlink()
    try:
        vieja.rmdir()
    except OSError:
        return [f"episodios/estudio/ no está vacía: no la borro (los errores del Estudio ya van a {cfg.carpeta_estudio.name}/)"]
    return ["errores del Estudio: de episodios/estudio/ a estudio/errores.log"]
