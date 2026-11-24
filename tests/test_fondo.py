"""0.14.0: el fondo por escena (columna «fondo» del CSV, el del estilo con su imagen de muestra, «crema» o un sitio
escrito) y el músculo en rojo en la misma pasada en el flujo simple. Sin ComfyUI: ComfyFalso dibuja."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from programa import canal_ejercicios as ce  # noqa: E402
from programa.episodios import abrir_episodio  # noqa: E402
from test_ejercicios import ComfyFalso, entorno_ej  # noqa: E402

CABECERA = "id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos,vista,ejercicio,fase,zona_roja,posicion,fondo"
CSV = CABECERA + """
E09-001,a,personaje,#F3E7D1,3,"standing and curling two black dumbbells",,,,frontal,,,biceps,center,
E09-002,a,personaje,#F3E7D1,3,"standing and waving",,,,frontal,,,,left,crema
E09-003,a,personaje,#F3E7D1,3,"flexing in front of a mirror",,,,lateral,,,,center,a small bathroom with a mirror
"""
GIMNASIO = "a test gym with a dumbbell rack"


def entorno_fondo(con_imagen: bool = False, con_mancuerna: bool = False, pintar: bool = False):
    tmp, cfg = entorno_ej(CSV)
    ep = abrir_episodio(cfg, "ep09")
    archivo = ep.carpeta / ce.ARCHIVO_ESTILO
    texto = archivo.read_text(encoding="utf-8")
    texto = f'fondo = "{GIMNASIO}"\n' + texto.replace("[generacion]", '[generacion]\nflujo = "simple"', 1)
    if pintar:
        texto = texto.replace("[generacion]", "[generacion]\npintar_musculo = true\ndos_pasadas = false", 1)
    refs = ep.carpeta / "refs"
    refs.mkdir(exist_ok=True)
    for nombre in ("fondo-gimnasio.png", "mancuerna.png"):
        (refs / nombre).unlink(missing_ok=True)
    if con_imagen:
        Image.new("RGB", (64, 36), "beige").save(refs / "fondo-gimnasio.png")
        texto = texto.replace("\n[referencias]\n", '\n[referencias]\nfondo = "refs/fondo-gimnasio.png"\n', 1)
    if con_mancuerna:
        Image.new("RGB", (64, 36), "black").save(refs / "mancuerna.png")
        if 'mancuerna = "refs/mancuerna.png"' not in texto:
            texto = texto.replace("\n[referencias]\n", '\n[referencias]\nmancuerna = "refs/mancuerna.png"\n', 1)
    archivo.write_text(texto, encoding="utf-8")
    return tmp, cfg, abrir_episodio(cfg, "ep09")


def escena(cfg, ep, id_):
    estilo = ce.cargar_estilo(ep.carpeta)
    return ce.escena_de(ep, cfg, estilo, ce.cargar_musculos(cfg.raiz / "musculos.toml"), ep.fila(id_)), estilo


class PruebaFondo(unittest.TestCase):
    def test_la_columna_fondo(self):
        tmp, cfg, ep = entorno_fondo()
        self.assertEqual([ep.fila(i).fondo for i in ("E09-001", "E09-002", "E09-003")],
                         ["", "crema", "a small bathroom with a mirror"])

    def test_los_tres_fondos_sin_imagen(self):
        tmp, cfg, ep = entorno_fondo()
        esc, estilo = escena(cfg, ep, "E09-001")
        self.assertEqual(estilo.fondo, GIMNASIO)
        self.assertIn(f"Background: {GIMNASIO}.", ce.prompts_de(esc, estilo)["pose"])
        esc, estilo = escena(cfg, ep, "E09-002")
        self.assertIn(ce.FONDO_CREMA_EN, ce.prompts_de(esc, estilo)["pose"])
        # 0.14.1: con el gimnasio de fondo, el material no prohíbe el material de la sala
        esc, estilo = escena(cfg, ep, "E09-001")
        p = ce.prompts_de(esc, estilo)["pose"]
        self.assertNotIn("do not add any other equipment or furniture", p)
        self.assertNotIn("no gym equipment of any kind", p)
        esc, estilo = escena(cfg, ep, "E09-003")
        p = ce.prompts_de(esc, estilo)["pose"]
        self.assertIn("Background: a small bathroom with a mirror, drawn in the same flat 2D style", p)
        self.assertNotIn(GIMNASIO, p)

    def test_imagen_del_fondo_y_mancuerna_en_orden(self):
        tmp, cfg, ep = entorno_fondo(con_imagen=True, con_mancuerna=True)
        esc, estilo = escena(cfg, ep, "E09-001")  # gimnasio y mancuernas: personaje, fondo, mancuerna
        refs = [r.name for r in ce.referencias_de(esc, estilo)]
        self.assertEqual(refs[1:], ["fondo-gimnasio.png", "mancuerna.png"])
        p = ce.prompts_de(esc, estilo)["pose"]
        self.assertIn("the same gym as in image 2", p)
        self.assertIn("exactly like the dumbbell in image 3", p)
        self.assertIn(ce.DOS_MANCUERNAS, p)  # 0.15.12: «two black dumbbells»: separadas, que no se junten en una
        self.assertTrue(p.startswith("In the gym of image 2: standing and curling two black dumbbells. "))  # la acción, delante
        esc, estilo = escena(cfg, ep, "E09-002")  # crema y sin mancuernas: solo el personaje
        self.assertEqual(len(ce.referencias_de(esc, estilo)), 1)
        c = ComfyFalso(rojo="")
        ce.generar_escena_ejercicio(ep, cfg, c, "E09-001", aviso=lambda *_: None)
        self.assertEqual(len(c.pedidos[0]["referencias"]), 3)
        self.assertTrue(c.pedidos[0]["referencias"][1].startswith("fondo-gimnasio") or "fondo-gimnasio" in c.pedidos[0]["referencias"][1])

    def test_primer_plano_con_la_sala_recortada(self):
        """0.15.5: con la sala entera, Qwen copiaba su encuadre (cuerpo entero); sin ella, salía otro gimnasio: el primer
        plano lleva la sala recortada por el centro, del mismo tamaño."""
        tmp, cfg, ep = entorno_fondo(con_imagen=True)
        texto = (ep.carpeta / "escenas-ep09.csv").read_text(encoding="utf-8")
        texto = texto.replace('"standing and curling two black dumbbells"',
                              '"tight close-up crop (the rest of his body is outside the picture) of his flexed arm"')
        (ep.carpeta / "escenas-ep09.csv").write_text(texto, encoding="utf-8")
        ep = abrir_episodio(cfg, "ep09")
        esc, estilo = escena(cfg, ep, "E09-001")
        refs = ce.referencias_de(esc, estilo)
        self.assertEqual(refs[1].name, "fondo-gimnasio-cerca.png")
        with Image.open(refs[1]) as a, Image.open(estilo.ref_fondo) as b:
            self.assertEqual(a.size, b.size)
        p = ce.prompts_de(esc, estilo)["pose"]
        self.assertIn("the same gym as in image 2", p)
        self.assertTrue(p.startswith("In the gym of image 2: tight close-up crop"))  # con la sala, la acción delante

    def test_estilo_crema_con_objetos(self):
        """0.16.0 (el estilo del vídeo de gemelos): fondo = "crema" en el estilo: fondo liso con solo los objetos de la
        escena, sin la imagen del gimnasio, el personaje a un lado y con su tamaño; un sitio escrito sigue mandando."""
        tmp, cfg, ep = entorno_fondo(con_imagen=True, con_mancuerna=True)
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        texto = archivo.read_text(encoding="utf-8").replace(f'fondo = "{GIMNASIO}"',
                                                            'fondo = "crema"\nposicion = "left"\ncomposicion = "He is not too big."', 1)
        archivo.write_text(texto, encoding="utf-8")
        csv_ = ep.carpeta / "escenas-ep09.csv"  # E09-001 sin posición: la del estilo
        csv_.write_text(csv_.read_text(encoding="utf-8").replace(",biceps,center,", ",biceps,,", 1), encoding="utf-8")
        ep = abrir_episodio(cfg, "ep09")
        esc, estilo = escena(cfg, ep, "E09-001")  # columna fondo vacía: la del estilo, crema
        self.assertEqual(esc.posicion, "left")
        refs = [r.name for r in ce.referencias_de(esc, estilo)]
        self.assertNotIn("fondo-gimnasio.png", refs)
        self.assertIn("mancuerna.png", refs)
        p = ce.prompts_de(esc, estilo)["pose"]
        self.assertIn(ce.FONDO_CREMA_OBJETOS, p)
        self.assertIn("He is not too big.", p)
        self.assertIn(ce.POSICION_EN["left"], p)
        self.assertNotIn("gym", p.lower().split("background:")[1])
        self.assertEqual(ce.fondo_clave(esc.fila, estilo), "crema")
        esc, estilo = escena(cfg, ep, "E09-003")  # un sitio escrito sigue mandando
        self.assertIn("a small bathroom with a mirror", ce.prompts_de(esc, estilo)["pose"])

    def test_recorte_con_huecos(self):
        """0.16.1: el recorte también quita el crema encerrado (entre el brazo y el cuerpo), no lo pequeño."""
        import tempfile
        from PIL import ImageDraw
        from programa.fondo import quitar_fondo
        tmp = Path(tempfile.mkdtemp())
        im = Image.new("RGB", (400, 300), (243, 231, 209))
        d = ImageDraw.Draw(im)
        d.rectangle((100, 50, 300, 250), fill=(50, 160, 240), outline=(0, 0, 0), width=4)  # el cuerpo
        d.rectangle((150, 100, 250, 200), fill=(243, 231, 209), outline=(0, 0, 0), width=3)  # un hueco grande
        d.rectangle((120, 70, 124, 74), fill=(243, 231, 209))  # un punto pequeño
        im.save(tmp / "a.png")
        sin = quitar_fondo(tmp / "a.png", tmp / "sin.png")
        con = quitar_fondo(tmp / "a.png", tmp / "con.png", huecos=True)
        with Image.open(sin) as a, Image.open(con) as b:
            self.assertEqual(a.getpixel((5, 5))[3], 0)  # el fondo de fuera, siempre
            self.assertEqual(a.getpixel((200, 150))[3], 255)  # sin huecos: el hueco se queda
            self.assertEqual(b.getpixel((200, 150))[3], 0)  # con huecos: fuera
            self.assertEqual(b.getpixel((122, 72))[3], 255)  # lo pequeño se queda
            self.assertEqual(b.getpixel((110, 150))[3], 255)  # el cuerpo, entero

    def test_exportar_sin_fondo(self):
        """0.16.1: con recortar = true en el estilo, la exportación saca el PNG sin fondo de cada imagen."""
        from programa.exportar import exportar
        tmp, cfg, ep = entorno_fondo()
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        nuevo = 'fondo = "crema"' + chr(10) + 'recortar = true'
        archivo.write_text(archivo.read_text(encoding="utf-8").replace(f'fondo = "{GIMNASIO}"', nuevo, 1),
                           encoding="utf-8")
        ep = abrir_episodio(cfg, "ep09")
        self.assertTrue(ce.cargar_estilo(ep.carpeta).recortar)
        for i in ("E09-001", "E09-002", "E09-003"):
            ce.generar_escena_ejercicio(ep, cfg, ComfyFalso(rojo=""), i, aviso=lambda *_: None)
            ep.aprobar(i)
        r = exportar(ep)
        self.assertEqual(r["sin_fondo"], 3)
        with Image.open(ep.exportadas / "E09-001_sinfondo.png") as im:
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.getpixel((2, 2))[3], 0)
        self.assertTrue((ep.exportadas / "E09-001.png").is_file() or (ep.exportadas / "E09-001.jpg").is_file())

    def test_el_sitio_escrito_llena_la_imagen(self):
        """0.15.5: el baño salía como una franja en medio, con crema a los lados (BG11-001)."""
        tmp, cfg, ep = entorno_fondo()
        esc, estilo = escena(cfg, ep, "E09-003")
        self.assertIn("fills the whole picture from edge to edge", ce.prompts_de(esc, estilo)["pose"])

    def test_rojo_solo_en_los_primeros_planos(self):
        """0.16.4 (el creador: «sí, en rojo», como en el vídeo): con rojo_solo_cerca, el músculo en rojo solo en los
        primeros planos, y si el CSV no dice cuál, del texto; en un plano entero, nada de rojo."""
        tmp, cfg, ep = entorno_fondo(pintar=True)
        archivo = ep.carpeta / ce.ARCHIVO_ESTILO
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("[generacion]", "[generacion]" + chr(10)
                                                                      + "rojo_solo_cerca = true", 1), encoding="utf-8")
        csv_ = ep.carpeta / "escenas-ep09.csv"
        csv_.write_text(csv_.read_text(encoding="utf-8").replace(
            '"flexing in front of a mirror"', '"tight close-up crop (the rest of his body is outside the picture) of his '
            'lower legs on a small step, heels raised"'), encoding="utf-8")
        ep = abrir_episodio(cfg, "ep09")
        esc, estilo = escena(cfg, ep, "E09-001")  # plano entero con zona_roja = biceps: sin rojo
        self.assertTrue(estilo.rojo_solo_cerca)
        self.assertEqual(esc.zona, "")
        self.assertNotRegex(ce.prompts_de(esc, estilo)["pose"], r"is painted (flat solid|bright) red")
        esc, estilo = escena(cfg, ep, "E09-003")  # primer plano de los gemelos, de lado, sin zona_roja en el CSV
        self.assertEqual(esc.musculo.clave, "gemelos")
        self.assertRegex(ce.prompts_de(esc, estilo)["pose"], r"is painted (flat solid|bright) red")
        self.assertEqual(ce.rojo_clave(esc.fila, estilo), "gemelos")

    def test_musculo_del_primer_plano(self):
        """0.16.5: se mira lo que va detrás de «close-up crop (…) of» (no el «of» del paréntesis), y el músculo por su
        nombre antes que por el sitio (BG12-013 pintaba el hombro en vez del bíceps)."""
        c = "tight close-up crop (the rest of his body is outside the picture) of "
        self.assertEqual(ce.musculo_de_texto(c + "his upper arm and forearm as he curls toward his shoulder, the biceps bulging"),
                         "biceps")
        self.assertEqual(ce.musculo_de_texto(c + "his upper arm and the front of his shoulder"), "deltoides_anterior")
        self.assertEqual(ce.musculo_de_texto(c + "him holding a phone in front of him"), "")
        self.assertEqual(ce.musculo_de_texto("standing with big biceps"), "")  # no es primer plano
        self.assertIsNone(ce.franja_de(c + "his upper arm and forearm as he curls toward his shoulder"))  # brazos: medio cuerpo

    def test_rojo_en_la_misma_pasada(self):
        tmp, cfg, ep = entorno_fondo(pintar=True)
        esc, estilo = escena(cfg, ep, "E09-001")
        self.assertTrue(estilo.pintar_musculo and not estilo.dos_pasadas)
        p = ce.prompts_de(esc, estilo)
        self.assertRegex(p["pose"], r"is painted (flat solid|bright) red")
        self.assertIn("upper arms", p["pose"])  # la zona del bíceps de musculos.toml
        self.assertNotIn("pintado", p)  # sin DWPose
        self.assertFalse(ce.necesita_puntos(esc, estilo, cfg))
        esc, estilo = escena(cfg, ep, "E09-002")  # sin zona_roja: sin rojo
        self.assertNotRegex(ce.prompts_de(esc, estilo)["pose"], r"is painted (flat solid|bright) red")


if __name__ == "__main__":
    unittest.main()
