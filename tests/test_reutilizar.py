"""0.15.0: reutilizar imágenes. El gesto de la colección para las escenas sin ejercicio (igual o parecido), el banco de
aprobadas (al aprobar, la imagen tal cual; otro episodio que pide lo mismo la recibe sin dibujar) y la biblioteca de
poses solo con imágenes sobre crema y sin rojo. Sin ComfyUI: ComfyFalso dibuja."""
from __future__ import annotations

import dataclasses
import json
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import canal_ejercicios as ce  # noqa: E402
from programa import reutilizar as ru  # noqa: E402
from programa.episodios import abrir_episodio, copiar_estilo, crear_episodio  # noqa: E402
from test_ejercicios import ComfyFalso  # noqa: E402
from test_fondo import CSV, entorno_fondo, escena  # noqa: E402


def coleccion_de_prueba(raiz: Path) -> Path:
    """coleccion/prueba/ con 4 imágenes descritas por el «juez»."""
    c = raiz / "coleccion" / "prueba"
    (c / "imagenes").mkdir(parents=True, exist_ok=True)
    filas = [
        ("waving.png", "Blue muscular figure waving with one hand", "front", "full_body", "", "plain_light", 1, "standard"),
        ("scratch.png", "Blue muscular character scratching his head, confused", "front", "full_body", "", "plain_light", 1, "standard"),
        ("flex_red.png", "Blue muscular character flexing biceps", "front", "full_body", "biceps", "plain_light", 1, "standard"),
        ("skinny.png", "Skinny blue figure waving with one hand", "front", "full_body", "", "plain_light", 1, "skinny"),
    ] + [(f"relleno{i}.png", desc, "front", "full_body", "", "plain_light", 1, "standard") for i, desc in enumerate((
        "Blue figure sitting on a chair", "Blue figure running fast", "Blue figure lying on a bench", "Blue figure jumping rope",
        "Blue figure drinking water", "Blue figure doing push-ups", "Blue figure stretching legs", "Blue figure holding a bag"))]
    lineas = []
    for archivo, desc, vista, encuadre, rojo, fondo, n, variante in filas:
        Image.new("RGB", (64, 36), "white").save(c / "imagenes" / archivo)
        lineas.append(json.dumps({"archivo": archivo, "veredicto": "otra", "respuesta": {
            "kind": "pose", "view": vista, "framing": encuadre, "red_muscle": rojo, "background": fondo,
            "characters": n, "same_character": True, "variant": variante, "problems": [], "description": desc}}))
    (c / "juez.jsonl").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    ru._INDICE.clear()
    return c


class PruebaGesto(unittest.TestCase):
    def test_igual_parecido_y_nada(self):
        tmp, cfg, ep = entorno_fondo()
        coleccion_de_prueba(tmp)
        h = ru.de_la_coleccion(tmp, "standing and waving with one hand", "frontal", "crema", "")
        self.assertEqual((h.ruta.name, h.modo), ("waving.png", "tal_cual"))  # igual, sobre crema y sin rojo
        h = ru.de_la_coleccion(tmp, "standing and waving with one hand", "frontal", "the gym", "")
        self.assertEqual(h.modo, "exacta")  # igual, pero con otro fondo: se copia la postura
        h = ru.de_la_coleccion(tmp, "scratching his head with one hand, in a kitchen", "frontal", "crema", "")
        self.assertEqual(h.ruta.name, "scratch.png")
        self.assertIsNone(ru.de_la_coleccion(tmp, "standing and waving with one hand", "lateral", "crema", ""))  # otra vista
        self.assertIsNone(ru.de_la_coleccion(tmp, "lying on the floor reading a book", "frontal", "crema", ""))
        self.assertIsNone(ru.de_la_coleccion(tmp, f"waving with one hand next to {ce.reutilizar.__name__} two plain "
                                             "light gray faceless mannequin-like men", "frontal", "crema", ""))

    def test_en_el_prompt_y_las_referencias(self):
        tmp, cfg, ep = entorno_fondo()
        coleccion_de_prueba(tmp)
        esc, estilo = escena(cfg, ep, "E09-002")  # «standing and waving» (sin «with one hand»): parecida
        self.assertEqual((esc.gesto.name, esc.gesto_modo), ("waving.png", "parecida"))
        self.assertEqual([r.name for r in ce.referencias_de(esc, estilo)][1], "waving.png")
        self.assertIn(ce.GESTO_PARECIDO, ce.prompts_de(esc, estilo)["pose"])


