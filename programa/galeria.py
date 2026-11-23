"""La aplicación web (http://127.0.0.1:8765): todo el programa se usa desde aquí."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import VERSION
from .archivos import (
    EXTENSIONES_IMAGEN, analizar_nombre, con_foto, escribir_json, leer_json, registrar_error, registro_de, siguiente_variante, sin_fondo_de,
)
from .config import (
    MODELOS_CONOCIDOS,
    TAMANOS_VALIDOS,
    Config,
    cargar_config,
    clave_actual,
    clave_oculta,
    guardar_clave,
    guardar_config,
)
from .episodios import (
    Episodio, abrir_episodio, copiar_estilo, crear_episodio, leer_datos, listar_episodios, migrar_errores_estudio,
    migrar_estilo_por_episodio, migrar_v01, mover_a_papelera, nombre_valido, tiene_estilo,
)
from .escenas import ErrorCSV
from .exportar import FaltanAprobaciones, exportar, faltan_por_aprobar
from .gemini import ErrorAPI, ErrorFatal, crear_cliente
from .generar import (
    FORMATO_POR_MODO,
    bloques_de,
    contexto_lab,
    corregir_escena,
    estados_de,
    generar_escena,
    generar_prueba,
    subir_escena,
    montar_lab,
    plan,
    por_generar,
    preparar_escena,
)
from . import gasto, moneda, por_lotes
from .precios import DESCUENTO_LOTES, FECHA_PRECIOS, POR_IMAGEN, precio_imagen
from .prompts import ErrorBloques, comprobar_guia
from .trabajos import Gestor
from . import canal_ejercicios
from .comfy import ClienteComfy, ComfyCerrado, ErrorComfy

PLANTILLA = Path(__file__).resolve().parent / "plantillas" / "galeria.html"
# WinError 10053/10054 y sus parecidos: el navegador cerró la conexión antes de recibir la respuesta.
CORTES_DEL_NAVEGADOR = (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)
TIPOS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
IDENTIDAD = "21daysin-imagenes"
CABECERA = "X-21DaysIn"  # la web la manda en cada POST: otras páginas no pueden (CORS)


def _huella_del_codigo() -> str:
    import hashlib

    raiz = Path(__file__).resolve().parent
    h = hashlib.sha1(VERSION.encode())
    for f in sorted(list(raiz.glob("*.py")) + [raiz.parent / "imagenes.py"]):
        try:
            h.update(f.name.encode() + f.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:12]


HUELLA = _huella_del_codigo()
# «Generar una imagen de prueba» (Ajustes) se hace en el Estudio: no depende del estilo de ningún episodio.
PRUEBA_CLAVE = "A small green fern in a terracotta pot, simple flat illustration with thick black outlines, plain light background."
# Grupos de imágenes de un episodio («refs:ep01»…): de dónde salen en su carpeta.
GRUPOS_DE_EPISODIO = ("lab", "refs", "estilo", "elementos", "cand")  # cand: candidatas del juez (0.10)
# «Copiar el estilo de» esto: el de la carpeta del programa (la copia al día de la Guía visual).
ESTILO_BASE = "__base__"
PREFIJO_ESTILO_CANAL = "estilo:"  # «estilo:blue-gains» = estilos/blue-gains/ (canales de ejercicios, 0.10)


def grupo_lab(nombre: str) -> str:
    """Grupo de trabajos (y de imágenes) del Laboratorio de un episodio."""
    return f"lab:{nombre_valido(nombre)}"


def _redondear(v: float | None) -> float | None:
    return None if v is None else round(v, 4)


class App:
    def __init__(self, cfg: Config | None = None, cliente=None, aviso=print, dormir=time.sleep, abrir_carpeta=None,
                 comfy=None):
        self.cfg = cfg or cargar_config()
        self._comfy_fijo = comfy  # las pruebas pasan un ComfyUI falso
        self._comfy = comfy
        self._cliente_fijo = cliente
        self._cliente = cliente
        self.aviso = aviso
        self.dormir = dormir
        self._abrir_carpeta = abrir_carpeta or _abrir_en_explorador
        self._cerrojo = threading.Lock()
        self._ultimos: dict[tuple[str, str], tuple[str, dict]] = {}
        self.gestor = Gestor(self.cfg.paralelo, aviso=aviso, registrar=self._registrar)
        self._enviando: set[str] = set()  # lotes que se están subiendo a Google ahora mismo
        self._cerrojo_lotes = threading.Lock()  # un solo «comprobar los lotes» a la vez
        self.migracion = migrar_v01(self.cfg) + migrar_errores_estudio(self.cfg) + migrar_estilo_por_episodio(self.cfg)
        self._abrir_url = None  # las pruebas lo cambian para no salir a internet
        moneda.actualizar_si_toca(self.cfg, aviso=self.aviso, abrir=self._abrir_url)

    # -- utilidades --------------------------------------------------------
    def _registrar(self, grupo: str, id_: str, error: str) -> None:
        if grupo.startswith("lab:"):
            carpeta = self.cfg.carpeta_episodios / grupo[4:] / "laboratorio"
        elif grupo == "estudio":  # antes iban a episodios/estudio/ y salía un episodio falso
            carpeta = self.cfg.carpeta_estudio
        else:
            carpeta = self.cfg.carpeta_episodios / grupo
        registrar_error(carpeta, f"{id_}: {error}")

    def cliente(self):
        with self._cerrojo:
            if self._cliente is None:
                self._cliente = crear_cliente(self.cfg.tiempo_max_s)
            return self._cliente

    def comfy(self):
        """El cliente de ComfyUI (canales de ejercicios). No comprueba que esté abierto."""
        with self._cerrojo:
            if self._comfy is None or (self._comfy_fijo is None and getattr(self._comfy, "url", "") != self.cfg.comfy_url.rstrip("/")):
                self._comfy = ClienteComfy(self.cfg.comfy_url, dormir=self.dormir)
            return self._comfy

    def comfy_vivo(self, url: str | None = None) -> dict:
        """Si ComfyUI contesta. Con `url` (Ajustes → Comprobar, 0.13.3) prueba la dirección escrita, aunque no esté
        guardada todavía."""
        url = str(url or "").strip().rstrip("/")
        if url and url != self.cfg.comfy_url.rstrip("/"):
            if not url.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
                return {"ok": False, "url": url,
                        "error": "La dirección de ComfyUI tiene que ser de este ordenador (http://127.0.0.1:…)."}
            cliente = ClienteComfy(url, dormir=self.dormir)
        else:
            cliente, url = self.comfy(), self.cfg.comfy_url
        try:
            d = cliente.vivo()
            sistema = d.get("system", {}) if isinstance(d, dict) else {}
            return {"ok": True, "version": sistema.get("comfyui_version", ""), "url": url}
        except ErrorComfy as exc:
            return {"ok": False, "error": str(exc), "url": url}

    def _exigir_comfy(self) -> None:
        estado = self.comfy_vivo()
        if not estado["ok"]:
            raise ValueError(estado["error"])

    def episodio(self, nombre: str) -> Episodio:
        return abrir_episodio(self.cfg, nombre)

    def cfg_de(self, ep: Episodio) -> Config:
        """Los ajustes con el estilo y el Laboratorio de ese episodio."""
        return self.cfg.para_episodio(ep.carpeta)

    def _con_estilo(self, excluir: str = "") -> list[str]:
        """Episodios que tienen estilo (para copiarlo a otro o usarlo en el Estudio)."""
        return [i["nombre"] for i in listar_episodios(self.cfg)
                if not i["error"] and i["nombre"] != excluir and tiene_estilo(Path(i["carpeta"]))]

    def carpeta_de(self, grupo: str) -> Path:
        tipo, dos_puntos, nombre = grupo.partition(":")
        if dos_puntos:  # «refs:ep01», «lab:ep01»…: dentro de la carpeta de ese episodio
            if tipo not in GRUPOS_DE_EPISODIO:
                raise FileNotFoundError(grupo)
            if tipo == "cand":
                return self.cfg.carpeta_episodios / nombre_valido(nombre) / "imagenes" / "candidatas"
            c = self.cfg.para_episodio(self.cfg.carpeta_episodios / nombre_valido(nombre))
            return {"lab": c.carpeta_pruebas, "refs": c.gus_maestra.parent, "estilo": c.carpeta_estilo,
                    "elementos": c.carpeta_elementos}[tipo]
        if grupo == "pruebas":  # el Laboratorio común de antes de la 0.7
            return self.cfg.carpeta_pruebas
        if grupo == "estudio":
            return self.cfg.carpeta_estudio
        if grupo == "entradas":
            return self.cfg.carpeta_estudio / "entradas"
        return self.cfg.carpeta_episodios / nombre_valido(grupo) / "imagenes"

    def archivo_seguro(self, grupo: str, nombre: str) -> Path:
        carpeta = self.carpeta_de(grupo).resolve()
        nombre = Path(unquote(nombre)).name
        ruta = (carpeta / nombre).resolve()
        if ruta.parent != carpeta or ruta.suffix.lower() not in EXTENSIONES_IMAGEN or not ruta.exists():
            raise FileNotFoundError(nombre)
        return ruta

    def miniatura(self, ruta: Path) -> tuple[bytes, str]:
        cache = ruta.parent / ".miniaturas" / f"{ruta.name}.jpg"
        original = ruta.stat()
        # Al copiar un archivo, Windows conserva su fecha: la miniatura vale solo si la
        # fecha coincide exactamente con la del original (y se la ponemos al crearla).
        if cache.exists() and abs(cache.stat().st_mtime - original.st_mtime) < 0.001:
            return cache.read_bytes(), "image/jpeg"
        try:
            from PIL import Image

            with Image.open(ruta) as im:
                if im.mode in ("RGBA", "LA", "P"):
                    fondo = Image.new("RGB", im.size, (236, 233, 222))
                    im = im.convert("RGBA")
                    fondo.paste(im, mask=im.getchannel("A"))
                    im = fondo
                else:
                    im = im.convert("RGB")
                im.thumbnail((720, 720))
                buffer = io.BytesIO()
                im.save(buffer, format="JPEG", quality=82)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(buffer.getvalue())
            os.utime(cache, (original.st_mtime, original.st_mtime))
            return buffer.getvalue(), "image/jpeg"
        except Exception:  # noqa: BLE001
            return ruta.read_bytes(), TIPOS.get(ruta.suffix.lower(), "application/octet-stream")

    def precio(self) -> float | None:
        return precio_imagen(self.cfg.modelo, self.cfg.tamano)

    # -- inicio ------------------------------------------------------------
    def resumen_ep(self, ep: Episodio, filas: list[dict] | None = None) -> dict:
        filas = filas if filas is not None else estados_de(ep, self.cfg_de(ep))
        cuenta = {"generables": 0, "sin_imagen": 0, "espera": 0, "pendientes": 0, "aprobadas": 0, "no_se_genera": 0, "redo": 0}
        for f in filas:
            if not f["generable"]:
                cuenta["no_se_genera"] += 1
                continue
            cuenta["generables"] += 1
            clave = {"sin_imagen": "sin_imagen", "espera": "espera", "pendiente": "pendientes", "aprobada": "aprobadas"}[f["estado"]]
            cuenta[clave] += 1
            cuenta["redo"] = cuenta.get("redo", 0) + (1 if f.get("redo") else 0)
        estado = ep.leer_estado()
        cuenta["gastado_usd"] = round(gasto.de_episodio(self.cfg, ep.nombre), 2)  # sus imágenes y su Laboratorio
        cuenta["generacion"] = estado.get("generacion")
        cuenta["exportado"] = estado.get("exportado")
        return cuenta

    @staticmethod
    def _actividad(carpeta: Path) -> str:
        """Cuándo se tocó el episodio por última vez (su CSV, su estado o sus imágenes)."""
        fechas = [p.stat().st_mtime for p in (carpeta, carpeta / "estado.json", carpeta / "imagenes", carpeta / "laboratorio")
                  if p.exists()]
        fechas += [p.stat().st_mtime for p in carpeta.glob("*.csv")]
        return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(max(fechas))) if fechas else ""

    @con_foto
    def inicio(self) -> dict:
        episodios = []
        activos = self.gestor.activos()
        for info in listar_episodios(self.cfg):
            d = dict(info)
            carpeta = Path(info["carpeta"])
            d.update(leer_datos(carpeta), actividad=self._actividad(carpeta), sin_estilo=not tiene_estilo(carpeta))
            if not info["error"]:
                try:
                    ep = self.episodio(info["nombre"])
                    d.update(escenas=len(ep.filas), avisos=ep.avisos, en_lote=len(por_lotes.en_lote(ep)))
                    if d["sin_estilo"]:
                        d["gastado_usd"] = round(gasto.de_episodio(self.cfg, ep.nombre), 2)
                    else:
                        d.update(self.resumen_ep(ep))
                except (ErrorCSV, ErrorBloques, ErrorFatal, ValueError, FileNotFoundError) as exc:
                    d["error"] = str(exc)
            d["en_marcha"] = activos.get(info["nombre"], 0) + activos.get(f"lab:{info['nombre']}", 0)
            lote = self.gestor.de(info["nombre"])["lote"]
            d["lote"] = lote
            episodios.append(d)
        moneda.actualizar_si_toca(self.cfg, aviso=self.aviso, abrir=self._abrir_url)
        return {
            "version": VERSION,
            "moneda": moneda.para_la_web(self.cfg),
            "gasto": gasto.resumen(self.cfg),
            "clave": {"hay": bool(clave_actual()), "oculta": clave_oculta(clave_actual())},
            "modelo": self.cfg.modelo,
            "tamano": self.cfg.tamano,
            "precio": self.precio(),
            "carpeta_episodios": str(self.cfg.carpeta_episodios),
            "episodios": episodios,
            "canales": sorted({e["canal"] for e in episodios if e.get("canal")}, key=str.lower),
            "estilo_base": tiene_estilo(self.cfg.raiz),
            "estilos_canal": self.estilos_canal(),
            "en_marcha": sum(activos.values()),  # episodios, Laboratorios y Estudio
            "migracion": self.migracion,
        }

    def nuevo_episodio(self, nombre: str, archivo: str, texto: str, canal: str = "", titulo: str = "",
                       estilo_de: str = "") -> dict:
        """Crea el episodio con su CSV (o le añade el guion). Si es nuevo, guarda su canal y su
        título y, si se pide, le copia el estilo de otro episodio."""
        carpeta = self.cfg.carpeta_episodios / nombre_valido(nombre)
        nuevo = not (carpeta / "episodio.json").exists()
        origen = None
        if nuevo and estilo_de:
            origen = self._origen_estilo(estilo_de)
            if not tiene_estilo(origen):
                raise ValueError(f"{estilo_de} no tiene estilo que copiar.")
        ep = crear_episodio(self.cfg, nombre, archivo, texto)
        if nuevo:
            ep.guardar_datos(canal, titulo)
            if origen is not None and not ep.tiene_estilo:
                copiar_estilo(origen, ep.carpeta)
        return {"ok": True, "nombre": ep.nombre, "csv": ep.csv.name, "escenas": len(ep.filas),
                "banco": len(self._poner_del_banco(ep))}

    def _poner_del_banco(self, ep, ids: list[str] | None = None) -> list[dict]:
        """0.11: en un episodio de ejercicios, las escenas sin imagen que el banco del canal ya tiene (la misma pose,
        vista y fase) reciben esa imagen sin generar. No con algo generándose: la escena podría estar en la cola."""
        if not ep.es_ejercicios or self.gestor.activos().get(ep.nombre):
            return []
        try:
            hechas = canal_ejercicios.poner_del_banco(ep, self.cfg, ids)
        except (OSError, ValueError, ErrorBloques) as exc:
            self.aviso(f"{ep.nombre}: no he podido mirar el banco de imágenes ({exc})")
            return []
        if hechas:
            self.aviso(f"{ep.nombre}: {len(hechas)} escenas con su imagen del banco, sin generar: "
                       + ", ".join(f"{h['id']} ({h['banco']})" for h in hechas))
        return hechas

    def banco_ep(self, nombre: str, ids: list[str] | None = None) -> dict:
        ep = self.episodio(nombre)
        if not ep.es_ejercicios:
            raise ValueError("El banco de imágenes es para los canales de ejercicios.")
        if self.gestor.activos().get(ep.nombre):
            raise ValueError(f"{ep.nombre} tiene imágenes generándose: espera a que terminen.")
        hechas = self._poner_del_banco(ep, ids)
        return {"ok": True, "puestas": hechas}

    def datos_ep(self, nombre: str, canal: str, titulo: str) -> dict:
        return {"ok": True, **self.episodio(nombre).guardar_datos(canal, titulo)}

    def copiar_estilo_ep(self, nombre: str, desde: str) -> dict:
        ep = self.episodio(nombre)
        copiar_estilo(self._origen_estilo(desde), ep.carpeta)
        return {"ok": True}

    def borrar_episodio(self, nombre: str, confirmacion: str) -> dict:
        """Pasa el episodio entero a la papelera. Hay que escribir su nombre para confirmarlo.
        No se puede si tiene algo en marcha: un lote de Google se seguiría cobrando sin que nadie lo recoja."""
        nombre = nombre_valido(nombre)
        if confirmacion != nombre:
            raise ValueError(f"Para borrarlo, escribe exactamente «{nombre}».")
        if nombre.lower() == "biblioteca":
            raise ValueError("La biblioteca no es un episodio: no se puede borrar desde aquí.")
        activos = self.gestor.activos()
        if activos.get(nombre) or activos.get(grupo_lab(nombre)):
            raise ValueError(f"{nombre} tiene imágenes generándose: páralas o espera a que terminen.")
        carpeta = self.cfg.carpeta_episodios / nombre
        if por_lotes.hay_pendientes(carpeta):
            raise ValueError(f"{nombre} tiene un lote en Google: cancélalo o espera a que llegue. Si no, se cobraría sin que nadie lo recoja.")
        destino = mover_a_papelera(self.cfg, nombre)
        self.gestor.olvidar_grupo(nombre)
        self.gestor.olvidar_grupo(grupo_lab(nombre))
        self.aviso(f"{nombre}: episodio movido a {destino}")
        return {"ok": True, "papelera": str(destino)}

    def estilos_canal(self) -> list[dict]:
        """Los estilos de canal de ejercicios de la carpeta estilos/ (uno por canal, 0.10)."""
        raiz = self.cfg.raiz / "estilos"
        salida = []
        if raiz.is_dir():
            for c in sorted(p for p in raiz.iterdir() if p.is_dir() and canal_ejercicios.es_de_ejercicios(p)):
                try:
                    e = canal_ejercicios.cargar_estilo(c)
                    salida.append({"id": PREFIJO_ESTILO_CANAL + c.name, "nombre": c.name, "canal": e.canal or c.name,
                                   "modelo": e.modelo, "acelerador": e.acelerador,
                                   "pasos": e.pasos})
                except ErrorBloques:
                    continue
        return salida

    def _origen_estilo(self, desde: str) -> Path:
        """De dónde se copia un estilo: un episodio, con ESTILO_BASE el de la carpeta del programa
        (bloques-prompt.toml y refs/), que es la copia al día de la Guía visual de 21 Days In, o con
        «estilo:<nombre>» el de un canal de ejercicios (estilos/<nombre>/)."""
        if desde == ESTILO_BASE:
            return self.cfg.raiz
        if desde.startswith(PREFIJO_ESTILO_CANAL):
            carpeta = self.cfg.raiz / "estilos" / nombre_valido(desde[len(PREFIJO_ESTILO_CANAL):])
            if not carpeta.is_dir():
                raise ValueError(f"No existe el estilo de canal {desde}.")
            return carpeta
        return self.episodio(desde).carpeta

    # -- episodio ----------------------------------------------------------
    def _base_ep(self, ep: Episodio) -> dict:
        return {
            "nombre": ep.nombre, "csv": ep.csv.name, "carpeta": str(ep.carpeta), "exportadas": str(ep.exportadas),
            "es_biblioteca": ep.es_biblioteca, "avisos": ep.avisos, **ep.datos, "moneda": moneda.para_la_web(self.cfg),
        }

    @con_foto
    def estado_ep(self, nombre: str) -> dict:
        ep = self.episodio(nombre)
        cfg = self.cfg_de(ep)
        # Primero la cola y después las imágenes: si una termina entre medias, como mucho
        # se ve un momento «generando» de más, nunca «sin imagen» y sin nada en marcha.
        cola = self.gestor.de(ep.nombre)
        try:
            if not ep.tiene_estilo:
                raise ErrorBloques("Este episodio todavía no tiene estilo (sus referencias y sus bloques de prompt).")
            filas = plan(ep, cfg)
        except (ErrorBloques, ErrorFatal) as exc:
            return {**self._base_ep(ep), "sin_estilo": str(exc), "con_estilo": self._con_estilo(ep.nombre),
                    "estilo_base": tiene_estilo(self.cfg.raiz), "escenas": len(ep.filas)}
        del_guion = {pl.id: pl for pl in ep.guion if pl.es_ilustracion}
        lotes = por_lotes.leer(ep)
        en_lote = por_lotes.en_lote(ep, lotes)
        fallos_lote = por_lotes.fallos_sin_ver(ep, lotes)
        for f in filas:
            f["trabajo"] = cola["trabajos"].get(f["id"])
            f["error"] = cola["errores"].get(f["id"])
            if f["trabajo"] is None and f["id"] in en_lote:  # esperando a Google: cuenta como ocupada
                f["trabajo"] = {"accion": "lote", "estado": "lote", "desde": en_lote[f["id"]].get("creado"), "lote": True}
            if f["error"] is None and f["estado"] == "sin_imagen" and f["id"] in fallos_lote:
                error, fecha = fallos_lote[f["id"]]
                f["error"] = {"error": f"Por lotes: {error}", "fecha": fecha, "fatal": False}
            pl = del_guion.get(f["id"])
            f["audio"], f["plano"] = (pl.audio, pl.plano) if pl else ("", None)
        listos, espera = por_generar(filas)
        listos_libres = [i for i in listos if i not in cola["trabajos"] and i not in en_lote]
        if ep.es_ejercicios:
            return self._estado_ejercicios(ep, cfg, filas, listos_libres, espera, cola)
        precio = self.precio()
        # Lo que cuesta de verdad cada imagen (con las referencias y el razonamiento), si ya hay historial.
        precio_real = gasto.media_por_imagen(self.cfg, self.cfg.tamano)
        resumen = self.resumen_ep(ep, filas)
        b = bloques_de(cfg)
        return {
            **self._base_ep(ep),
            "filas": filas,
            "guion": [{"plano": pl.plano, "id": pl.id, "tipo": pl.tipo, "imagen": pl.imagen, "audio": pl.audio, "seg": pl.seg}
                      for pl in ep.guion],
            "resumen": resumen,
            "por_generar": listos_libres,
            "en_espera": espera,
            "precio": precio,
            "coste_por_generar": _redondear((precio_real or precio) * (len(listos_libres) + len(espera))) if precio else None,
            # Por lotes solo van las que están listas: las que esperan irán en otro lote.
            "coste_por_lotes": _redondear((precio_real or precio) * len(listos_libres) * DESCUENTO_LOTES) if precio else None,
            "lotes_google": por_lotes.para_la_web(ep, lotes),
            "lotes_hechos": gasto.hay_por_lotes(self.cfg),  # la primera vez, la web propone probar con 3
            "precio_real": _redondear(precio_real) if precio_real else None,
            "modelo": self.cfg.modelo,
            "tamano": self.cfg.tamano,
            "lote": cola["lote"],
            "correcciones": b.correcciones,
            "fecha_guia": b.fecha_guia,
            "faltan_por_aprobar": faltan_por_aprobar(ep),
        }

    def _estado_ejercicios(self, ep: Episodio, cfg: Config, filas: list[dict], listos: list[str], espera: list[str], cola: dict) -> dict:
        """estado_ep de un canal de ejercicios: ComfyUI, gratis, sin lotes de Google."""
        estilo = canal_ejercicios.cargar_estilo(ep.carpeta)
        con_rojo = sum(1 for f in filas if f["id"] in listos and f.get("prompt_pintar"))
        minutos = round(sum(canal_ejercicios.minutos_por_escena(estilo, bool(f.get("prompt_pintar")))
                            for f in filas if f["id"] in listos))
        return {
            **self._base_ep(ep),
            "motor": "comfyui",
            "filas": filas,
            "guion": [{"plano": pl.plano, "id": pl.id, "tipo": pl.tipo, "imagen": pl.imagen, "audio": pl.audio, "seg": pl.seg}
                      for pl in ep.guion],
            "resumen": self.resumen_ep(ep, filas),
            "por_generar": listos,
            "en_espera": espera,
            "precio": 0, "precio_real": None, "coste_por_generar": 0, "coste_por_lotes": None,
            "lotes_google": [], "lotes_hechos": True,
            "modelo": canal_ejercicios.NOMBRE_MODELO.get(estilo.modelo, estilo.modelo).replace(" (ComfyUI)", "")
            + (f" ({estilo.pasos} pasos, calidad completa)" if estilo.modelo == "qwen" and not estilo.acelerador else
               f" ({estilo.pasos} pasos, rápido)" if estilo.modelo == "qwen" and estilo.pasos <= 4 else "")
            + " en ComfyUI",
            "tamano": f"{estilo.ancho}×{estilo.alto}",
            "lote": cola["lote"],
            "correcciones": estilo.correcciones,
            "fecha_guia": estilo.fecha,
            "faltan_por_aprobar": faltan_por_aprobar(ep),
            "comfy": self.comfy_vivo(),
            "generacion": {"semillas": estilo.semillas, "rondas": estilo.rondas, "dos_pasadas": estilo.dos_pasadas,
                           "pintado": estilo.pintado,
                           "juez_visual": estilo.juez_visual, "con_rojo": con_rojo, "minutos": minutos,
                           "simple": estilo.simple, "pintar": estilo.pintar_musculo,
                           "seg_imagen": canal_ejercicios.segundos_por_imagen(estilo),
                           "comfy_url": self.cfg.comfy_url},
            "juez_acuerdo": canal_ejercicios.acuerdo(canal_ejercicios.veredictos(ep)),
        }

    def _encargo(self, grupo: str, id_: str, accion: str, params: dict):
        self._ultimos[(grupo, id_)] = (accion, params)

        def hacer():
            ep = self.episodio(grupo)
            cfg = self.cfg_de(ep)
            if ep.es_ejercicios:  # ComfyUI, con el juez (0.10)
                try:
                    if accion == "corregir":
                        canal_ejercicios.corregir_escena_ejercicio(ep, self.cfg, self.comfy(), id_, params.get("instruccion", ""),
                                                                   params.get("base"), aviso=self.aviso)
                    elif accion == "zona":  # 0.12: arreglar solo un recuadro
                        canal_ejercicios.arreglar_zona(ep, self.cfg, self.comfy(), id_, params.get("instruccion", ""),
                                                       params.get("caja"), params.get("base"), params.get("referencia"),
                                                       aviso=self.aviso)
                    else:
                        canal_ejercicios.generar_escena_ejercicio(ep, self.cfg, self.comfy(), id_, params.get("extra", ""),
                                                                  aviso=self.aviso, prompt=params.get("prompt"))
                except ComfyCerrado as exc:
                    # Si ComfyUI se cierra a mitad, las demás escenas fallarían una tras otra: se quitan de la cola.
                    quitadas = self.gestor.parar(grupo)
                    raise ComfyCerrado(
                        "ComfyUI se ha cerrado a mitad de la generación"
                        + (f" (y he parado las {quitadas} escenas que faltaban)" if quitadas else "")
                        + ". Ábrelo, espera a ver el lienzo y pulsa «Generar»: sigue por las que faltan.") from exc
                return
            if accion == "corregir":
                corregir_escena(ep, cfg, self.cliente(), id_, params.get("instruccion", ""), params.get("base"),
                                aviso=self.aviso, dormir=self.dormir)
            else:
                generar_escena(ep, cfg, self.cliente(), id_, params.get("extra", ""), aviso=self.aviso, dormir=self.dormir,
                               prompt=params.get("prompt"))

        return hacer

    def generar_todo(self, nombre: str, ids: list[str] | None = None) -> dict:
        ep = self.episodio(nombre)
        if not ep.tiene_estilo:
            raise ValueError(f"{ep.nombre} no tiene estilo: dale uno en su pestaña Estilo antes de generar.")
        if ep.es_ejercicios:
            self._exigir_comfy()  # ComfyUI tiene que estar abierto
        else:
            self.cliente()  # falla ya si no hay clave o SDK
        filas = plan(ep, self.cfg_de(ep))
        listos, espera = por_generar(filas)
        en_lote = por_lotes.en_lote(ep)
        listos = [i for i in listos if i not in en_lote]
        if ids:
            pedidos = {i.upper() for i in ids}
            listos = [i for i in listos if i in pedidos]
        encargos = [(i, "generar", self._encargo(ep.nombre, i, "generar", {})) for i in listos]
        n = self.gestor.lanzar_lote(ep.nombre, encargos)
        precio = 0 if ep.es_ejercicios else self.precio()  # ComfyUI: gratis
        with ep.cambiar_estado() as e:
            historial = e.setdefault("aprobaciones", [])
            registro = {
                "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "escenas": n,
                "en_espera": len(espera),
                "coste_estimado_usd": 0 if ep.es_ejercicios else (_redondear(precio * (n + len(espera))) if precio else None),
                "modelo": canal_ejercicios.NOMBRE_MODELO[canal_ejercicios.cargar_estilo(ep.carpeta).modelo]
                if ep.es_ejercicios else self.cfg.modelo,
                "tamano": "1344x768" if ep.es_ejercicios else self.cfg.tamano,
            }
            if ep.es_ejercicios:
                registro["motor"] = "comfyui"
            historial.append(registro)
            e["generacion"] = {"aprobada": True, **registro}
        return {"ok": True, "encolados": n, "en_espera": espera}

    def parar(self, nombre: str) -> dict:
        return {"ok": True, "quitados": self.gestor.parar(nombre_valido(nombre))}

    # -- por lotes (Batch API: mitad de precio, hasta 24 h) ------------------
    def generar_por_lotes(self, nombre: str, ids: list[str] | None = None, cuantas: int | None = None) -> dict:
        """Manda a Google, en un lote, las escenas que se pueden generar ya. Las que esperan a otras
        imágenes irán en otro lote cuando las apruebes. «cuantas»: solo las primeras (para probar)."""
        ep = self.episodio(nombre)
        if not ep.tiene_estilo:
            raise ValueError(f"{ep.nombre} no tiene estilo: dale uno en su pestaña Estilo antes de generar.")
        if ep.es_ejercicios:
            raise ValueError("Los canales de ejercicios se generan en ComfyUI, gratis: no hay lotes de Google.")
        self.cliente()  # falla ya si no hay clave
        cfg = self.cfg_de(ep)
        listos, espera = por_generar(plan(ep, cfg))
        ocupadas = set(por_lotes.en_lote(ep)) | set(self.gestor.de(ep.nombre)["trabajos"])
        listos = [i for i in listos if i not in ocupadas]
        if ids:
            pedidos = {i.upper() for i in ids}
            listos = [i for i in listos if i in pedidos]
        if cuantas:
            listos = listos[: max(1, int(cuantas))]
        if not listos:
            raise ValueError("No hay escenas listas para mandar: las que faltan esperan a que apruebes otras imágenes.")
        registro = por_lotes.nuevo(ep, self.cfg, [preparar_escena(ep, cfg, i) for i in listos])
        self._enviar_lote(ep.nombre, registro["id"])
        precio = self.precio()
        with ep.cambiar_estado() as e:
            historial = e.setdefault("aprobaciones", [])
            apunte = {
                "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "escenas": len(listos),
                "en_espera": len(espera),
                "coste_estimado_usd": _redondear(precio * len(listos) * DESCUENTO_LOTES) if precio else None,
                "modelo": self.cfg.modelo,
                "tamano": self.cfg.tamano,
                "por_lotes": True,
            }
            historial.append(apunte)
            e["generacion"] = {"aprobada": True, **apunte}
        return {"ok": True, "enviadas": len(listos), "en_espera": espera, "lote": registro["id"]}

    def _enviar_lote(self, nombre: str, id_lote: str) -> None:
        """Sube las referencias y crea el lote en segundo plano (tarda lo que tarden en subir)."""
        def hacer():
            try:
                por_lotes.enviar(self.episodio(nombre), self.cfg, self.cliente(), id_lote, aviso=self.aviso, dormir=self.dormir)
            finally:
                with self._cerrojo:
                    self._enviando.discard(id_lote)

        with self._cerrojo:
            self._enviando.add(id_lote)
        threading.Thread(target=hacer, daemon=True, name=f"lote-{id_lote}").start()

    def comprobar_lotes(self, nombre: str | None = None) -> dict:
        """Mira en Google (gratis) cómo van los lotes enviados y recoge los que han terminado."""
        if not self._cerrojo_lotes.acquire(blocking=False):
            return {"ok": True, "ocupado": True}
        try:
            nombres = [nombre_valido(nombre)] if nombre else [i["nombre"] for i in listar_episodios(self.cfg) if not i["error"]]
            for n in nombres:
                try:
                    ep = self.episodio(n)
                    lotes = por_lotes.pendientes(ep)
                except (ErrorCSV, ValueError, FileNotFoundError):
                    continue
                for lote in lotes:
                    try:
                        if lote["estado"] == "enviado":
                            por_lotes.comprobar(ep, self.cfg, self.cliente(), lote["id"], aviso=self.aviso)
                        elif lote["id"] not in self._enviando:
                            por_lotes.rescatar(ep, self.cliente(), lote["id"], aviso=self.aviso)
                    except ErrorFatal as exc:  # sin clave: ya se mirará cuando la haya
                        self.aviso(f"{n}: no puedo comprobar los lotes: {exc}")
                        return {"ok": False, "error": str(exc)}
                    except Exception as exc:  # noqa: BLE001 — se vuelve a intentar en la próxima vuelta
                        self.aviso(f"{n}: no he podido comprobar el lote {lote['id']}: {exc}")
        finally:
            self._cerrojo_lotes.release()
        return {"ok": True}

    def comprobar_lotes_ya(self, nombre: str) -> dict:
        """El botón «Comprobar ahora»: en segundo plano, porque recoger un lote puede tardar."""
        nombre_valido(nombre)
        threading.Thread(target=self.comprobar_lotes, args=(nombre,), daemon=True, name="lotes-ahora").start()
        return {"ok": True}

    def cancelar_lote(self, nombre: str, id_lote: str) -> dict:
        ep = self.episodio(nombre)
        enviado = por_lotes.buscar(ep, id_lote).get("estado") == "enviado"
        por_lotes.cancelar(ep, self.cliente() if enviado else None, id_lote)
        if enviado:  # Google tarda un poco en pararlo: se mira enseguida y en las próximas vueltas
            self.comprobar_lotes_ya(ep.nombre)
        return {"ok": True}

    def lote_visto(self, nombre: str, id_lote: str) -> dict:
        por_lotes.marcar_visto(self.episodio(nombre), id_lote)
        return {"ok": True}

    def vigilar_lotes(self, cada_s: float = 300) -> None:
        """Cada pocos minutos (y nada más arrancar), mira los lotes enviados. Es gratis."""
        def bucle():
            while True:
                try:
                    self.comprobar_lotes()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
                time.sleep(cada_s)

        threading.Thread(target=bucle, daemon=True, name="vigilar-lotes").start()

    def _en_lote(self, ep: Episodio, id_: str) -> None:
        if id_ in por_lotes.en_lote(ep):
            raise ValueError(f"{id_} está en un lote de Google (a mitad de precio): espera a que llegue o cancela el lote.")

    def una(self, nombre: str, id_: str, accion: str, params: dict) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        if not fila.es_generable:
            raise ValueError(f"{fila.id} no se genera.")
        self._en_lote(ep, fila.id)
        if not ep.tiene_estilo:
            raise ValueError(f"{ep.nombre} no tiene estilo: dale uno en su pestaña Estilo.")
        if accion in ("corregir", "zona") and not (params.get("instruccion") or "").strip():
            raise ValueError("Escribe qué hay que cambiar.")
        if accion == "zona":
            if not ep.es_ejercicios:
                raise ValueError("Arreglar una zona solo está en los canales de ejercicios.")
            actual = ep.imagenes / params["base"] if params.get("base") else ep.actual(fila.id)
            if actual is None or not actual.is_file():
                raise ValueError(f"{fila.id} no tiene imagen que arreglar.")
            from PIL import Image
            with Image.open(actual) as im:
                canal_ejercicios.caja_de_zona(params.get("caja"), im.width, im.height)  # falla ya si no vale
            if params.get("referencia_datos"):  # la imagen de referencia que sube el creador: se guarda ya
                from .estudio import leer_subida
                datos, _ = leer_subida(params.pop("referencia_datos"))
                params["referencia"] = canal_ejercicios.guardar_referencia_zona(ep, fila.id, datos)
        if "prompt" in params and not (params.get("prompt") or "").strip():
            raise ValueError("El prompt está vacío.")
        if accion not in ("corregir", "zona"):
            for antes in ep.esperas(fila):
                if ep.aprobada(antes) is None:
                    previa = ep.fila(antes)
                    que = "el entorno" if previa.es_entorno else "el elemento" if previa.es_elemento else "la escena"
                    raise ValueError(f"{fila.id} necesita {que} {antes}: apruébalo antes.")
        if ep.es_ejercicios:
            self._exigir_comfy()
        else:
            self.cliente()
        rehacer = accion in ("corregir", "regenerar", "zona") and bool(ep.versiones(fila.id))
        if not self.gestor.encargar(ep.nombre, fila.id, accion, self._encargo(ep.nombre, fila.id, accion, params)):
            raise ValueError(f"{fila.id} ya se está generando.")
        if rehacer:  # editar, regenerar o cambiar el prompt de una que ya tenía imagen: a la redo list
            ep.marcar_redo(fila.id)
        return {"ok": True, "redo": rehacer}

    def subir(self, nombre: str, id_: str, archivo: str, datos: str) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        if self.gestor.ocupado(ep.nombre, fila.id):
            raise ValueError(f"{fila.id} se está generando: espera a que termine.")
        self._en_lote(ep, fila.id)
        tenia = bool(ep.versiones(fila.id))
        ruta, aviso = subir_escena(ep, self.cfg_de(ep), fila.id, archivo, datos)
        if tenia:
            ep.marcar_redo(fila.id)
        self.gestor.olvidar_error(ep.nombre, fila.id)
        return {"ok": True, "archivo": ruta.name, "aviso": aviso}

    def reintentar(self, nombre: str, id_: str) -> dict:
        accion, params = self._ultimos.get((nombre, id_.upper()), ("generar", {}))
        return self.una(nombre, id_, accion, params)

    def aprobar(self, nombre: str, id_: str) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        if self.gestor.ocupado(ep.nombre, fila.id):
            raise ValueError(f"{fila.id} se está generando: espera a que termine.")
        ep.aprobar(fila.id)
        self.gestor.olvidar_error(ep.nombre, fila.id)
        biblioteca = aprobada = None
        if ep.es_ejercicios and fila.ejercicio:  # la pose aprobada pasa a la biblioteca del canal (0.10.2)
            try:
                biblioteca = canal_ejercicios.guardar_en_biblioteca(ep, self.cfg, fila.id).get("guardada")
            except (OSError, ValueError, ErrorBloques):
                biblioteca = None
        if ep.es_ejercicios:  # 0.15.0: y la imagen tal cual, para ponerla sin dibujar cuando vuelva a hacer falta
            try:
                ruta = canal_ejercicios.guardar_aprobada(ep, self.cfg, fila.id)
                aprobada = ruta.name if ruta else None
            except (OSError, ValueError, ErrorBloques):
                aprobada = None
        # Escenas que esperaban a esta (las «same shot as E01-060» y las que pasan en
        # este entorno): si ya aprobaste generar el episodio, se encargan solas. Si lo
        # aprobaste por lotes, no: irán en el próximo lote, a mitad de precio.
        siguientes = []
        estado = ep.leer_estado()
        generacion = estado.get("generacion") or {}
        if generacion.get("aprobada") and not generacion.get("por_lotes"):
            for otra in ep.filas:
                esperas = ep.esperas(otra)
                if (otra.es_generable and fila.id in esperas and not ep.versiones(otra.id)
                        and all(ep.aprobada(x, estado) is not None for x in esperas)
                        and not self.gestor.ocupado(ep.nombre, otra.id)):
                    if ep.es_ejercicios or clave_actual() or self._cliente_fijo is not None:
                        self.gestor.lanzar_lote(ep.nombre, [(otra.id, "generar", self._encargo(ep.nombre, otra.id, "generar", {}))])
                        siguientes.append(otra.id)
        return {"ok": True, "siguientes": siguientes, "biblioteca": biblioteca, "aprobada": aprobada}

    def a_biblioteca(self, nombre: str, id_: str) -> dict:
        """«Usar como pose de la biblioteca»: sustituye la que hubiera para ese ejercicio, fase y vista."""
        ep = self.episodio(nombre)
        if not ep.es_ejercicios:
            raise ValueError("La biblioteca de poses es de los canales de ejercicios.")
        r = canal_ejercicios.guardar_en_biblioteca(ep, self.cfg, ep.fila(id_).id, sustituir=True)
        if not r.get("guardada"):
            raise ValueError(f"No se ha guardado: {r.get('motivo')}.")
        return {"ok": True, **r}

    def desaprobar(self, nombre: str, id_: str) -> dict:
        ep = self.episodio(nombre)
        ep.desaprobar(ep.fila(id_).id)
        quitadas = []
        if ep.es_ejercicios:  # 0.15.4: y sale del banco de aprobadas, para que no se reutilice
            try:
                quitadas = [r.name for r in canal_ejercicios.quitar_aprobada(ep, self.cfg, id_)]
            except (OSError, ValueError, ErrorBloques):
                quitadas = []
        return {"ok": True, "quitadas": quitadas}

    def usar(self, nombre: str, id_: str, archivo: str) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        ruta = self.archivo_seguro(ep.nombre, archivo)
        info = analizar_nombre(ruta.name)
        if not info or info[0] != fila.id:
            raise ValueError(f"{ruta.name} no es una imagen de {fila.id}.")
        ep.usar(fila.id, ruta.name)
        return {"ok": True}

    def _de_este_episodio(self, ep: Episodio, grupo: str, archivo: str) -> Path:
        """Una imagen del episodio o de su Laboratorio (las únicas que pasan a ser su referencia)."""
        if grupo not in (ep.nombre, grupo_lab(ep.nombre)):
            raise ValueError("Solo se usan como referencia imágenes de este episodio o de su Laboratorio.")
        if not ep.tiene_estilo:
            raise ValueError(f"{ep.nombre} no tiene estilo todavía.")
        return self.archivo_seguro(grupo, archivo)

    def usar_como_estilo(self, nombre: str, grupo: str, archivo: str) -> dict:
        ep = self.episodio(nombre)
        ruta = self._de_este_episodio(ep, grupo, archivo)
        carpeta = self.cfg_de(ep).carpeta_estilo
        carpeta.mkdir(parents=True, exist_ok=True)
        destino = carpeta / f"{'laboratorio' if grupo.startswith('lab:') else grupo}-{ruta.name}"
        shutil.copyfile(ruta, destino)
        return {"ok": True, "destino": destino.name}

    def quitar_estilo(self, nombre: str, archivo: str) -> dict:
        ruta = self.archivo_seguro(f"estilo:{self.episodio(nombre).nombre}", archivo)
        ruta.unlink()
        return {"ok": True}

    def usar_como_fernando(self, nombre: str, grupo: str, archivo: str) -> dict:
        ep = self.episodio(nombre)
        ruta = self._de_este_episodio(ep, grupo, archivo)
        origen = sin_fondo_de(ruta) if sin_fondo_de(ruta).exists() else ruta
        from PIL import Image

        destino = self.cfg_de(ep).fernando
        destino.parent.mkdir(parents=True, exist_ok=True)
        if destino.exists():
            destino.replace(destino.with_name(f"fernando-anterior-{time.strftime('%Y%m%d-%H%M%S')}.png"))
        with Image.open(origen) as im:
            im.save(destino, format="PNG")
        return {"ok": True, "destino": destino.name}

    def quitar_fondo(self, grupo: str, archivo: str, tolerancia: int = 40) -> dict:
        from .fondo import quitar_fondo

        ruta = self.archivo_seguro(grupo, archivo)
        destino = quitar_fondo(ruta, tolerancia=tolerancia)
        return {"ok": True, "archivo": destino.name}

    def exportar(self, nombre: str) -> dict:
        r = exportar(self.episodio(nombre))
        return {"ok": True, **r}

    def abrir(self, nombre: str, cual: str) -> dict:
        ep = self.episodio(nombre)
        carpeta = {"exportadas": ep.exportadas, "imagenes": ep.imagenes,
                   "juez": canal_ejercicios.carpeta_juez(ep)}.get(cual, ep.carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        self._abrir_carpeta(carpeta)
        return {"ok": True, "carpeta": str(carpeta)}

    # -- laboratorio (dentro de cada episodio) -----------------------------
    def _contexto_lab(self, ep: Episodio, cfg: Config, fila: dict | None):
        """Una fila del episodio cargada en su Laboratorio ({"id": "E01-047"})."""
        if not fila or not fila.get("id"):
            return None
        return contexto_lab(ep, cfg, str(fila["id"]).upper(), bloques_de(cfg))

    def lab_prompt(self, nombre: str, modo: str, fondo_hex: str, escena_en: str, extra: str = "",
                   fila: dict | None = None) -> dict:
        ep = self.episodio(nombre)
        if ep.es_ejercicios:
            raise ValueError("El Laboratorio es de los episodios de Gemini. En un canal de ejercicios, usa la página Juez.")
        cfg = self.cfg_de(ep)
        ctx = self._contexto_lab(ep, cfg, fila)
        m = montar_lab(cfg, modo, escena_en, fondo_hex, extra, bloques_de(cfg), ctx)
        return {"prompt": m.prompt, "bloques": m.bloques, "referencias": m.previstas, "avisos": m.avisos,
                "cuenta": m.cuenta, "formato": FORMATO_POR_MODO.get(modo, self.cfg.formato)}

    def lab_generar(self, nombre: str, modo: str, fondo_hex: str, escena_en: str, extra: str = "", tamano: str = "1K",
                    fila: dict | None = None) -> dict:
        if tamano not in TAMANOS_VALIDOS:
            raise ValueError("Resolución no válida.")
        self.lab_prompt(nombre, modo, fondo_hex, escena_en, extra, fila)  # valida antes de encargar
        self.cliente()
        ep = self.episodio(nombre)
        clave = f"P{int(time.time() * 1000)}"

        def hacer():
            cfg = self.cfg_de(ep)
            ctx = self._contexto_lab(ep, cfg, fila)  # al generar, por si entretanto se ha aprobado algo
            generar_prueba(cfg, self.cliente(), modo, fondo_hex, escena_en, extra, tamano, aviso=self.aviso,
                           dormir=self.dormir, ctx=ctx)

        self.gestor.encargar(grupo_lab(ep.nombre), clave, "prueba", hacer)
        return {"ok": True, "trabajo": clave}

    def probar_clave(self) -> dict:
        return self.estudio_generar({"prompt": PRUEBA_CLAVE, "formato": "16:9", "tamano": "1K"})

    @staticmethod
    def _pruebas_de(carpeta: Path, grupo: str, fila_de: str | None = None) -> list[dict]:
        """Pruebas de una carpeta del Laboratorio. Con `fila_de`, solo las hechas desde ese episodio
        (el Laboratorio común de antes de la 0.7 guardaba las de todos)."""
        if not carpeta.exists():
            return []
        pruebas = []
        for p in carpeta.iterdir():
            if p.suffix.lower() not in EXTENSIONES_IMAGEN or p.stem.endswith("_sinfondo"):
                continue
            meta = leer_json(registro_de(p))
            if fila_de is not None and not str(meta.get("fila") or "").startswith(f"{fila_de}/"):
                continue
            pruebas.append({
                "grupo": grupo, "archivo": p.name, "fecha": meta.get("fecha", ""), "modo": meta.get("modo", ""),
                "fondo_hex": meta.get("fondo_hex", ""), "escena_en": meta.get("escena_en", ""),
                "extra": meta.get("extra", ""), "prompt": meta.get("prompt", ""),
                "referencias": meta.get("referencias", []), "tamano": (meta.get("formato_respuesta") or {}).get("image_size", ""),
                "segundos": meta.get("segundos"), "modelo": meta.get("modelo", ""), "texto_modelo": meta.get("texto_modelo", ""),
                "fila": meta.get("fila"), "en_episodio": meta.get("en_episodio"),
                "formato": (meta.get("formato_respuesta") or {}).get("aspect_ratio", ""), "_t": p.stat().st_mtime,
            })
        return pruebas

    def laboratorio(self, nombre: str) -> dict:
        ep = self.episodio(nombre)
        cfg = self.cfg_de(ep)
        b = bloques_de(cfg)
        pruebas = self._pruebas_de(cfg.carpeta_pruebas, grupo_lab(ep.nombre)) + \
            self._pruebas_de(self.cfg.carpeta_pruebas, "pruebas", fila_de=ep.nombre)
        pruebas = sorted(pruebas, key=lambda p: p.pop("_t"), reverse=True)[:40]
        cola = self.gestor.de(grupo_lab(ep.nombre))
        filas = [{"id": f.id, "modo": f.modo, "fondo_hex": f.fondo_hex, "escena_en": f.escena_en, "en_edicion": f.en_edicion,
                  "entorno": f.entorno, "elementos": f.elementos, "referencia": f.es_referencia}
                 for f in ep.filas if f.es_generable and not ep.dependencia(f)]  # las correcciones de otra, no
        referencias = {f["id"] for f in filas if f["referencia"]}
        for prueba in pruebas:
            ep_id = (prueba.get("fila") or "").split("/", 1)
            prueba["al_episodio"] = len(ep_id) == 2 and ep_id[0] == ep.nombre and ep_id[1] in referencias
        return {
            "episodio": ep.nombre,
            "filas": filas,
            "pruebas": pruebas,
            "trabajos": cola["trabajos"],
            "errores": cola["errores"],
            "paleta": b.paleta,
            "precios": {t: precio_imagen(self.cfg.modelo, t) for t in TAMANOS_VALIDOS},
            "moneda": moneda.para_la_web(self.cfg),
        }

    def lab_al_episodio(self, nombre: str, grupo: str, archivo: str) -> dict:
        """Una prueba del Laboratorio de un entorno o un elemento del episodio pasa a ser su
        imagen aprobada en el episodio (así no hay que volver a generarla)."""
        if grupo not in (grupo_lab(nombre), "pruebas"):
            raise ValueError("Esa prueba no es del Laboratorio de este episodio.")
        ruta = self.archivo_seguro(grupo, archivo)
        meta = leer_json(registro_de(ruta))
        ep_nombre, _, id_ = (meta.get("fila") or "").partition("/")
        if not id_ or ep_nombre != nombre:
            raise ValueError("Esta prueba no se hizo desde una fila de este episodio.")
        ep = self.episodio(ep_nombre)
        fila = ep.fila(id_)
        if not fila.es_referencia:
            raise ValueError(f"{fila.id} es una escena: se genera en el episodio, a su resolución. Desde el Laboratorio "
                             "solo pasan al episodio los entornos y los elementos.")
        if self.gestor.ocupado(ep.nombre, fila.id):
            raise ValueError(f"{fila.id} se está generando en el episodio: espera a que termine.")
        ep.imagenes.mkdir(parents=True, exist_ok=True)
        stem = f"{fila.id}_v{siguiente_variante(ep.imagenes, fila.id)}"
        destino = ep.imagenes / f"{stem}{ruta.suffix.lower()}"
        shutil.copyfile(ruta, destino)
        nueva = dict(meta)
        nueva.update(
            id=fila.id, episodio=ep.nombre, variante=analizar_nombre(destino.name)[1], correccion=0, archivo=destino.name,
            tipo="nueva", origen=f"laboratorio: {ruta.name}", modo=fila.modo, seccion=fila.seccion, fondo_hex=meta.get("fondo_hex", fila.fondo_hex),
            seg=fila.seg, en_edicion=fila.en_edicion,
        )
        nueva.pop("fila", None)
        escribir_json(registro_de(destino), nueva)
        ep.usar(fila.id, destino.name)
        r = self.aprobar(ep.nombre, fila.id)
        meta["en_episodio"] = f"{ep.nombre}/{destino.name}"
        escribir_json(registro_de(ruta), meta)
        return {"ok": True, "episodio": ep.nombre, "id": fila.id, "archivo": destino.name, "siguientes": r["siguientes"]}

    # -- estudio -----------------------------------------------------------
    def estudio(self) -> dict:
        from . import estudio as est

        resultados, entradas = est.listar(self.cfg)
        cola = self.gestor.de("estudio")
        # Las referencias, el STYLE y los destinos de «Guardar como referencia» son de cada episodio.
        refs, estilos, destinos = [], {}, {}
        for nombre in self._con_estilo():
            cfg = self.cfg.para_episodio(self.cfg.carpeta_episodios / nombre)
            try:
                b = bloques_de(cfg)
            except ErrorBloques:
                continue
            estilos[nombre] = b.bloques["style"]
            destinos[nombre] = est.destinos(cfg)
            for clave, (_, etiqueta) in est.DESTINOS.items():
                ruta = getattr(cfg, clave)
                if ruta.exists():
                    refs.append({"ep": nombre, "grupo": f"refs:{nombre}", "archivo": ruta.name, "etiqueta": etiqueta, "v": self._version(ruta)})
            for el in b.elementos:
                ruta = cfg.imagen_elemento(el.id)
                if ruta is not None:
                    refs.append({"ep": nombre, "grupo": f"elementos:{nombre}", "archivo": ruta.name, "etiqueta": el.nombre, "v": self._version(ruta)})
            if cfg.carpeta_estilo.exists():
                for p in sorted(cfg.carpeta_estilo.iterdir()):
                    if p.suffix.lower() in EXTENSIONES_IMAGEN:
                        refs.append({"ep": nombre, "grupo": f"estilo:{nombre}", "archivo": p.name, "etiqueta": f"Estilo: {p.stem}", "v": self._version(p)})
        return {
            "resultados": resultados, "entradas": entradas, "refs": refs,
            "trabajos": cola["trabajos"], "errores": cola["errores"],
            "formatos": list(est.FORMATOS), "tamanos": list(est.TAMANOS),
            "precios": {t: precio_imagen(self.cfg.modelo, t) for t in est.TAMANOS},
            "estilos": estilos,
            "textos": {"editar": est.TEXTO_EDITAR, "mantener": est.TEXTO_MANTENER},
            "destinos": destinos,
            "modelo": self.cfg.modelo,
            "moneda": moneda.para_la_web(self.cfg),
        }

    def estudio_subir(self, nombre: str, datos: str) -> dict:
        from . import estudio as est

        ruta = est.subir(self.cfg, nombre, datos)
        return {"ok": True, "grupo": "entradas", "archivo": ruta.name}

    def estudio_generar(self, datos: dict) -> dict:
        from . import estudio as est

        adjuntos = []
        for a in datos.get("adjuntos") or []:
            grupo = str(a.get("grupo", ""))
            if grupo not in ("entradas", "estudio", "pruebas") and grupo.partition(":")[0] not in GRUPOS_DE_EPISODIO:
                raise ValueError(f"No puedo adjuntar imágenes de «{grupo}».")
            adjuntos.append((grupo, self.archivo_seguro(grupo, a.get("archivo", ""))))
        siguiendo = self.archivo_seguro("estudio", datos["siguiendo"]) if datos.get("siguiendo") else None
        estilo_canal, estilo_de, ruta_estilo = bool(datos.get("estilo_canal")), "", None
        if estilo_canal:  # el bloque STYLE del episodio que elijas
            ep = self.episodio(str(datos.get("estilo_ep") or ""))
            if not ep.tiene_estilo:
                raise ValueError(f"{ep.nombre} no tiene estilo: elige otro episodio.")
            estilo_de, ruta_estilo = ep.nombre, self.cfg_de(ep).ruta_bloques
        opciones = dict(
            prompt=str(datos.get("prompt", "")), adjuntos=adjuntos, formato=str(datos.get("formato", "16:9")),
            tamano=str(datos.get("tamano", "1K")), editar=bool(datos.get("editar")), mantener=bool(datos.get("mantener", True)),
            estilo_canal=estilo_canal, siguiendo=siguiendo, ruta_estilo=ruta_estilo, estilo_de=estilo_de,
        )
        if not opciones["prompt"].strip():
            raise ValueError("Escribe qué quieres (mejor en inglés).")
        if opciones["formato"] not in est.FORMATOS and opciones["formato"] != "auto":
            raise ValueError("Formato no válido.")
        if opciones["tamano"] not in est.TAMANOS:
            raise ValueError("Resolución no válida.")
        if len(adjuntos) > est.MAX_ADJUNTOS:
            raise ValueError(f"Como mucho {est.MAX_ADJUNTOS} imágenes adjuntas.")
        self.cliente()
        clave = f"S{int(time.time() * 1000)}"

        def hacer():
            est.generar(self.cfg, self.cliente(), aviso=self.aviso, dormir=self.dormir, **opciones)

        self.gestor.encargar("estudio", clave, "estudio", hacer)
        return {"ok": True, "trabajo": clave}

    def estudio_guardar_como(self, grupo: str, archivo: str, destino: str, episodio: str) -> dict:
        """Guarda una imagen del Estudio (o de un Laboratorio) como referencia del episodio que elijas."""
        from . import estudio as est

        if grupo not in ("estudio", "entradas", "pruebas") and not grupo.startswith("lab:"):
            raise ValueError("Solo se guardan imágenes del Estudio o del Laboratorio.")
        ep = self.episodio(episodio)
        if not ep.tiene_estilo:
            raise ValueError(f"{ep.nombre} no tiene estilo todavía: dale uno en su pestaña Estilo.")
        final = est.guardar_como(self.cfg_de(ep), self.archivo_seguro(grupo, archivo), destino)
        return {"ok": True, "archivo": final.name, "episodio": ep.nombre}

    def estudio_olvidar_error(self, clave: str) -> dict:
        self.gestor.olvidar_error("estudio", clave)
        return {"ok": True}

    # -- estilo ------------------------------------------------------------
    @staticmethod
    def _version(ruta: Path) -> str:
        try:
            st = ruta.stat()
            return f"{int(st.st_mtime * 1000)}-{st.st_size}"
        except OSError:
            return ""

    def estilo(self, nombre: str) -> dict:
        """El estilo de un episodio: sus bloques y sus referencias."""
        ep = self.episodio(nombre)
        if not ep.tiene_estilo:
            return {"nombre": ep.nombre, "sin_estilo": True, "con_estilo": self._con_estilo(ep.nombre),
                    "estilo_base": tiene_estilo(self.cfg.raiz), "estilos_canal": self.estilos_canal(),
                    "carpeta": str(ep.carpeta), "firma": "sin estilo"}
        if ep.es_ejercicios:
            d = canal_ejercicios.estilo_para_la_web(ep, self.cfg)
            return {"nombre": ep.nombre, "carpeta": str(ep.carpeta), "grupos": {"refs": f"refs:{ep.nombre}"}, **d,
                    "firma": f"ejercicios|{d['fecha']}|{self._version(ep.carpeta / canal_ejercicios.ARCHIVO_ESTILO)}"
                             f"|{[(r['archivo'], r['existe']) for r in d['referencias']]}"}
        cfg = self.cfg_de(ep)
        b = bloques_de(cfg)
        estilo = []
        if cfg.carpeta_estilo.exists():
            estilo = sorted(p.name for p in cfg.carpeta_estilo.iterdir() if p.suffix.lower() in EXTENSIONES_IMAGEN)
        versiones = {p.name: self._version(p) for p in (cfg.gus_maestra, cfg.gus_hoja, cfg.fernando) if p.exists()}
        versiones.update({e: self._version(cfg.carpeta_estilo / e) for e in estilo})
        elementos = []
        for el in b.elementos:
            ruta = cfg.imagen_elemento(el.id)
            if ruta is not None:
                versiones[f"elementos/{ruta.name}"] = self._version(ruta)
            elementos.append({
                "id": el.id, "nombre": el.nombre, "tipo": el.tipo, "palabras": el.palabras, "texto": el.texto,
                "prompt": el.prompt, "formato": el.formato, "archivo": ruta.name if ruta else None,
                "v": self._version(ruta) if ruta else "",
            })
        return {
            "nombre": ep.nombre,
            "carpeta": str(ep.carpeta),
            "grupos": {g: f"{g}:{ep.nombre}" for g in ("refs", "estilo", "elementos")},
            "archivo": str(b.ruta),
            "fecha_guia": b.fecha_guia,
            "bloques": b.bloques,
            "plantillas": b.plantillas,
            "fondo_por_modo": b.fondo_por_modo,
            "biblioteca": b.biblioteca,
            "deteccion": b.deteccion,
            "extra": b.extra,
            "correcciones": b.correcciones,
            "propuestas": b.propuestas,
            "elementos": elementos,
            "crear": b.crear,
            "refs": {
                "gus_maestra": cfg.gus_maestra.name if cfg.gus_maestra.exists() else None,
                "gus_hoja": cfg.gus_hoja.name if cfg.gus_hoja.exists() else None,
                "adjuntar_hoja": cfg.adjuntar_hoja_de_vistas,
                "fernando": cfg.fernando.name if cfg.fernando.exists() else None,
                "estilo": estilo,
                "estilo_en_uso": estilo[: cfg.max_referencias_estilo],
                "versiones": versiones,
            },
            "firma": f"{b.fecha_guia}|{sorted(versiones.items())}|{self._version(b.ruta)}",
        }

    def comprobar(self, nombre: str, texto: str) -> dict:
        b = bloques_de(self.cfg_de(self.episodio(nombre)))
        return {"resultado": [{"nombre": n, "estado": e} for n, e in comprobar_guia(texto, b)]}

    # -- juez (canales de ejercicios) ----------------------------------------
    def juez(self, nombre: str) -> dict:
        ep = self.episodio(nombre)
        if not ep.es_ejercicios:
            raise ValueError("El juez es de los canales de ejercicios (ComfyUI).")
        d = canal_ejercicios.informe(ep)
        estado = ep.leer_estado()
        return {"nombre": ep.nombre, **d, "carpeta": str(canal_ejercicios.carpeta_juez(ep)),
                "en_uso": {f.id: (a.name if (a := ep.actual(f.id, estado)) else None) for f in ep.filas if f.es_generable}}

    def juez_veredicto(self, nombre: str, archivo: str, veredicto: str) -> dict:
        return {"ok": True, "acuerdo": canal_ejercicios.poner_veredicto(self.episodio(nombre), archivo, veredicto)}

    def juez_usar(self, nombre: str, id_: str, archivo: str) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        if self.gestor.ocupado(ep.nombre, fila.id):
            raise ValueError(f"{fila.id} se está generando: espera a que termine.")
        tenia = bool(ep.versiones(fila.id))
        ruta = canal_ejercicios.usar_candidata(ep, self.cfg, fila.id, archivo)
        if tenia:
            ep.marcar_redo(fila.id)
        return {"ok": True, "archivo": ruta.name}

    # -- ajustes -----------------------------------------------------------
    def ajustes(self) -> dict:
        return {
            "modelo": self.cfg.modelo, "tamano": self.cfg.tamano, "paralelo": self.cfg.paralelo,
            "razonamiento": self.cfg.razonamiento, "adjuntar_hoja_de_vistas": self.cfg.adjuntar_hoja_de_vistas,
            "modelos": list(MODELOS_CONOCIDOS), "tamanos": list(TAMANOS_VALIDOS),
            "clave": {"hay": bool(clave_actual()), "oculta": clave_oculta(clave_actual())},
            "precios": POR_IMAGEN, "fecha_precios": FECHA_PRECIOS, "version": VERSION,
            "moneda": moneda.para_la_web(self.cfg), "monedas": {"EUR": "Euros (cambio del BCE)", "USD": "Dólares"},
            "carpeta": str(self.cfg.raiz),
            "comfy_url": self.cfg.comfy_url,
        }

    def guardar_ajustes(self, datos: dict) -> dict:
        nuevo = cargar_config(raiz=self.cfg.raiz)
        nuevo.modelo = str(datos.get("modelo", nuevo.modelo)).strip()
        nuevo.tamano = str(datos.get("tamano", nuevo.tamano))
        nuevo.paralelo = int(datos.get("paralelo", nuevo.paralelo))
        nuevo.razonamiento = str(datos.get("razonamiento", nuevo.razonamiento))
        nuevo.adjuntar_hoja_de_vistas = bool(datos.get("adjuntar_hoja_de_vistas", nuevo.adjuntar_hoja_de_vistas))
        nuevo.moneda = str(datos.get("moneda", nuevo.moneda))
        nuevo.comfy_url = str(datos.get("comfy_url", nuevo.comfy_url)).strip() or nuevo.comfy_url
        errores = nuevo.validar()
        if errores:
            raise ValueError(" ".join(errores))
        guardar_config(nuevo)
        self.cfg = nuevo
        self.gestor.ajustar(nuevo.paralelo)
        return {"ok": True}

    def ajustar_gasto(self, datos: dict) -> dict:
        if datos.get("quitar"):
            moneda.quitar_ajuste(self.cfg)
            return {"ok": True}
        texto = str(datos.get("gastado", "")).strip().replace("€", "").replace("$", "").replace(" ", "")
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            gastado = float(texto)
        except ValueError:
            raise ValueError("Escribe solo la cifra, por ejemplo 16,98.") from None
        calculado = gasto.resumen(self.cfg)["total_usd"]
        codigo = self.cfg.moneda if self.cfg.moneda in moneda.SIMBOLOS else "EUR"
        return {"ok": True, "ajuste": moneda.ajustar_con_saldo(self.cfg, gastado, calculado, codigo)}

    def guardar_clave(self, clave: str) -> dict:
        guardar_clave(clave, self.cfg.ruta_env)
        with self._cerrojo:
            self._cliente = self._cliente_fijo
        return {"ok": True, "oculta": clave_oculta(clave_actual())}

    def comprobar_clave(self) -> dict:
        """Gratis: pregunta a la API por el modelo configurado (valida clave, conexión y nombre del modelo)."""
        cliente = self.cliente()
        if not hasattr(cliente, "modelo"):
            return {"ok": True, "mensaje": "Cliente de prueba: no se comprueba."}
        try:
            datos = cliente.modelo(self.cfg.modelo)
        except ErrorAPI as exc:
            if exc.code in (400, 401, 403):
                raise ValueError(f"La API rechaza la clave ({exc.code}). Revisa que esté bien copiada y que el proyecto tenga la API de Gemini activada.")
            if exc.code == 404:
                raise ValueError(f"La clave funciona, pero la API no encuentra el modelo «{self.cfg.modelo}». Cámbialo aquí abajo.")
            raise ValueError(f"La API responde con un error: {exc}")
        except (ConnectionError, TimeoutError) as exc:
            raise ValueError(f"{exc}. Revisa la conexión a internet.")
        nombre = datos.get("displayName") or datos.get("name") or self.cfg.modelo
        return {"ok": True, "mensaje": f"Clave válida y modelo disponible: {nombre}. Para generar imágenes, el proyecto "
                                       "de la clave tiene que tener la facturación activada (el nivel gratuito no las permite)."}


# --------------------------------------------------------------------------
def _abrir_en_explorador(carpeta: Path) -> None:
    if sys.platform == "win32":
        os.startfile(carpeta)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(carpeta)])
    else:
        subprocess.Popen(["xdg-open", str(carpeta)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def crear_manejador(app: App):
    rutas_post = {
        "/api/episodios/nuevo": lambda d: app.nuevo_episodio(d.get("nombre", ""), d.get("archivo", ""), d.get("texto", ""),
                                                             d.get("canal", ""), d.get("titulo", ""), d.get("estilo_de", "")),
        "/api/ajustes": lambda d: app.guardar_ajustes(d),
        "/api/clave": lambda d: app.guardar_clave(d.get("clave", "")),
        "/api/ajuste-gasto": lambda d: app.ajustar_gasto(d),
        "/api/probar-clave": lambda d: app.probar_clave(),
        "/api/comprobar-clave": lambda d: app.comprobar_clave(),
        "/api/estudio/subir": lambda d: app.estudio_subir(d.get("nombre", "imagen"), d.get("datos", "")),
        "/api/estudio/generar": lambda d: app.estudio_generar(d),
        "/api/estudio/guardar-como": lambda d: app.estudio_guardar_como(d.get("grupo", ""), d.get("archivo", ""), d.get("destino", ""),
                                                                        d.get("episodio", "")),
        "/api/estudio/olvidar": lambda d: app.estudio_olvidar_error(d.get("clave", "")),
        "/api/comfy": lambda d: app.comfy_vivo(d.get("url")),
    }
    acciones_ep = {
        "generar": lambda n, d: app.generar_todo(n, d.get("ids")),
        "parar": lambda n, d: app.parar(n),
        "banco": lambda n, d: app.banco_ep(n, d.get("ids")),
        "lotes": lambda n, d: app.generar_por_lotes(n, d.get("ids"), d.get("cuantas")),
        "lote-comprobar": lambda n, d: app.comprobar_lotes_ya(n),
        "lote-cancelar": lambda n, d: app.cancelar_lote(n, d["lote"]),
        "lote-visto": lambda n, d: app.lote_visto(n, d["lote"]),
        "aprobar": lambda n, d: app.aprobar(n, d["id"]),
        "desaprobar": lambda n, d: app.desaprobar(n, d["id"]),
        "regenerar": lambda n, d: app.una(n, d["id"], "regenerar", {"extra": d.get("extra", "")}),
        "prompt": lambda n, d: app.una(n, d["id"], "regenerar", {"prompt": d.get("prompt", "")}),
        "subir": lambda n, d: app.subir(n, d["id"], d.get("nombre", ""), d.get("datos", "")),
        "corregir": lambda n, d: app.una(n, d["id"], "corregir", {"instruccion": d.get("instruccion", ""), "base": d.get("base")}),
        "zona": lambda n, d: app.una(n, d["id"], "zona", {"instruccion": d.get("instruccion", ""), "base": d.get("base"),
                                                          "caja": d.get("caja"), "referencia_datos": d.get("referencia")}),
        "reintentar": lambda n, d: app.reintentar(n, d["id"]),
        "usar": lambda n, d: app.usar(n, d["id"], d["archivo"]),
        "estilo": lambda n, d: app.usar_como_estilo(n, d.get("grupo") or n, d["archivo"]),
        "fernando": lambda n, d: app.usar_como_fernando(n, d.get("grupo") or n, d["archivo"]),
        "sinfondo": lambda n, d: app.quitar_fondo(n, d["archivo"]),
        "exportar": lambda n, d: app.exportar(n),
        "abrir": lambda n, d: app.abrir(n, d.get("cual", "carpeta")),
        "datos": lambda n, d: app.datos_ep(n, d.get("canal", ""), d.get("titulo", "")),
        "borrar": lambda n, d: app.borrar_episodio(n, d.get("confirmacion", "")),
        "copiar-estilo": lambda n, d: app.copiar_estilo_ep(n, d.get("desde", "")),
        "estilo-quitar": lambda n, d: app.quitar_estilo(n, d["archivo"]),
        "estilo-comprobar": lambda n, d: app.comprobar(n, d.get("texto", "")),
        "lab-prompt": lambda n, d: app.lab_prompt(n, d.get("modo", "escena"), d.get("fondo_hex", "#D5E8C8"), d.get("escena_en", ""),
                                                  d.get("extra", ""), d.get("fila")),
        "lab-generar": lambda n, d: app.lab_generar(n, d.get("modo", "escena"), d.get("fondo_hex", "#D5E8C8"), d.get("escena_en", ""),
                                                    d.get("extra", ""), d.get("tamano", "1K"), d.get("fila")),
        "lab-al-episodio": lambda n, d: app.lab_al_episodio(n, d.get("grupo", ""), d["archivo"]),
        "juez-veredicto": lambda n, d: app.juez_veredicto(n, d["archivo"], d.get("veredicto", "")),
        "juez-usar": lambda n, d: app.juez_usar(n, d["id"], d["archivo"]),
        "biblioteca": lambda n, d: app.a_biblioteca(n, d["id"]),
    }

    class Manejador(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True  # sin esto, cada respuesta puede esperar a Windows unos milisegundos de más

        def log_message(self, *args):
            pass

        def _responder(self, codigo, cuerpo: bytes, tipo: str, cache: bool = False):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
            self.end_headers()
            try:
                self.wfile.write(cuerpo)
            except CORTES_DEL_NAVEGADOR:
                self.close_connection = True  # el navegador ya no espera esta respuesta (recargó o cerró)

        def _json(self, datos, codigo=HTTPStatus.OK):
            self._responder(codigo, json.dumps(datos, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _errores(self, funcion):
            try:
                funcion()
            except FaltanAprobaciones as exc:
                self._json({"error": str(exc), "faltan": exc.faltan}, HTTPStatus.CONFLICT)
            except (ValueError, KeyError, FileNotFoundError, ErrorFatal, ErrorCSV, ErrorBloques) as exc:
                texto = str(exc) if not isinstance(exc, KeyError) else f"Falta {exc}"
                codigo = HTTPStatus.NOT_FOUND if isinstance(exc, FileNotFoundError) else HTTPStatus.BAD_REQUEST
                self._json({"error": texto.strip("'\"")}, codigo)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                self._json({"error": f"{type(exc).__name__}: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_GET(self):  # noqa: N802
            ruta = unquote(urlparse(self.path).path)

            def responder():
                if ruta in ("/", "/index.html"):
                    self._responder(HTTPStatus.OK, PLANTILLA.read_bytes(), "text/html; charset=utf-8")
                elif ruta == "/api/hola":
                    self._json({"app": IDENTIDAD, "version": VERSION, "huella": HUELLA})
                elif ruta == "/api/inicio":
                    self._json(app.inicio())
                elif ruta.startswith("/api/ep/"):
                    nombre, _, que = ruta[len("/api/ep/"):].strip("/").partition("/")
                    if que == "lab":
                        self._json(app.laboratorio(nombre))
                    elif que == "estilo":
                        self._json(app.estilo(nombre))
                    elif que == "juez":
                        self._json(app.juez(nombre))
                    elif not que:
                        self._json(app.estado_ep(nombre))
                    else:
                        raise FileNotFoundError(ruta)
                elif ruta == "/api/estudio":
                    self._json(app.estudio())
                elif ruta == "/api/ajustes":
                    self._json(app.ajustes())
                elif ruta.startswith(("/img/", "/mini/")):
                    _, tipo, grupo, archivo = ruta.split("/", 3)
                    p = app.archivo_seguro(grupo, archivo)
                    # las referencias se sustituyen con el mismo nombre (y llevan ?v=)
                    fija = grupo.partition(":")[0] not in ("refs", "estilo", "elementos", "cand")
                    if tipo == "mini":
                        datos, mime = app.miniatura(p)
                        self._responder(HTTPStatus.OK, datos, mime, cache=fija)
                    else:
                        self._responder(HTTPStatus.OK, p.read_bytes(), TIPOS[p.suffix.lower()], cache=fija)
                else:
                    raise FileNotFoundError(ruta)

            self._errores(responder)

        def _peticion_propia(self) -> bool:
            """Solo acepta órdenes de la propia web: otra página abierta en el navegador
            no puede añadir la cabecera X-21DaysIn sin permiso (CORS), y el Host tiene
            que ser local (evita el «DNS rebinding»)."""
            host = (self.headers.get("Host") or "").split(":")[0].strip("[]").lower()
            return self.headers.get(CABECERA) == "1" and host in ("127.0.0.1", "localhost", "::1")

        def do_OPTIONS(self):  # noqa: N802 — sin CORS: el navegador bloquea a otras páginas
            self._responder(HTTPStatus.FORBIDDEN, b"", "text/plain")

        def do_POST(self):  # noqa: N802
            ruta = urlparse(self.path).path
            if not self._peticion_propia():
                self._json({"error": "Petición rechazada: solo se aceptan órdenes desde la propia web."}, HTTPStatus.FORBIDDEN)
                return
            if ruta == "/api/apagar":
                self._json({"ok": True, "huella": HUELLA})
                servidor = self.server

                def apagar():
                    servidor.shutdown()
                    servidor.server_close()

                threading.Thread(target=apagar, daemon=True).start()
                return

            def responder():
                largo = int(self.headers.get("Content-Length") or 0)
                if largo > 40 * 1024 * 1024:
                    raise ValueError("La petición es demasiado grande (máximo 25 MB por imagen).")
                datos = json.loads(self.rfile.read(largo) or b"{}") if largo else {}
                if ruta in rutas_post:
                    self._json(rutas_post[ruta](datos))
                    return
                partes = ruta.strip("/").split("/")
                if len(partes) == 4 and partes[:2] == ["api", "ep"] and partes[3] in acciones_ep:
                    self._json(acciones_ep[partes[3]](partes[2], datos))
                    return
                raise FileNotFoundError(ruta)

            self._errores(responder)

    return Manejador


class VersionAnteriorAbierta(Exception):
    pass


class ServidorWeb(ThreadingHTTPServer):
    """En Windows, Python deja por defecto que dos programas ocupen el mismo puerto
    (SO_REUSEADDR) y el navegador acaba hablando con el viejo. Aquí el puerto es exclusivo."""

    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"

    def handle_error(self, request, client_address):
        # Si el navegador corta la conexión (recarga, cierra la pestaña…), no es un error del programa.
        if isinstance(sys.exc_info()[1], CORTES_DEL_NAVEGADOR):
            return
        super().handle_error(request, client_address)

    def server_bind(self):
        import socket

        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def quien_hay(puerto: int) -> dict | None:
    """Lo que responde el programa que ya ocupa el puerto (o None si no es este programa)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/hola", timeout=1.5) as r:
            datos = json.loads(r.read())
            return datos if datos.get("app") == IDENTIDAD else None
    except Exception:  # noqa: BLE001
        return None


