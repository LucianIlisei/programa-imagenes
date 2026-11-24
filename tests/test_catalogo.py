"""El catálogo de ejercicios, las ilustraciones de Simply Fitness y el banco de imágenes del canal (0.11). Sin ComfyUI
y sin internet: las ilustraciones y la colección son dibujos hechos aquí con Pillow."""
from __future__ import annotations

import csv
import json
import sys
import time
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import canal_ejercicios as ce  # noqa: E402
from programa import catalogo  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from test_ejercicios import CABECERA, ComfyFalso, entorno_ej  # noqa: E402

AZUL_OSCURO = (20, 30, 70, 255)
SOMBRA = (225, 225, 225, 255)
ROJO = (230, 60, 70, 255)


def ilustracion(cajas: list[tuple[int, int, int, int]], tam=(400, 300), extra=None) -> Image.Image:
    """Una ilustración con fondo transparente: una figura oscura por caja."""
    im = Image.new("RGBA", tam, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for caja in cajas:
        d.rectangle(caja, fill=AZUL_OSCURO)
    if extra:
        extra(d)
    return im


def escribir_catalogo(raiz: Path, filas: list[dict]) -> None:
    with (raiz / catalogo.ARCHIVO).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=catalogo.CAMPOS)
        w.writeheader()
        for fila in filas:
            w.writerow({k: fila.get(k, "") for k in catalogo.CAMPOS})


class PruebaSeparar(unittest.TestCase):
    def test_dos_figuras_un_trozo_suelto_y_una_sombra(self):
        def extra(d):
            d.rectangle((225, 140, 240, 155), fill=AZUL_OSCURO)  # una pesa suelta, más cerca de la figura de la derecha
            d.ellipse((150, 280, 200, 292), fill=SOMBRA)  # una sombra suelta: fuera
            d.rectangle((60, 100, 90, 130), fill=ROJO)  # un músculo en rojo
        figs = catalogo.separar(ilustracion([(40, 60, 120, 250), (260, 60, 340, 250)], extra=extra))
        self.assertEqual(len(figs), 2)
        self.assertAlmostEqual(figs[0].width, 81, delta=3)  # la de la izquierda va primero
        self.assertAlmostEqual(figs[1].width, 116, delta=3)  # con la pesa
        self.assertAlmostEqual(figs[0].height, 191, delta=3)  # sin la sombra
        limpia = catalogo.sin_rojo(catalogo.sobre_blanco(figs[0]))
        self.assertEqual(limpia.mode, "RGB")
        colores = {c for _, c in limpia.getcolors(1 << 16)}
        self.assertNotIn(ROJO[:3], colores)
        self.assertIn((252, 252, 252), colores)  # el rojo claro pasa a blanco
        self.assertIn((255, 255, 255), colores)  # el fondo

    def test_de_arriba_abajo_tres_figuras_y_pegadas(self):
        arriba_abajo = catalogo.separar(ilustracion([(100, 20, 300, 100), (60, 180, 340, 280)]))
        self.assertEqual([f.width for f in arriba_abajo], [201, 281])  # la de arriba primero
        tres = catalogo.separar(ilustracion([(10, 50, 60, 250), (150, 50, 230, 250), (300, 50, 390, 250)]), 3)
        self.assertEqual([f.width for f in tres], [51, 81, 91])
        pegadas = catalogo.separar(ilustracion([(20, 50, 180, 250), (220, 50, 380, 250), (170, 240, 230, 250)]))
        self.assertEqual(len(pegadas), 2)  # unidas por el suelo: se parten por donde hay menos dibujo
        self.assertTrue(all(f.width < 230 for f in pegadas))
        entera = catalogo.separar(ilustracion([(20, 50, 100, 250), (250, 50, 380, 250)]), 1)
        self.assertEqual(entera[0].width, 361)