class PruebaAprobadas(unittest.TestCase):
    def test_aprobar_y_reutilizar_en_otro_episodio(self):
        tmp, cfg, ep = entorno_fondo()
        ce.generar_escena_ejercicio(ep, cfg, ComfyFalso(rojo=""), "E09-003", aviso=lambda *_: None)  # el baño
        ep.aprobar("E09-003")
        ruta = ce.guardar_aprobada(ep, cfg, "E09-003")
        self.assertTrue(ruta.is_file() and ruta.parent.name == "aprobadas")
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["fondo"], meta["vista"], meta["modo"]), ("a small bathroom with a mirror", "lateral", "personaje"))
        # otro episodio con la misma escena: se pone la aprobada, sin dibujar
        crear_episodio(cfg, "ep10", "escenas-ep10.csv", CSV.replace("E09-", "E10-"))
        ep10 = abrir_episodio(cfg, "ep10")
        copiar_estilo(ep.carpeta, ep10.carpeta)
        puestas = ce.poner_del_banco(abrir_episodio(cfg, "ep10"), cfg)
        self.assertIn(("E10-003", "aprobada"), [(p["id"], p["origen"]) for p in puestas])
        self.assertNotIn("E10-001", [p["id"] for p in puestas])  # otra escena: se dibujará

    def test_quitar_la_aprobacion_la_saca_del_banco(self):
        """0.15.4: si quitas la aprobación, la imagen sale del banco (a quitadas/, sin borrarla) y no se reutiliza."""
        from programa.galeria import App
        tmp, cfg, ep = entorno_fondo()
        ce.generar_escena_ejercicio(ep, cfg, ComfyFalso(rojo=""), "E09-003", aviso=lambda *_: None)
        app = App(cfg, aviso=lambda *_: None)
        app.aprobar("ep09", "E09-003")
        carpeta = ce.carpeta_biblioteca(cfg, ce.cargar_estilo(ep.carpeta))
        args = ("flexing in front of a mirror", "lateral", "a small bathroom with a mirror", "")
        self.assertIsNotNone(ru.aprobada_igual(carpeta, *args))
        r = app.desaprobar("ep09", "E09-003")
        self.assertEqual(len(r["quitadas"]), 2)  # la imagen y su .json
        self.assertIsNone(ru.aprobada_igual(carpeta, *args))
        self.assertTrue(all((ru.carpeta_aprobadas(carpeta) / "quitadas" / n).is_file() for n in r["quitadas"]))
        self.assertEqual(app.desaprobar("ep09", "E09-003")["quitadas"], [])  # otra vez: nada que mover

    def test_otro_fondo_no_vale(self):
        tmp, cfg, ep = entorno_fondo()
        ce.generar_escena_ejercicio(ep, cfg, ComfyFalso(rojo=""), "E09-003", aviso=lambda *_: None)
        ep.aprobar("E09-003")
        ce.guardar_aprobada(ep, cfg, "E09-003")
        carpeta = ce.carpeta_biblioteca(cfg, ce.cargar_estilo(ep.carpeta))
        self.assertIsNotNone(ru.aprobada_igual(carpeta, "flexing in front of a mirror", "lateral",
                                               "a small bathroom with a mirror", ""))
        self.assertIsNone(ru.aprobada_igual(carpeta, "flexing in front of a mirror", "lateral", "crema", ""))
        self.assertIsNone(ru.aprobada_igual(carpeta, "flexing in front of a mirror", "lateral",
                                            "a small bathroom with a mirror", "biceps"))

    def test_biblioteca_de_poses_solo_limpia(self):
        tmp, cfg, ep = entorno_fondo(pintar=True)
        texto = (ep.carpeta / "escenas-ep09.csv").read_text(encoding="utf-8")
        nueva = texto.replace('E09-001,a,personaje,#F3E7D1,3,"standing and curling two black dumbbells",,,,frontal,,,biceps,center,',
                              'E09-001,a,ejercicio,#F3E7D1,3,"a dumbbell biceps curl",,,,frontal,Dumbbell_Bicep_Curl,1,biceps,center,')
        (ep.carpeta / "escenas-ep09.csv").write_text(nueva, encoding="utf-8")
        ep = abrir_episodio(cfg, "ep09")
        ce.generar_escena_ejercicio(ep, cfg, ComfyFalso(rojo=""), "E09-001", aviso=lambda *_: None)
        ep.aprobar("E09-001")
        r = ce.guardar_en_biblioteca(ep, cfg, "E09-001")
        self.assertIsNone(r["guardada"])  # con el gimnasio de fondo (y el rojo en la misma imagen): no
        self.assertIsNotNone(ce.guardar_aprobada(ep, cfg, "E09-001"))  # pero sí al banco de aprobadas, tal cual