def ya_abierta(puerto: int) -> bool:
    return quien_hay(puerto) is not None


def _pedir_apagado(puerto: int) -> bool:
    req = urllib.request.Request(f"http://127.0.0.1:{puerto}/api/apagar", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json", CABECERA: "1"})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def servir(cfg: Config | None = None, puerto: int | None = None, abrir: bool = True, cliente=None,
           vigilar_cada_s: float | None = 300, **kwargs):
    """Arranca la web. Devuelve (servidor, url, app); si ya estaba abierta esta misma versión, (None, url, None).
    Cada «vigilar_cada_s» segundos mira los lotes enviados a Google (None: no los mira solo).

    Si en el puerto hay una versión anterior del programa (de otra ventana), le pide que
    se cierre y ocupa su sitio; si es tan antigua que no sabe cerrarse, lanza VersionAnteriorAbierta.
    """
    cfg = cfg or cargar_config()
    puerto = cfg.puerto if puerto is None else puerto
    app = App(cfg, cliente=cliente, **kwargs)
    url = f"http://127.0.0.1:{puerto}/"
    manejador = crear_manejador(app)
    try:
        servidor = ServidorWeb(("127.0.0.1", puerto), manejador)
    except OSError:
        otro = quien_hay(puerto)
        if otro is None:
            raise
        if otro.get("huella") == HUELLA:
            if abrir:
                webbrowser.open(url)
            return None, url, None
        aviso_viejo = VersionAnteriorAbierta(
            f"Hay una versión anterior del programa abierta (v{otro.get('version', '?')}) en otra ventana negra. "
            "Ciérrala (es la otra ventana negra del programa) y vuelve a abrir imagenes.bat."
        )
        if not _pedir_apagado(puerto):
            raise aviso_viejo
        servidor = None
        for _ in range(60):  # espera a que la otra suelte el puerto
            time.sleep(0.1)
            try:
                servidor = ServidorWeb(("127.0.0.1", puerto), manejador)
                break
            except OSError:
                continue
        if servidor is None:
            raise aviso_viejo
    servidor.daemon_threads = True
    url = f"http://127.0.0.1:{servidor.server_address[1]}/"
    if vigilar_cada_s:
        app.vigilar_lotes(vigilar_cada_s)
    if abrir:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    return servidor, url, app
