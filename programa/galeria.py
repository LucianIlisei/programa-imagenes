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
    EXTENSIONES_IMAGEN, analizar_nombre, escribir_json, leer_json, registrar_error, registro_de, siguiente_variante, sin_fondo_de,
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
    Episodio, abrir_episodio, crear_episodio, listar_episodios, migrar_errores_estudio, migrar_v01, nombre_valido,
)
from .escenas import ErrorCSV
from .exportar import FaltanAprobaciones, exportar, faltan_por_aprobar
from .gemini import ErrorAPI, ErrorFatal, crear_cliente
from .generar import (
    FORMATO_POR_MODO,
    bloques_de,
    contexto_lab,
    corregir_escena,
    generar_escena,
    generar_prueba,
    subir_escena,
    montar_lab,
    plan,
    por_generar,
)
from . import gasto, moneda
from .precios import FECHA_PRECIOS, POR_IMAGEN, coste_de, precio_imagen
from .prompts import ErrorBloques, comprobar_guia
from .trabajos import Gestor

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
LAB = "laboratorio"
PRUEBA_CLAVE = ("primer_plano", "#D5E8C8", "Gus facing the viewer with his deadpan worried face")


def _redondear(v: float | None) -> float | None:
    return None if v is None else round(v, 4)


class App:
    def __init__(self, cfg: Config | None = None, cliente=None, aviso=print, dormir=time.sleep, abrir_carpeta=None):
        self.cfg = cfg or cargar_config()
        self._cliente_fijo = cliente
        self._cliente = cliente
        self.aviso = aviso
        self.dormir = dormir
        self._abrir_carpeta = abrir_carpeta or _abrir_en_explorador
        self._cerrojo = threading.Lock()
        self._ultimos: dict[tuple[str, str], tuple[str, dict]] = {}
        self.gestor = Gestor(self.cfg.paralelo, aviso=aviso, registrar=self._registrar)
        self.migracion = migrar_v01(self.cfg) + migrar_errores_estudio(self.cfg)
        self._abrir_url = None  # las pruebas lo cambian para no salir a internet
        moneda.actualizar_si_toca(self.cfg, aviso=self.aviso, abrir=self._abrir_url)

    # -- utilidades --------------------------------------------------------
    def _registrar(self, grupo: str, id_: str, error: str) -> None:
        if grupo == LAB:
            carpeta = self.cfg.carpeta_pruebas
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

    def episodio(self, nombre: str) -> Episodio:
        return abrir_episodio(self.cfg, nombre)

    def carpeta_de(self, grupo: str) -> Path:
        if grupo == "pruebas":
            return self.cfg.carpeta_pruebas
        if grupo == "estudio":
            return self.cfg.carpeta_estudio
        if grupo == "entradas":
            return self.cfg.carpeta_estudio / "entradas"
        if grupo == "estilo":
            return self.cfg.carpeta_estilo
        if grupo == "refs":
            return self.cfg.gus_maestra.parent
        if grupo == "elementos":
            return self.cfg.carpeta_elementos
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
        filas = filas if filas is not None else plan(ep, self.cfg)
        cuenta = {"generables": 0, "sin_imagen": 0, "espera": 0, "pendientes": 0, "aprobadas": 0, "no_se_genera": 0, "redo": 0}
        gastado = 0.0
        for f in filas:
            if not f["generable"]:
                cuenta["no_se_genera"] += 1
                continue
            cuenta["generables"] += 1
            clave = {"sin_imagen": "sin_imagen", "espera": "espera", "pendiente": "pendientes", "aprobada": "aprobadas"}[f["estado"]]
            cuenta[clave] += 1
            cuenta["redo"] = cuenta.get("redo", 0) + (1 if f.get("redo") else 0)
            for v in f["versiones"]:
                meta = leer_json(registro_de(ep.imagenes / v["archivo"]))
                if not str(meta.get("origen", "")).startswith("laboratorio:"):  # ya contada en el Laboratorio
                    gastado += coste_de(meta)
        estado = ep.leer_estado()
        cuenta["gastado_usd"] = round(gastado, 2)
        cuenta["generacion"] = estado.get("generacion")
        cuenta["exportado"] = estado.get("exportado")
        return cuenta

    def inicio(self) -> dict:
        episodios = []
        for info in listar_episodios(self.cfg):
            d = dict(info)
            if not info["error"]:
                try:
                    ep = self.episodio(info["nombre"])
                    d.update(self.resumen_ep(ep), escenas=len(ep.filas), avisos=ep.avisos)
                except (ErrorCSV, ErrorBloques, ErrorFatal, ValueError, FileNotFoundError) as exc:
                    d["error"] = str(exc)
            d["en_marcha"] = self.gestor.activos().get(info["nombre"], 0)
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
            "migracion": self.migracion,
        }

    def nuevo_episodio(self, nombre: str, archivo: str, texto: str) -> dict:
        ep = crear_episodio(self.cfg, nombre, archivo, texto)
        return {"ok": True, "nombre": ep.nombre, "csv": ep.csv.name, "escenas": len(ep.filas)}

    # -- episodio ----------------------------------------------------------
    def estado_ep(self, nombre: str) -> dict:
        ep = self.episodio(nombre)
        # Primero la cola y después las imágenes: si una termina entre medias, como mucho
        # se ve un momento «generando» de más, nunca «sin imagen» y sin nada en marcha.
        cola = self.gestor.de(ep.nombre)
        filas = plan(ep, self.cfg)
        del_guion = {pl.id: pl for pl in ep.guion if pl.es_ilustracion}
        for f in filas:
            f["trabajo"] = cola["trabajos"].get(f["id"])
            f["error"] = cola["errores"].get(f["id"])
            pl = del_guion.get(f["id"])
            f["audio"], f["plano"] = (pl.audio, pl.plano) if pl else ("", None)
        listos, espera = por_generar(filas)
        listos_libres = [i for i in listos if i not in cola["trabajos"]]
        precio = self.precio()
        # Lo que cuesta de verdad cada imagen (con las referencias y el razonamiento), si ya hay historial.
        precio_real = gasto.media_por_imagen(self.cfg, self.cfg.tamano)
        resumen = self.resumen_ep(ep, filas)
        return {
            "nombre": ep.nombre,
            "csv": ep.csv.name,
            "carpeta": str(ep.carpeta),
            "exportadas": str(ep.exportadas),
            "es_biblioteca": ep.es_biblioteca,
            "avisos": ep.avisos,
            "filas": filas,
            "guion": [{"plano": pl.plano, "id": pl.id, "tipo": pl.tipo, "imagen": pl.imagen, "audio": pl.audio, "seg": pl.seg}
                      for pl in ep.guion],
            "resumen": resumen,
            "por_generar": listos_libres,
            "en_espera": espera,
            "precio": precio,
            "coste_por_generar": _redondear((precio_real or precio) * (len(listos_libres) + len(espera))) if precio else None,
            "precio_real": _redondear(precio_real) if precio_real else None,
            "modelo": self.cfg.modelo,
            "tamano": self.cfg.tamano,
            "lote": cola["lote"],
            "correcciones": bloques_de(self.cfg).correcciones,
            "fecha_guia": bloques_de(self.cfg).fecha_guia,
            "faltan_por_aprobar": faltan_por_aprobar(ep),
            "moneda": moneda.para_la_web(self.cfg),
        }

    def _encargo(self, grupo: str, id_: str, accion: str, params: dict):
        self._ultimos[(grupo, id_)] = (accion, params)

        def hacer():
            ep = self.episodio(grupo)
            if accion == "corregir":
                corregir_escena(ep, self.cfg, self.cliente(), id_, params.get("instruccion", ""), params.get("base"),
                                aviso=self.aviso, dormir=self.dormir)
            else:
                generar_escena(ep, self.cfg, self.cliente(), id_, params.get("extra", ""), aviso=self.aviso, dormir=self.dormir,
                               prompt=params.get("prompt"))

        return hacer

    def generar_todo(self, nombre: str, ids: list[str] | None = None) -> dict:
        ep = self.episodio(nombre)
        self.cliente()  # falla ya si no hay clave o SDK
        filas = plan(ep, self.cfg)
        listos, espera = por_generar(filas)
        if ids:
            pedidos = {i.upper() for i in ids}
            listos = [i for i in listos if i in pedidos]
        encargos = [(i, "generar", self._encargo(ep.nombre, i, "generar", {})) for i in listos]
        n = self.gestor.lanzar_lote(ep.nombre, encargos)
        precio = self.precio()
        with ep.cambiar_estado() as e:
            historial = e.setdefault("aprobaciones", [])
            registro = {
                "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "escenas": n,
                "en_espera": len(espera),
                "coste_estimado_usd": _redondear(precio * (n + len(espera))) if precio else None,
                "modelo": self.cfg.modelo,
                "tamano": self.cfg.tamano,
            }
            historial.append(registro)
            e["generacion"] = {"aprobada": True, **registro}
        return {"ok": True, "encolados": n, "en_espera": espera}

    def parar(self, nombre: str) -> dict:
        return {"ok": True, "quitados": self.gestor.parar(nombre_valido(nombre))}

    def una(self, nombre: str, id_: str, accion: str, params: dict) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        if not fila.es_generable:
            raise ValueError(f"{fila.id} no se genera.")
        if accion == "corregir" and not (params.get("instruccion") or "").strip():
            raise ValueError("Escribe qué hay que cambiar.")
        if "prompt" in params and not (params.get("prompt") or "").strip():
            raise ValueError("El prompt está vacío.")
        if accion != "corregir":
            for antes in ep.esperas(fila):
                if ep.aprobada(antes) is None:
                    previa = ep.fila(antes)
                    que = "el entorno" if previa.es_entorno else "el elemento" if previa.es_elemento else "la escena"
                    raise ValueError(f"{fila.id} necesita {que} {antes}: apruébalo antes.")
        self.cliente()
        rehacer = accion in ("corregir", "regenerar") and bool(ep.versiones(fila.id))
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
        tenia = bool(ep.versiones(fila.id))
        ruta, aviso = subir_escena(ep, self.cfg, fila.id, archivo, datos)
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
        # Escenas que esperaban a esta (las «same shot as E01-060» y las que pasan en
        # este entorno): si ya aprobaste generar el episodio, se encargan solas.
        siguientes = []
        estado = ep.leer_estado()
        if (estado.get("generacion") or {}).get("aprobada"):
            for otra in ep.filas:
                esperas = ep.esperas(otra)
                if (otra.es_generable and fila.id in esperas and not ep.versiones(otra.id)
                        and all(ep.aprobada(x, estado) is not None for x in esperas)
                        and not self.gestor.ocupado(ep.nombre, otra.id)):
                    if clave_actual() or self._cliente_fijo is not None:
                        self.gestor.lanzar_lote(ep.nombre, [(otra.id, "generar", self._encargo(ep.nombre, otra.id, "generar", {}))])
                        siguientes.append(otra.id)
        return {"ok": True, "siguientes": siguientes}

    def desaprobar(self, nombre: str, id_: str) -> dict:
        ep = self.episodio(nombre)
        ep.desaprobar(ep.fila(id_).id)
        return {"ok": True}

    def usar(self, nombre: str, id_: str, archivo: str) -> dict:
        ep = self.episodio(nombre)
        fila = ep.fila(id_)
        ruta = self.archivo_seguro(ep.nombre, archivo)
        info = analizar_nombre(ruta.name)
        if not info or info[0] != fila.id:
            raise ValueError(f"{ruta.name} no es una imagen de {fila.id}.")
        ep.usar(fila.id, ruta.name)
        return {"ok": True}

    def usar_como_estilo(self, grupo: str, archivo: str) -> dict:
        ruta = self.archivo_seguro(grupo, archivo)
        carpeta = self.cfg.carpeta_estilo
        carpeta.mkdir(parents=True, exist_ok=True)
        destino = carpeta / f"{grupo}-{ruta.name}"
        shutil.copyfile(ruta, destino)
        return {"ok": True, "destino": destino.name}

    def quitar_estilo(self, archivo: str) -> dict:
        ruta = self.archivo_seguro("estilo", archivo)
        ruta.unlink()
        return {"ok": True}

    def usar_como_fernando(self, grupo: str, archivo: str) -> dict:
        ruta = self.archivo_seguro(grupo, archivo)
        origen = sin_fondo_de(ruta) if sin_fondo_de(ruta).exists() else ruta
        from PIL import Image

        destino = self.cfg.fernando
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
        carpeta = {"exportadas": ep.exportadas, "imagenes": ep.imagenes}.get(cual, ep.carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        self._abrir_carpeta(carpeta)
        return {"ok": True, "carpeta": str(carpeta)}

    # -- laboratorio -------------------------------------------------------
    def _contexto_lab(self, fila: dict | None):
        """Una fila de un episodio cargada en el Laboratorio ({"ep": "ep01", "id": "E01-047"})."""
        if not fila or not fila.get("ep") or not fila.get("id"):
            return None
        return contexto_lab(self.episodio(fila["ep"]), self.cfg, str(fila["id"]).upper(), bloques_de(self.cfg))

    def lab_prompt(self, modo: str, fondo_hex: str, escena_en: str, extra: str = "", fila: dict | None = None) -> dict:
        ctx = self._contexto_lab(fila)
        m = montar_lab(self.cfg, modo, escena_en, fondo_hex, extra, bloques_de(self.cfg), ctx)
        return {"prompt": m.prompt, "bloques": m.bloques, "referencias": m.previstas, "avisos": m.avisos,
                "cuenta": m.cuenta, "formato": FORMATO_POR_MODO.get(modo, self.cfg.formato)}

    def lab_generar(self, modo: str, fondo_hex: str, escena_en: str, extra: str = "", tamano: str = "1K",
                    fila: dict | None = None) -> dict:
        if tamano not in TAMANOS_VALIDOS:
            raise ValueError("Resolución no válida.")
        self.lab_prompt(modo, fondo_hex, escena_en, extra, fila)  # valida antes de encargar
        self.cliente()
        clave = f"P{int(time.time() * 1000)}"

        def hacer():
            ctx = self._contexto_lab(fila)  # al generar, por si entretanto se ha aprobado algo
            generar_prueba(self.cfg, self.cliente(), modo, fondo_hex, escena_en, extra, tamano, aviso=self.aviso,
                           dormir=self.dormir, ctx=ctx)

        self.gestor.encargar(LAB, clave, "prueba", hacer)
        return {"ok": True, "trabajo": clave}

    def probar_clave(self) -> dict:
        modo, fondo, escena = PRUEBA_CLAVE
        return self.lab_generar(modo, fondo, escena, "", "1K")

    def laboratorio(self) -> dict:
        carpeta = self.cfg.carpeta_pruebas
        pruebas = []
        if carpeta.exists():
            for p in sorted((p for p in carpeta.iterdir() if p.suffix.lower() in EXTENSIONES_IMAGEN and not p.stem.endswith("_sinfondo")),
                            key=lambda p: p.stat().st_mtime, reverse=True)[:40]:
                meta = leer_json(registro_de(p))
                pruebas.append({
                    "archivo": p.name, "fecha": meta.get("fecha", ""), "modo": meta.get("modo", ""),
                    "fondo_hex": meta.get("fondo_hex", ""), "escena_en": meta.get("escena_en", ""),
                    "extra": meta.get("extra", ""), "prompt": meta.get("prompt", ""),
                    "referencias": meta.get("referencias", []), "tamano": (meta.get("formato_respuesta") or {}).get("image_size", ""),
                    "segundos": meta.get("segundos"), "modelo": meta.get("modelo", ""), "texto_modelo": meta.get("texto_modelo", ""),
                    "fila": meta.get("fila"), "en_episodio": meta.get("en_episodio"),
                    "formato": (meta.get("formato_respuesta") or {}).get("aspect_ratio", ""),
                })
        cola = self.gestor.de(LAB)
        b = bloques_de(self.cfg)
        episodios = self._filas_para_lab()
        referencias = {(e["nombre"], f["id"]) for e in episodios for f in e["filas"] if f["referencia"]}
        for prueba in pruebas:
            ep_id = (prueba.get("fila") or "").split("/", 1)
            prueba["al_episodio"] = len(ep_id) == 2 and tuple(ep_id) in referencias
        return {
            "episodios": episodios,
            "pruebas": pruebas,
            "trabajos": cola["trabajos"],
            "errores": cola["errores"],
            "paleta": b.paleta,
            "precios": {t: precio_imagen(self.cfg.modelo, t) for t in TAMANOS_VALIDOS},
            "moneda": moneda.para_la_web(self.cfg),
        }

    def _filas_para_lab(self) -> list[dict]:
        """Filas de cada episodio que se pueden probar en el Laboratorio (las que no son correcciones de otra)."""
        salida = []
        for info in listar_episodios(self.cfg):
            if info["error"] or info["nombre"].lower() == "biblioteca":
                continue
            try:
                ep = self.episodio(info["nombre"])
            except Exception:  # noqa: BLE001 — un CSV roto no rompe el Laboratorio
                continue
            filas = [{"id": f.id, "modo": f.modo, "fondo_hex": f.fondo_hex, "escena_en": f.escena_en, "en_edicion": f.en_edicion,
                      "entorno": f.entorno, "elementos": f.elementos, "referencia": f.es_referencia}
                     for f in ep.filas if f.es_generable and not ep.dependencia(f)]
            salida.append({"nombre": ep.nombre, "filas": filas})
        return salida

    def lab_al_episodio(self, archivo: str) -> dict:
        """Una prueba del Laboratorio de un entorno o un elemento del episodio pasa a ser su
        imagen aprobada en el episodio (así no hay que volver a generarla)."""
        ruta = self.archivo_seguro("pruebas", archivo)
        meta = leer_json(registro_de(ruta))
        ep_nombre, _, id_ = (meta.get("fila") or "").partition("/")
        if not id_:
            raise ValueError("Esta prueba no se hizo desde una fila de un episodio.")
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
        refs = []
        for clave, (_, etiqueta) in est.DESTINOS.items():
            ruta = getattr(self.cfg, clave)
            if ruta.exists():
                refs.append({"grupo": "refs", "archivo": ruta.name, "etiqueta": etiqueta, "v": self._version(ruta)})
        for el in bloques_de(self.cfg).elementos:
            ruta = self.cfg.imagen_elemento(el.id)
            if ruta is not None:
                refs.append({"grupo": "elementos", "archivo": ruta.name, "etiqueta": el.nombre, "v": self._version(ruta)})
        if self.cfg.carpeta_estilo.exists():
            for p in sorted(self.cfg.carpeta_estilo.iterdir()):
                if p.suffix.lower() in EXTENSIONES_IMAGEN:
                    refs.append({"grupo": "estilo", "archivo": p.name, "etiqueta": f"Estilo: {p.stem}", "v": self._version(p)})
        return {
            "resultados": resultados, "entradas": entradas, "refs": refs,
            "trabajos": cola["trabajos"], "errores": cola["errores"],
            "formatos": list(est.FORMATOS), "tamanos": list(est.TAMANOS),
            "precios": {t: precio_imagen(self.cfg.modelo, t) for t in est.TAMANOS},
            "estilo_canal": bloques_de(self.cfg).bloques["style"],
            "textos": {"editar": est.TEXTO_EDITAR, "mantener": est.TEXTO_MANTENER},
            "destinos": est.destinos(self.cfg),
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
            grupo = a.get("grupo", "")
            if grupo not in ("entradas", "estudio", "refs", "estilo", "pruebas", "elementos"):
                raise ValueError(f"No puedo adjuntar imágenes de «{grupo}».")
            adjuntos.append((grupo, self.archivo_seguro(grupo, a.get("archivo", ""))))
        siguiendo = self.archivo_seguro("estudio", datos["siguiendo"]) if datos.get("siguiendo") else None
        opciones = dict(
            prompt=str(datos.get("prompt", "")), adjuntos=adjuntos, formato=str(datos.get("formato", "16:9")),
            tamano=str(datos.get("tamano", "1K")), editar=bool(datos.get("editar")), mantener=bool(datos.get("mantener", True)),
            estilo_canal=bool(datos.get("estilo_canal")), siguiendo=siguiendo,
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

    def estudio_guardar_como(self, grupo: str, archivo: str, destino: str) -> dict:
        from . import estudio as est

        if grupo not in ("estudio", "entradas", "pruebas"):
            raise ValueError("Solo se guardan imágenes del Estudio o del Laboratorio.")
        final = est.guardar_como(self.cfg, self.archivo_seguro(grupo, archivo), destino)
        return {"ok": True, "archivo": final.name}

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

    def estilo(self) -> dict:
        b = bloques_de(self.cfg)
        estilo = []
        if self.cfg.carpeta_estilo.exists():
            estilo = sorted(p.name for p in self.cfg.carpeta_estilo.iterdir() if p.suffix.lower() in EXTENSIONES_IMAGEN)
        versiones = {p.name: self._version(p) for p in (self.cfg.gus_maestra, self.cfg.gus_hoja, self.cfg.fernando) if p.exists()}
        versiones.update({e: self._version(self.cfg.carpeta_estilo / e) for e in estilo})
        elementos = []
        for el in b.elementos:
            ruta = self.cfg.imagen_elemento(el.id)
            if ruta is not None:
                versiones[f"elementos/{ruta.name}"] = self._version(ruta)
            elementos.append({
                "id": el.id, "nombre": el.nombre, "tipo": el.tipo, "palabras": el.palabras, "texto": el.texto,
                "prompt": el.prompt, "formato": el.formato, "archivo": ruta.name if ruta else None,
                "v": self._version(ruta) if ruta else "",
            })
        return {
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
                "gus_maestra": self.cfg.gus_maestra.name if self.cfg.gus_maestra.exists() else None,
                "gus_hoja": self.cfg.gus_hoja.name if self.cfg.gus_hoja.exists() else None,
                "adjuntar_hoja": self.cfg.adjuntar_hoja_de_vistas,
                "fernando": self.cfg.fernando.name if self.cfg.fernando.exists() else None,
                "estilo": estilo,
                "estilo_en_uso": estilo[: self.cfg.max_referencias_estilo],
                "versiones": versiones,
            },
            "firma": f"{b.fecha_guia}|{sorted(versiones.items())}|{self._version(b.ruta)}",
        }

    def comprobar(self, texto: str) -> dict:
        return {"resultado": [{"nombre": n, "estado": e} for n, e in comprobar_guia(texto, bloques_de(self.cfg))]}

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
        }

    def guardar_ajustes(self, datos: dict) -> dict:
        nuevo = cargar_config(raiz=self.cfg.raiz)
        nuevo.modelo = str(datos.get("modelo", nuevo.modelo)).strip()
        nuevo.tamano = str(datos.get("tamano", nuevo.tamano))
        nuevo.paralelo = int(datos.get("paralelo", nuevo.paralelo))
        nuevo.razonamiento = str(datos.get("razonamiento", nuevo.razonamiento))
        nuevo.adjuntar_hoja_de_vistas = bool(datos.get("adjuntar_hoja_de_vistas", nuevo.adjuntar_hoja_de_vistas))
        nuevo.moneda = str(datos.get("moneda", nuevo.moneda))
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
        "/api/episodios/nuevo": lambda d: app.nuevo_episodio(d.get("nombre", ""), d.get("archivo", ""), d.get("texto", "")),
        "/api/lab/prompt": lambda d: app.lab_prompt(d.get("modo", "escena"), d.get("fondo_hex", "#D5E8C8"), d.get("escena_en", ""), d.get("extra", ""), d.get("fila")),
        "/api/lab/generar": lambda d: app.lab_generar(d.get("modo", "escena"), d.get("fondo_hex", "#D5E8C8"), d.get("escena_en", ""), d.get("extra", ""), d.get("tamano", "1K"), d.get("fila")),
        "/api/lab/al-episodio": lambda d: app.lab_al_episodio(d["archivo"]),
        "/api/lab/estilo": lambda d: app.usar_como_estilo("pruebas", d["archivo"]),
        "/api/lab/fernando": lambda d: app.usar_como_fernando("pruebas", d["archivo"]),
        "/api/lab/sinfondo": lambda d: app.quitar_fondo("pruebas", d["archivo"]),
        "/api/estilo/quitar": lambda d: app.quitar_estilo(d["archivo"]),
        "/api/estilo/comprobar": lambda d: app.comprobar(d.get("texto", "")),
        "/api/ajustes": lambda d: app.guardar_ajustes(d),
        "/api/clave": lambda d: app.guardar_clave(d.get("clave", "")),
        "/api/ajuste-gasto": lambda d: app.ajustar_gasto(d),
        "/api/probar-clave": lambda d: app.probar_clave(),
        "/api/comprobar-clave": lambda d: app.comprobar_clave(),
        "/api/estudio/subir": lambda d: app.estudio_subir(d.get("nombre", "imagen"), d.get("datos", "")),
        "/api/estudio/generar": lambda d: app.estudio_generar(d),
        "/api/estudio/guardar-como": lambda d: app.estudio_guardar_como(d.get("grupo", ""), d.get("archivo", ""), d.get("destino", "")),
        "/api/estudio/olvidar": lambda d: app.estudio_olvidar_error(d.get("clave", "")),
    }
    acciones_ep = {
        "generar": lambda n, d: app.generar_todo(n, d.get("ids")),
        "parar": lambda n, d: app.parar(n),
        "aprobar": lambda n, d: app.aprobar(n, d["id"]),
        "desaprobar": lambda n, d: app.desaprobar(n, d["id"]),
        "regenerar": lambda n, d: app.una(n, d["id"], "regenerar", {"extra": d.get("extra", "")}),
        "prompt": lambda n, d: app.una(n, d["id"], "regenerar", {"prompt": d.get("prompt", "")}),
        "subir": lambda n, d: app.subir(n, d["id"], d.get("nombre", ""), d.get("datos", "")),
        "corregir": lambda n, d: app.una(n, d["id"], "corregir", {"instruccion": d.get("instruccion", ""), "base": d.get("base")}),
        "reintentar": lambda n, d: app.reintentar(n, d["id"]),
        "usar": lambda n, d: app.usar(n, d["id"], d["archivo"]),
        "estilo": lambda n, d: app.usar_como_estilo(n, d["archivo"]),
        "fernando": lambda n, d: app.usar_como_fernando(n, d["archivo"]),
        "sinfondo": lambda n, d: app.quitar_fondo(n, d["archivo"]),
        "exportar": lambda n, d: app.exportar(n),
        "abrir": lambda n, d: app.abrir(n, d.get("cual", "carpeta")),
    }

    class Manejador(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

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
                    self._json(app.estado_ep(ruta[len("/api/ep/"):].strip("/")))
                elif ruta == "/api/lab":
                    self._json(app.laboratorio())
                elif ruta == "/api/estudio":
                    self._json(app.estudio())
                elif ruta == "/api/estilo":
                    self._json(app.estilo())
                elif ruta == "/api/ajustes":
                    self._json(app.ajustes())
                elif ruta.startswith(("/img/", "/mini/")):
                    _, tipo, grupo, archivo = ruta.split("/", 3)
                    p = app.archivo_seguro(grupo, archivo)
                    fija = grupo not in ("refs", "estilo", "elementos")  # las referencias se sustituyen con el mismo nombre (y llevan ?v=)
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


def servir(cfg: Config | None = None, puerto: int | None = None, abrir: bool = True, cliente=None, **kwargs):
    """Arranca la web. Devuelve (servidor, url, app); si ya estaba abierta esta misma versión, (None, url, None).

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
            "Ciérrala (su título es «21 Days In - Programa de imagenes») y vuelve a abrir imagenes.bat."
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
    if abrir:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    return servidor, url, app