class PruebaRepaso(unittest.TestCase):
    def test_repaso_de_mancuernas(self):
        """0.15.1: con repaso_mancuernas, la escena con mancuernas se retoca (solo las mancuernas y la cara)."""
        tmp, cfg, ep = entorno_fondo(con_mancuerna=True)
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("\n[generacion]\n",
                                                                         "\n[generacion]\nrepaso_mancuernas = true\n", 1),
                           encoding="utf-8")
        c = ComfyFalso(rojo="")
        ruta = ce.generar_escena_ejercicio(ep, cfg, c, "E09-001", aviso=lambda *_: None)  # «curling two black dumbbells»
        candidatas = ce.cargar_estilo(ep.carpeta).semillas
        self.assertEqual(len(c.pedidos), candidatas + 1)  # las candidatas y, al final, el repaso
        self.assertIn("Fix only the dumbbells", c.pedidos[-1]["prompt"])
        self.assertIn("exactly two dumbbells", c.pedidos[-1]["prompt"])
        self.assertEqual(len(c.pedidos[-1]["referencias"]), 2)  # la imagen y la mancuerna de muestra
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertTrue(meta["repaso"]["despues"].endswith("_repaso.png"))
        self.assertTrue((ep.carpeta / "imagenes" / "candidatas" / meta["repaso"]["despues"]).is_file())
        c2 = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c2, "E09-002", aviso=lambda *_: None)  # sin mancuernas: sin repaso
        self.assertEqual(len(c2.pedidos), candidatas)
        self.assertNotIn("Fix only the dumbbells", c2.pedidos[-1]["prompt"])


class PruebaMezclaRepaso(unittest.TestCase):
    def test_solo_lo_que_cambia_de_verdad(self):
        """0.15.1: del repaso se pega la mancuerna nueva, no los puntitos de la pared (BG11-006)."""
        import io
        antes = Image.new("RGB", (400, 240), (243, 231, 209))
        antes.paste((60, 140, 230), (200, 40, 250, 230))  # el personaje (azul)
        despues = antes.copy()
        despues.paste((20, 20, 20), (250, 100, 320, 160))  # una mancuerna nueva, junto a su mano
        for x in range(10, 200, 17):
            despues.paste((120, 220, 230), (x, 30, x + 3, 32))  # puntitos en la pared
        despues.paste((90, 90, 90), (10, 150, 80, 200))  # 0.15.3: el estante del fondo, retocado: lejos, no se pega
        def png(im):
            b = io.BytesIO()
            im.save(b, "PNG")
            return b.getvalue()
        datos, cambio = ce.mezclar_repaso(png(antes), png(despues))
        with Image.open(io.BytesIO(datos)) as m:
            m = m.convert("RGB")
            self.assertEqual(m.getpixel((268, 130)), (20, 20, 20))  # la mancuerna, pegada
            self.assertEqual(m.getpixel((11, 31)), (243, 231, 209))  # la pared, limpia
            self.assertEqual(m.getpixel((40, 175)), (243, 231, 209))  # el estante, como estaba
        self.assertGreater(cambio, 0.01)
        _, nada = ce.mezclar_repaso(png(antes), png(antes))
        self.assertEqual(nada, 0)