class PruebaCatalogo(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno_ej()

    def test_leer_carpetas_y_fases(self):
        self.assertEqual(catalogo.cargar(self.tmp), {})  # sin catálogo
        escribir_catalogo(self.tmp, [
            {"ejercicio": "Pushups", "nombre_es": "Flexiones", "material": "body only", "coleccion": "Push_Up|Pushups_Old",
             "simplyfitness": "push-ups", "sf_vista": "lateral", "sf_figuras": "2", "sf_orden": "ab"},
            {"ejercicio": "Wall_Sit", "material": "other", "estatico": "sí", "simplyfitness": "wall-sit",
             "sf_figuras": "1", "sf_orden": "aa"},
            {"ejercicio": "Push_Press", "material": "barbell", "simplyfitness": "barbell-push-press", "sf_figuras": "3",
             "sf_orden": "ac"},
            {"ejercicio": "Cable_Crunch", "material": "cable", "simplyfitness": "rope-ab-pulldown", "sf_orden": "ba"},
        ])
        c = catalogo.cargar(self.tmp)
        self.assertEqual(c["Pushups"].coleccion, ("Push_Up", "Pushups_Old"))
        self.assertTrue(c["Wall_Sit"].estatico and not c["Pushups"].estatico)
        self.assertEqual(catalogo.carpetas_de(self.tmp, "Pushups"), ["Pushups", "Push_Up", "Pushups_Old"])
        self.assertEqual(catalogo.carpetas_de(self.tmp, "Otro"), ["Otro"])
        fase = lambda ej, f: catalogo.indice_de_fase(c[ej], f)  # noqa: E731
        self.assertEqual((fase("Pushups", 0), fase("Pushups", 1)), (0, 1))
        self.assertEqual((fase("Cable_Crunch", 0), fase("Cable_Crunch", 1)), (1, 0))
        self.assertEqual((fase("Push_Press", 0), fase("Push_Press", 1)), (0, 2))
        self.assertEqual((fase("Wall_Sit", 0), fase("Wall_Sit", 1)), (0, 0))

    def test_posicion_de_simply_fitness(self):
        sf = self.tmp / catalogo.CARPETA_SF
        sf.mkdir(parents=True)
        ilustracion([(40, 60, 120, 250), (240, 60, 360, 250)]).save(sf / "Curl con barra (barbell-curl).png")
        escribir_catalogo(self.tmp, [{"ejercicio": "Barbell_Curl", "material": "barbell", "simplyfitness": "barbell-curl",
                                      "sf_vista": "frontal", "sf_figuras": "2", "sf_orden": "ab"}])
        self.assertIsNone(catalogo.posicion_sf(self.tmp, "Otro", 1))
        final = catalogo.posicion_sf(self.tmp, "Barbell_Curl", 1)
        self.assertEqual(final, sf / "posiciones" / "barbell-curl_b.png")
        with Image.open(final) as im:
            self.assertEqual(im.mode, "RGB")
            self.assertGreater(im.width, 121)  # la de la derecha (121 px) con su margen
            self.assertEqual(im.getpixel((0, 0)), (255, 255, 255))
        marca = final.stat().st_mtime_ns
        time.sleep(0.02)
        self.assertEqual(catalogo.posicion_sf(self.tmp, "Barbell_Curl", 1), final)
        self.assertEqual(final.stat().st_mtime_ns, marca)  # ya estaba hecha
        self.assertEqual(catalogo.posicion_sf(self.tmp, "Barbell_Curl", 0).name, "barbell-curl_a.png")


CSV_BANCO = CABECERA + """
E09-001,ejercicio,ejercicio,#F3E7D1,4,"a push-up at the top, arms straight",Flexión,,,lateral,Pushups,0,,center
E09-002,ejercicio,ejercicio,#F3E7D1,4,"another push-up at the top",Flexión,,,lateral,Pushups,0,,center
E09-003,ejercicio,ejercicio,#F3E7D1,4,"a wall sit, thighs parallel to the floor",Pared,,,lateral,Wall_Sit,1,,left
E09-004,ejercicio,ejercicio,#F3E7D1,4,"a barbell curl, bar curled up to the chest",Curl,,,lateral,Barbell_Curl,1,,center
E09-005,ejercicio,ejercicio,#F3E7D1,4,"a push-up at the bottom",Flexión,,,lateral,Pushups,1,,center
E09-006,cierre,personaje,#F3E7D1,3,"standing relaxed",Adiós,,,frontal,,,,left
"""


class PruebaBanco(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cfg = entorno_ej(CSV_BANCO)
        escribir_catalogo(self.tmp, [
            {"ejercicio": "Pushups", "material": "body only", "coleccion": "Push_Up"},
            {"ejercicio": "Wall_Sit", "material": "other", "estatico": "sí", "coleccion": "Wall_Sit"},
            {"ejercicio": "Barbell_Curl", "material": "barbell", "simplyfitness": "barbell-curl", "sf_vista": "frontal",
             "sf_figuras": "2", "sf_orden": "ab", "sf_persona": "mujer", "frase": "The bar is perfectly straight."},
        ])
        col = self.tmp / "coleccion" / "c1" / "ordenadas" / "ejercicios"
        for carpeta, nombres in {
            "Push_Up": ["Push_Up_lateral_inicio__BG 01_push_a.png", "Push_Up_lateral_inicio__BG 02_push_b.png",
                        "Push_Up_lateral_inicio_rojo-chest__BG 03_push_red.png",
                        "Push_Up_lateral_fin_tecnica-mal__BG 04_push_bad.png", "Push_Up_frontal_fin__BG 05_push_front.png"],
            "Wall_Sit": ["Wall_Sit_lateral_estatica__BG 06_ws.png"],
            # otro ejercicio con nombre parecido, y una del mismo con rojo y a medio movimiento: antes, la ilustración
            "Reverse_Barbell_Curl": ["Reverse_Barbell_Curl_lateral_fin__BG 07_rc.png"],
            "Barbell_Curl": ["Barbell_Curl_lateral_medio_rojo-biceps__BG 08_bc.png"],
        }.items():
            (col / carpeta).mkdir(parents=True)
            for n in nombres:
                Image.new("RGB", (2752, 1536), (240, 220, 200)).save(col / carpeta / n)
        sf = self.tmp / catalogo.CARPETA_SF
        sf.mkdir(parents=True)
        ilustracion([(40, 60, 120, 250), (240, 60, 360, 250)]).save(sf / "Curl con barra (barbell-curl).png")
        self.ep = abrir_episodio(self.cfg, "ep09")
        self.estilo = ce.cargar_estilo(self.ep.carpeta)

    def test_imagenes_del_banco(self):
        banco = ce.imagenes_del_banco(self.cfg, self.estilo, "Pushups", 0, "lateral")
        self.assertEqual([p.name.split("__")[1] for _, p in banco], ["BG 01_push_a.png", "BG 02_push_b.png"])  # sin rojo
        self.assertEqual(ce.imagenes_del_banco(self.cfg, self.estilo, "Pushups", 1, "lateral"), [])  # técnica mal: no
        self.assertEqual(len(ce.imagenes_del_banco(self.cfg, self.estilo, "Wall_Sit", 1, "lateral")), 1)  # estático
        self.assertEqual(len(ce.imagenes_del_banco(self.cfg, self.estilo, "Wall_Sit", 0, "lateral")), 1)
        self.assertEqual(ce.imagenes_del_banco(self.cfg, self.estilo, "Pushups", 0, "frontal"), [])  # otra vista
        # la biblioteca de poses va primero
        bib = ce.carpeta_biblioteca(self.cfg, self.estilo) / ce.nombre_biblioteca("Pushups", 0, "lateral")
        bib.parent.mkdir(parents=True)
        Image.new("RGB", (1344, 768), (230, 230, 230)).save(bib)
        self.assertEqual(ce.imagenes_del_banco(self.cfg, self.estilo, "Pushups", 0, "lateral")[0], ("biblioteca", bib))

    def test_coleccion_cualquiera(self):
        """0.16.6 (el creador: «siempre busca en la colección si hay algo que haga el ejercicio»): con
        coleccion_cualquiera, si no hay una en la misma vista y fase sin rojo, vale otra del ejercicio (la más parecida
        primero; la de técnica mal, nunca)."""
        self.assertEqual(ce.imagenes_del_banco(self.cfg, self.estilo, "Pushups", 0, "frontal"), [])  # estricta: nada
        sueltas = ce.imagenes_del_banco(self.cfg, self.estilo, "Pushups", 0, "frontal", suelta=True)
        nombres = [r.name.split("__")[1] for _, r in sueltas]
        self.assertEqual(nombres[:2], ["BG 01_push_a.png", "BG 02_push_b.png"])  # el mismo momento, antes que la vista
        self.assertEqual(nombres[2], "BG 03_push_red.png")  # el mismo momento con rojo, después
        self.assertIn("BG 05_push_front.png", nombres)  # la misma vista en otro momento, también vale
        self.assertNotIn("BG 04_push_bad.png", nombres)  # técnica mal, nunca

    def test_rojo_a_azul(self):
        """0.16.7: una imagen de la colección con el músculo en rojo, puesta en un plano sin rojo: el rojo pasa al azul
        del personaje (el oscuro, a azul oscuro) y lo demás no cambia."""
        import io
        im = Image.new("RGB", (200, 120), (245, 232, 214))  # crema
        im.paste((71, 180, 247), (20, 10, 180, 110))  # el cuerpo azul
        im.paste((230, 79, 65), (60, 30, 120, 90))  # el bíceps rojo
        im.paste((190, 50, 45), (60, 80, 120, 90))  # su sombra
        im.paste((20, 20, 20), (120, 30, 124, 90))  # la línea negra
        buf = io.BytesIO()
        im.save(buf, "PNG")
        with Image.open(io.BytesIO(ce.rojo_a_azul(buf.getvalue()))) as sal:
            sal = sal.convert("RGB")
            self.assertEqual(sal.getpixel((90, 50)), (71, 180, 247))  # el rojo, del azul del cuerpo
            r, g, b = sal.getpixel((90, 85))
            self.assertTrue(b > r and b < 247 and g < 180)  # la sombra roja, azul más oscuro
            self.assertEqual(sal.getpixel((5, 5)), (245, 232, 214))  # el fondo, igual
            self.assertEqual(sal.getpixel((122, 50)), (20, 20, 20))  # la línea, igual
            px = sal.tobytes()
            self.assertFalse(any(px[i] - max(px[i + 1], px[i + 2]) > 35 for i in range(0, len(px), 3)))
        sin = io.BytesIO()
        Image.new("RGB", (50, 50), (71, 180, 247)).save(sin, "PNG")
        self.assertEqual(ce.rojo_a_azul(sin.getvalue()), sin.getvalue())  # sin rojo, la misma imagen

    def test_poner_del_banco_y_simply_fitness(self):
        hechas = ce.poner_del_banco(self.ep, self.cfg)
        self.assertEqual([h["id"] for h in hechas], ["E09-001", "E09-002", "E09-003"])
        self.assertEqual([h["banco"].split("__")[1] for h in hechas[:2]], ["BG 01_push_a.png", "BG 02_push_b.png"])  # no repite
        ep = abrir_episodio(self.cfg, "ep09")
        actual = ep.actual("E09-001")
        self.assertEqual(actual.name, "E09-001_v1.png")
        with Image.open(actual) as im:
            self.assertEqual(im.size, (1344, 768))
        meta = json.loads(actual.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tipo"], meta["motor"], meta["banco"]["origen"]), ("banco", "banco", "coleccion"))
        self.assertTrue(meta["origen"].startswith("banco:coleccion/c1/ordenadas/ejercicios/Push_Up/"))
        self.assertIsNone(ep.aprobada("E09-001"))  # el creador la revisa como las demás
        self.assertEqual(ce.poner_del_banco(ep, self.cfg), [])  # ya tienen imagen
        plan = {f["id"]: f for f in ce.plan_ejercicios(ep, self.cfg)}
        self.assertEqual((plan["E09-001"]["estado"], plan["E09-004"]["estado"]), ("pendiente", "sin_imagen"))
        self.assertFalse(plan["E09-001"]["prompt_cambiado"])
        # sin imagen en el banco: Simply Fitness como «image 2», con su posición
        esc = ce.escena_de(ep, self.cfg, self.estilo, {}, ep.fila("E09-004"))
        self.assertEqual(esc.coleccion_modo, "simplyfitness")
        self.assertEqual(esc.coleccion.name, "barbell-curl_b.png")
        self.assertIn("performing exactly the same pose as the person in image 2", ce.prompts_de(esc, self.estilo)["pose"])
        self.assertTrue(any("Simply Fitness es de frente" in a for a in esc.avisos))  # la escena pide de lado
        # 0.11.3: de la ilustración, solo la pose; con una mujer, ni su cuerpo; y la frase propia del ejercicio
        pose = ce.prompts_de(esc, self.estilo)["pose"]
        self.assertEqual((self.estilo.sexo, esc.persona_ref), ("hombre", "mujer"))
        self.assertIn(ce.SOLO_LA_POSE["hombre"], pose)
        self.assertIn(ce.NO_COPIAR_CUERPO, pose)
        self.assertTrue(pose.endswith("The bar is perfectly straight."))
        banco = ce.escena_de(ep, self.cfg, self.estilo, {}, ep.fila("E09-005"))  # la de la colección es el personaje
        self.assertNotIn(ce.SOLO_LA_POSE["hombre"], ce.prompts_de(banco, self.estilo)["pose"])
        self.assertIn("Simply Fitness", plan["E09-004"]["referencias"][1])
        self.assertEqual(ce.referencias_de(esc)[1], esc.coleccion)
        # el material del catálogo manda, y un ejercicio propio no es un aviso
        pared = ce.escena_de(ep, self.cfg, self.estilo, {}, ep.fila("E09-003"), bajar=True)
        self.assertEqual(pared.equipo, "other")
        self.assertFalse(any("Free Exercise DB" in a for a in pared.avisos), pared.avisos)
        # la colección del mismo ejercicio con otro nombre (catálogo) cuenta como el mismo ejercicio
        abajo = ce.escena_de(ep, self.cfg, self.estilo, {}, ep.fila("E09-005"))
        self.assertEqual((abajo.coleccion_modo, abajo.coleccion_de), ("suelta", "Push_Up"))

    def test_en_la_web(self):
        from programa.galeria import App
        app = App(self.cfg, cliente=object(), aviso=lambda *_: None, dormir=lambda s: None, abrir_carpeta=lambda p: None,
                  comfy=ComfyFalso())
        r = app.nuevo_episodio("bg09", "escenas-bg09.csv", CSV_BANCO.replace("E09-", "BG09-"), "Blue Gains", "Prueba",
                               "estilo:blue-gains")
        self.assertEqual(r["banco"], 3)
        d = app.estado_ep("bg09")
        filas = {f["id"]: f for f in d["filas"]}
        self.assertEqual(filas["BG09-001"]["versiones"][0]["tipo"], "banco")
        self.assertIn("Push_Up/", filas["BG09-001"]["versiones"][0]["banco"])
        self.assertEqual(d["por_generar"], ["BG09-004", "BG09-005", "BG09-006"])  # las del banco no se generan
        self.assertEqual(app.banco_ep("bg09")["puestas"], [])


class PruebaCuerpo(unittest.TestCase):
    """0.11.3: el personaje es siempre un hombre (con la ilustración de una mujer, salía con cuerpo de mujer)."""

    def test_juez_y_estilo(self):
        from programa.juez import visual
        self.assertIn('"body"', visual.pregunta({}, "x", cuerpo="male"))
        self.assertNotIn('"body"', visual.pregunta({}, "x"))
        mal = {c["id"]: c for c in visual.evaluar({"body": "female"}, {}, cuerpo="male")}
        self.assertFalse(mal["cuerpo"]["ok"])
        self.assertTrue(mal["cuerpo"]["critico"])
        self.assertTrue({c["id"]: c for c in visual.evaluar({"body": "Male"}, {}, cuerpo="male")}["cuerpo"]["ok"])
        self.assertNotIn("cuerpo", {c["id"] for c in visual.evaluar({"body": "female"}, {})})  # canal sin sexo
        self.assertNotIn("cuerpo", {c["id"] for c in visual.evaluar({"view": "front"}, {}, cuerpo="male")})
        tmp, cfg = entorno_ej()
        ep = abrir_episodio(cfg, "ep09")
        estilo = ce.cargar_estilo(ep.carpeta)
        self.assertEqual(estilo.sexo, "hombre")  # el estilo de Blue Gains
        self.assertIn("male humanoid", estilo.personaje)
        # con la foto de Free Exercise DB (otra persona), también solo la pose
        esc = ce.escena_de(ep, cfg, estilo, ce.cargar_musculos(cfg.raiz / "musculos.toml"), ep.fila("E09-001"))
        self.assertIsNone(esc.coleccion)
        self.assertIn(ce.SOLO_LA_POSE["hombre"], ce.prompts_de(esc, estilo)["pose"])
        self.assertNotIn(ce.NO_COPIAR_CUERPO, ce.prompts_de(esc, estilo)["pose"])
        nuevos, frases = ce.reescribir({"pose": "x", "pintar": None}, ["cuerpo"], esc, ce.cargar_reglas(cfg.raiz / "no-hay.toml"))
        self.assertIn("same body as the character in image 1", nuevos["pose"])
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        archivo.write_text(archivo.read_text(encoding="utf-8").replace('sexo = "hombre"', 'sexo = "otro"'), encoding="utf-8")
        self.assertEqual(ce.cargar_estilo(ep.carpeta).sexo, "")


if __name__ == "__main__":
    unittest.main()