class PruebaPrimerPlano(unittest.TestCase):
    def test_recorte_de_medio_cuerpo(self):
        """0.15.1: en un primer plano, la referencia del personaje va recortada de la cabeza a la cintura."""
        tmp, cfg, ep = entorno_fondo()
        ref = tmp / "personaje-frontal.png"
        im = Image.new("RGB", (400, 800), (243, 231, 209))
        im.paste((60, 140, 230), (150, 100, 250, 700))  # la figura azul: 600 px de alto
        im.save(ref)
        cerca = ce.ref_de_cerca(ref)
        self.assertEqual(cerca.name, "personaje-frontal-cerca.png")
        with Image.open(cerca) as c:
            self.assertLess(c.height, 400)  # la mitad de arriba, más o menos
            self.assertGreater(c.height, 250)
        self.assertEqual(ce.ref_de_cerca(ref), cerca)  # ya hecho: el mismo archivo
        # en una escena: el primer plano lleva el recorte; la de cuerpo entero, la referencia tal cual
        texto = (ep.carpeta / "escenas-ep09.csv").read_text(encoding="utf-8")
        texto = texto.replace('"standing and waving"', '"tight close-up crop (the rest of his body is outside the '
                                                        'picture) of his face, waving"')
        (ep.carpeta / "escenas-ep09.csv").write_text(texto, encoding="utf-8")
        ep = abrir_episodio(cfg, "ep09")
        esc, estilo = escena(cfg, ep, "E09-002")
        self.assertTrue(esc.ref_personaje.name.endswith("-cerca.png"))
        esc, estilo = escena(cfg, ep, "E09-001")
        self.assertFalse(esc.ref_personaje.name.endswith("-cerca.png"))

    def test_planos_de_una_parte_del_cuerpo(self):
        """0.16.2: un primer plano que nombra una parte del cuerpo se recorta a esa franja de la figura; los brazos, a
        medio cuerpo, y lo que no es primer plano, nada."""
        import io
        c = "tight close-up crop (the rest of his body is outside the picture) of "
        self.assertEqual(ce.franja_de(c + "his lower legs on a small black step, heels raised"), (0.58, 1.08))
        self.assertEqual(ce.franja_de(c + "his abs"), (0.20, 0.60))
        self.assertIsNone(ce.franja_de(c + "his flexed upper arm from the front"))
        self.assertIsNone(ce.franja_de(c + "his two hands holding a barbell"))
        self.assertIsNone(ce.franja_de("standing on a step, raising his calves"))
        im = Image.new("RGB", (1344, 768), (243, 231, 209))
        im.paste((50, 160, 240), (620, 40, 720, 400))  # el cuerpo (azul)
        im.paste((60, 60, 70), (620, 400, 720, 470))  # el pantalón
        im.paste((50, 160, 240), (630, 470, 710, 740))  # las piernas
        b_ = io.BytesIO(); im.save(b_, "PNG")
        with Image.open(io.BytesIO(ce.recortar_cerca(b_.getvalue(), 1344, 768, franja=(0.58, 1.08)))) as r:
            r = r.convert("RGB")
            self.assertEqual(r.size, (1344, 768))
            azul = lambda c: c[2] > 200 and c[0] < 120
            self.assertTrue(azul(r.getpixel((672, 700))))  # abajo, las piernas
            self.assertFalse(azul(r.getpixel((672, 30))))  # arriba ya no está el pecho

    def test_siempre_cuerpo_entero(self):
        """0.16.6 (el creador: «todos de cuerpo entero, no los hagas de mitad de cintura»): con Qwen, un primer plano de
        los brazos o la cara se dibuja entero y no se recorta; el de una parte del cuerpo (gemelos), sí."""
        tmp, cfg, ep = entorno_fondo()
        estilo = ce.cargar_estilo(ep.carpeta)
        estilo.modelo = "qwen"
        c = "tight close-up crop (the rest of his body is outside the picture) of "
        brazo = dataclasses.replace(ep.fila("E09-001"), escena_en=c + "his flexed upper arm")
        piernas = dataclasses.replace(ep.fila("E09-001"), escena_en=c + "his lower legs on a step")
        self.assertTrue(ce.dibuja_entero(brazo, estilo))
        self.assertFalse(ce.recorta_despues(brazo, estilo))
        self.assertTrue(ce.recorta_despues(piernas, estilo))

    def test_feedback_bg12(self):
        """0.16.8 (el creador, con BG12-004, 005 y 027): la cabeza entera en el primer plano de la cara; con Qwen y fondo
        crema, el crema en la primera frase (con «low camera angle» salía un gimnasio); el bíceps, solo el bíceps."""
        import io
        c = "tight close-up crop (the rest of his body is outside the picture) of "
        self.assertEqual(ce.franja_de(c + "his head and neck as he turns his head"), ce.FRANJA_CABEZA)
        self.assertLess(ce.FRANJA_CABEZA[0], 0)
        im = Image.new("RGB", (1344, 768), (243, 231, 209))
        im.paste((50, 160, 240), (640, 20, 700, 90))  # la cabeza, arriba del todo
        im.paste((50, 160, 240), (600, 90, 740, 740))  # el cuerpo
        b_ = io.BytesIO(); im.save(b_, "PNG")
        with Image.open(io.BytesIO(ce.recortar_cerca(b_.getvalue(), 1344, 768, franja=ce.FRANJA_CABEZA))) as r:
            r = r.convert("RGB")
            fila_de_arriba = [r.getpixel((x, 2)) for x in range(0, 1344, 8)]
            self.assertFalse(any(p[2] > 200 and p[0] < 120 for p in fila_de_arriba))  # la cabeza no toca el borde
        tmp, cfg, ep = entorno_fondo()
        esc, estilo = escena(cfg, ep, "E09-001")
        estilo.modelo, estilo.fondo = "qwen", "crema"
        self.assertTrue(ce.prompts_de(esc, estilo)["pose"].startswith("On a plain flat light cream background"))
        estilo.fondo = "a gym with dumbbell racks"
        self.assertFalse(ce.prompts_de(esc, estilo)["pose"].startswith("On a plain flat light cream background"))
        biceps = ce.cargar_musculos(Path(__file__).resolve().parent.parent / "musculos.toml")["biceps"]
        for vista in ("frontal", "lateral", "tres_cuartos"):
            texto = biceps.zonas[vista]
            self.assertIn("forearm", texto)
            self.assertIn("shoulder", texto)

    def test_no_copiar_la_ropa(self):
        self.assertIn("only the pose", ce.NO_COPIAR_CUERPO)
        self.assertIn("shirtless", ce.NO_COPIAR_CUERPO)


class PruebaFeedbackBg11(unittest.TestCase):
    """0.15.5: lo que el creador vio mal en bg11."""

    def test_frases_con_qwen(self):
        tmp, cfg, ep = entorno_fondo()
        esc, estilo = escena(cfg, ep, "E09-001")  # «curling two black dumbbells»
        estilo.modelo = "qwen"
        p = ce.prompts_de(esc, estilo)["pose"]
        self.assertIn(ce.AGARRE, p)
        self.assertNotIn(ce.CARA_SIN_GESTOS, p)
        estilo.modelo = "flux"  # con FLUX, sin frases añadidas (el flujo simple)
        self.assertNotIn(ce.AGARRE, ce.prompts_de(esc, estilo)["pose"])
        for texto, frase in (("sitting on a bench, disappointed, head tilted down", ce.CARA_SIN_GESTOS),
                             ("standing with a puzzled look", ce.CARA_SIN_GESTOS),
                             ("standing between two plain light gray mannequin-like men", ce.FIGURAS_GRISES)):
            esc.fila = dataclasses.replace(esc.fila, escena_en=texto)
            self.assertIn(frase, ce.frases_qwen(esc), texto)
        esc.fila = dataclasses.replace(esc.fila, escena_en="standing and waving")
        self.assertEqual(ce.frases_qwen(esc), [])

    def test_pasos_de_las_manos(self):
        """0.15.7: con pasos_manos, la escena que sujeta algo va a 40 pasos sin acelerador; la otra, como siempre."""
        tmp, cfg, ep = entorno_fondo()
        esc, estilo = escena(cfg, ep, "E09-001")  # «curling two black dumbbells»
        estilo.modelo, estilo.pasos, estilo.acelerador = "qwen", 8, True
        self.assertEqual(ce.pasos_de(esc, estilo), (8, True))  # sin pasos_manos, como siempre
        estilo.pasos_manos = 40
        self.assertEqual(ce.pasos_de(esc, estilo), (40, False))
        esc2, _ = escena(cfg, ep, "E09-002")  # «standing and waving»: nada en las manos
        self.assertEqual(ce.pasos_de(esc2, estilo), (8, True))
        for texto, pesas in (("holding a smartphone and looking at it", False), ("holding his sore elbow", False),
                             ("holding an EZ bar with both palms up", True), ("a barbell curl", True)):
            esc2.fila = dataclasses.replace(esc2.fila, escena_en=texto)
            self.assertEqual(ce.lleva_pesas(esc2), pesas, texto)  # el creador: «a 40 pasos las que tengan pesas»
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        texto = archivo.read_text(encoding="utf-8").replace("[generacion]", "[generacion]\npasos_manos = 40", 1)
        archivo.write_text(texto, encoding="utf-8")
        self.assertEqual(ce.cargar_estilo(ep.carpeta).pasos_manos, 40)

    def test_pasada_de_afinado(self):
        """0.15.11 (el creador: «8 pasos en todas, y en las de las pesas, una pasada media»): con pesas, tras dibujar,
        una pasada a la mitad (denoise) sobre la misma imagen, sin acelerador; sin pesas, no."""
        tmp, cfg, ep = entorno_fondo()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        texto = archivo.read_text(encoding="utf-8").replace(
            "[generacion]", '[generacion]\nmodelo = "qwen"\nafinar_pesas = 0.5\npasos_afinado = 20', 1)
        archivo.write_text(texto, encoding="utf-8")
        estilo = ce.cargar_estilo(ep.carpeta)
        self.assertEqual((estilo.afinar_pesas, estilo.pasos_afinado), (0.5, 20))
        c = ComfyFalso(rojo="")
        ruta = ce.generar_escena_ejercicio(ep, cfg, c, "E09-001", aviso=lambda *_: None)  # «curling two black dumbbells»
        ultimo = c.pedidos[-1]
        self.assertEqual((ultimo["denoise"], ultimo["pasos"], ultimo["acelerador"]), (0.5, 20, False))
        self.assertTrue(ultimo["inicio"])
        meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["afinado"]["denoise"], 0.5)
        self.assertTrue((ep.carpeta / "imagenes" / "candidatas" / meta["afinado"]["antes"]).is_file())
        c2 = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c2, "E09-002", aviso=lambda *_: None)  # «standing and waving»: sin pesas
        self.assertNotIn("denoise", c2.pedidos[-1])

    def test_afinado_solo_con_mancuernas(self):
        """0.16.3 (el creador: «si hay mancuernas, más pasos, solo por las manos»): afinar_mancuernas afina solo las
        escenas con mancuernas, con la frase de las manos; una barra, no."""
        tmp, cfg, ep = entorno_fondo()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        texto = archivo.read_text(encoding="utf-8").replace(
            "[generacion]", '[generacion]' + chr(10) + 'modelo = "qwen"' + chr(10) + 'afinar_mancuernas = 0.5' + chr(10)
            + 'pasos_afinado = 20', 1)
        archivo.write_text(texto, encoding="utf-8")
        c = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c, "E09-001", aviso=lambda *_: None)  # «curling two black dumbbells»
        self.assertEqual(c.pedidos[-1]["denoise"], 0.5)
        self.assertIn(ce.MANOS_AFINADO, c.pedidos[-1]["prompt"])
        esc, estilo = escena(cfg, abrir_episodio(cfg, "ep09"), "E09-001")
        esc.fila = dataclasses.replace(esc.fila, escena_en="curling a barbell")
        self.assertEqual(ce.nivel_afinado(esc, estilo), 0.0)  # con barra, no (afinar_pesas = 0)
        c2 = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c2, "E09-002", aviso=lambda *_: None)  # sin pesas
        self.assertNotIn("denoise", c2.pedidos[-1])

    def test_coleccion_tal_cual_aunque_no_guie(self):
        """0.16.3 (el creador: «busca también en la colección»): con usar_coleccion = false, una imagen de la colección
        igual se pone tal cual (coleccion_igual, por defecto sí); con coleccion_igual = false, no."""
        for igual, esperado in ((True, True), (False, False)):
            tmp, cfg, ep = entorno_fondo()
            coleccion_de_prueba(tmp)
            csv_ = ep.carpeta / "escenas-ep09.csv"
            csv_.write_text(csv_.read_text(encoding="utf-8").replace('"standing and waving"',
                                                                    '"standing and waving with one hand"'), encoding="utf-8")
            archivo = ep.carpeta / ce.ARCHIVO_ESTILO
            linea = "usar_coleccion = false" + chr(10) + f"coleccion_igual = {'true' if igual else 'false'}"
            archivo.write_text(archivo.read_text(encoding="utf-8").replace("[generacion]", "[generacion]" + chr(10) + linea, 1),
                               encoding="utf-8")
            puestas = ce.poner_del_banco(abrir_episodio(cfg, "ep09"), cfg, ["E09-002"])
            self.assertEqual(("E09-002", "coleccion") in [(x["id"], x["origen"]) for x in puestas], esperado)

    def test_la_coleccion_no_guia_si_lleva_material(self):
        """Una silla de la colección como guía de un banco Scott (BG11-032): no."""
        tmp, cfg, ep = entorno_fondo()
        coleccion_de_prueba(tmp)
        self.assertIsNotNone(ru.de_la_coleccion(tmp, "sitting on a chair", "frontal", "crema", ""))
        self.assertIsNone(ru.de_la_coleccion(tmp, "sitting on a chair at a preacher bench holding an EZ bar",
                                             "frontal", "crema", ""))

    def test_simply_fitness_en_azul(self):
        """La piel blanca, azul; la ropa azul marino, gris; el fondo, blanco (BG11-022, 033)."""
        import tempfile
        carpeta = Path(tempfile.mkdtemp()) / "posiciones"
        carpeta.mkdir()
        im = Image.new("RGB", (120, 160), "white")
        d = ImageDraw.Draw(im)
        d.rectangle((30, 20, 90, 140), outline=(15, 16, 48), width=3, fill="white")  # la figura: piel blanca
        d.rectangle((33, 100, 87, 137), fill=(15, 39, 82))  # el pantalón azul marino
        d.ellipse((20, 145, 100, 158), fill=(229, 229, 229))  # la sombra del suelo
        im.save(carpeta / "curl_b.png")
        azul = ce.sf_en_azul(carpeta / "curl_b.png")
        self.assertEqual(azul.parent.name, "azul")
        with Image.open(azul) as a:
            a = a.convert("RGB")
            self.assertEqual(a.getpixel((60, 60)), ce.AZUL_PERSONAJE)  # la piel
            self.assertEqual(a.getpixel((60, 120)), ce.GRIS_PANTALON)  # el pantalón
            self.assertEqual(a.getpixel((5, 5)), (255, 255, 255))  # el fondo
            self.assertEqual(a.getpixel((60, 151)), (229, 229, 229))  # la sombra


if __name__ == "__main__":
    unittest.main()
