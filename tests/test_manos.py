"""Pasada de manos (0.10.3; 0.10.4: eje del antebrazo, mano vieja, registro): dónde están las manos, la mano de la biblioteca (medirla, alinearla), el collage y
volver a pegar. Con imágenes dibujadas aquí: sin ComfyUI."""
from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from programa import manos, pintar  # noqa: E402
from programa.comfy import flujo_mano  # noqa: E402

AZUL, NEGRO, FONDO, GRIS = (66, 160, 240), (20, 20, 22), (243, 231, 209), (90, 90, 100)


def mano_biblioteca(ancho=40, muneca_y=200, lado=400) -> Image.Image:
    """Antebrazo azul que entra desde abajo, un puño más ancho encima y una mancuerna horizontal."""
    im = Image.new("RGB", (lado, lado), FONDO)
    d = ImageDraw.Draw(im)
    cx = lado // 2
    d.rectangle([cx - ancho // 2, muneca_y, cx + ancho // 2 - 1, lado - 1], fill=AZUL)  # antebrazo
    d.rectangle([cx - 30, muneca_y - 60, cx + 30, muneca_y - 1], fill=AZUL)  # puño
    d.rectangle([cx - 110, muneca_y - 40, cx - 31, muneca_y - 20], fill=(150, 150, 150))  # mango
    d.rectangle([cx - 150, muneca_y - 80, cx - 110, muneca_y + 20], fill=NEGRO)  # pesa
    d.rectangle([cx + 31, muneca_y - 40, cx + 110, muneca_y - 20], fill=(150, 150, 150))
    d.rectangle([cx + 110, muneca_y - 80, cx + 150, muneca_y + 20], fill=NEGRO)
    return im


def openpose(cuerpo: dict, mano_d=None, mano_i=None, w=1344, h=768) -> str:
    kp = []
    for nombre in pintar.PUNTOS:
        p = cuerpo.get(nombre)
        kp += [p[0], p[1], 0.9] if p else [0, 0, 0]
    persona = {"pose_keypoints_2d": kp}
    if mano_d:
        persona["hand_right_keypoints_2d"] = [v for p in mano_d for v in (p[0], p[1], 1.0)]
    if mano_i:
        persona["hand_left_keypoints_2d"] = [v for p in mano_i for v in (p[0], p[1], 1.0)]
    return json.dumps([{"people": [persona], "canvas_width": w, "canvas_height": h}])


class TestDondeEstanLasManos(unittest.TestCase):
    def test_manos_de_y_desplazar(self):
        mano = [(100 + i, 50 + i) for i in range(21)]
        js = openpose({"codo_d": (200, 100), "muneca_d": (120, 60)}, mano_d=mano, w=400, h=300)
        js = pintar.desplazar(js, 10, 20, 1344, 768)  # el recorte de DWPose empezaba en (10, 20)
        m = manos.manos_de(js, 1344, 768)
        self.assertEqual(set(m), {"d"})
        self.assertEqual(m["d"][0], (110, 70))
        self.assertEqual(pintar.puntos_de(js, 1344, 768)["muneca_d"], (130, 80))

    def test_cajas_centradas_en_la_mano(self):
        pts = {"codo_d": (500, 300), "muneca_d": (400, 300), "codo_i": (800, 300), "muneca_i": (900, 300)}
        mano = [(380 + i % 5, 300 + i % 3) for i in range(21)]
        lista = manos.cajas(pts, {"d": mano}, 1344, 768)
        self.assertEqual([m.lado for m in lista], ["d", "i"])
        d, i = lista
        self.assertEqual(d.caja[2], round(manos.FACTOR_CAJA * 100))  # en largos de antebrazo (100)
        self.assertAlmostEqual(d.caja[0] + d.caja[2] / 2, sum(p[0] for p in mano) / 21, delta=1)
        # sin puntos de la mano: un poco más allá de la muñeca
        self.assertEqual(i.centro, (930.0, 300.0))

    def test_cajas_dentro_de_la_imagen_y_sin_codo_no_hay_caja(self):
        pts = {"codo_d": (100, 60), "muneca_d": (40, 20)}
        (m,) = manos.cajas(pts, {}, 1344, 768)
        x, y, lado = m.caja
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + lado, 1344)
        self.assertEqual(manos.cajas({"muneca_d": (40, 20)}, {}, 1344, 768), [])

    def test_mano_que_no_tiene_sentido_se_ignora(self):
        pts = {"codo_d": (500, 300), "muneca_d": (400, 300)}
        lejos = [(100, 100)] * 21  # DWPose a veces pone la mano en otra parte
        (m,) = manos.cajas(pts, {"d": lejos}, 1344, 768)
        self.assertEqual(m.centro, (370.0, 300.0))

    def test_eje_del_antebrazo(self):
        """DWPose pone la muñeca 6 px fuera del centro del brazo y el brazo se estrecha hacia la muñeca: la muñeca
        se lleva al centro y el ancho es el de cerca de la muñeca, no el de medio antebrazo."""
        im = Image.new("RGB", (600, 400), FONDO)
        # antebrazo horizontal: 40 px de ancho en el codo (x=400), 20 en la muñeca (x=200), centrado en y=200
        ImageDraw.Draw(im).polygon([(200, 190), (400, 180), (400, 219), (200, 209)], fill=AZUL)
        res = manos.eje_antebrazo(im, (400, 206), (200, 206))
        self.assertIsNotNone(res)
        muneca, codo, ancho = res
        self.assertAlmostEqual(muneca[0], 200, delta=1.5)
        self.assertAlmostEqual(muneca[1], 199.5, delta=1.5)
        self.assertAlmostEqual(codo[1], 199.5, delta=2)
        self.assertLess(ancho, 26)  # a 0,35 del largo medía ~27; en la muñeca, 20
        self.assertGreater(ancho, 18)
        self.assertGreater(manos.ancho_antebrazo(im, (400, 206), (200, 206)), ancho)
        # sin brazo: None (se usan los puntos de DWPose tal cual)
        self.assertIsNone(manos.eje_antebrazo(Image.new("RGB", (600, 400), FONDO), (400, 200), (200, 200)))

    def test_ancho_del_antebrazo(self):
        im = Image.new("RGB", (400, 300), FONDO)
        ImageDraw.Draw(im).rectangle([100, 130, 300, 159], fill=AZUL)  # 30 px de ancho
        self.assertAlmostEqual(manos.ancho_antebrazo(im, (300, 145), (100, 145)), 30, delta=1.5)
        self.assertIsNone(manos.ancho_antebrazo(im, (300, 20), (100, 20)))  # no hay brazo ahí


class TestManoDeLaBiblioteca(unittest.TestCase):
    def test_medir(self):
        muneca, ancho = manos.medir_mano_biblioteca(mano_biblioteca(ancho=40, muneca_y=200))
        self.assertAlmostEqual(ancho, 40, delta=1)
        self.assertAlmostEqual(muneca[1], 200, delta=3)
        self.assertAlmostEqual(muneca[0], 200, delta=2)

    def test_sin_antebrazo_desde_abajo(self):
        with self.assertRaises(ValueError):
            manos.medir_mano_biblioteca(Image.new("RGB", (100, 100), FONDO))

    def test_cargar_guarda_las_medidas(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "dumbbell.png"
            mano_biblioteca().save(ruta)
            bib = manos.cargar_mano_biblioteca(ruta)
            self.assertAlmostEqual(bib.ancho, 40, delta=1)
            meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(meta["tamano"], [400, 400])
            self.assertIsNone(manos.cargar_mano_biblioteca(Path(tmp) / "no-existe.png"))
            # una mano colgando (el antebrazo entra desde arriba): se usa girada
            colgando = Path(tmp) / "dumbbell_espalda.png"
            mano_biblioteca().rotate(180).save(colgando)
            bib2 = manos.cargar_mano_biblioteca(colgando)
            self.assertTrue(json.loads(colgando.with_suffix(".json").read_text(encoding="utf-8"))["girada"])
            self.assertAlmostEqual(bib2.ancho, 40, delta=1)
            self.assertEqual(bib2.imagen.getpixel((200, 390)), AZUL)  # el antebrazo, abajo otra vez

    def test_alineada_cae_sobre_el_antebrazo(self):
        """La muñeca de la biblioteca acaba en la muñeca de la imagen y el antebrazo apunta al codo."""
        bib = manos.ManoBiblioteca(mano_biblioteca(ancho=40, muneca_y=200), (200.0, 200.0), 40.0)
        # antebrazo horizontal: codo a la derecha, muñeca a la izquierda; 20 px de ancho en la imagen
        m = manos.Mano("d", codo=(600, 300), muneca=(500, 300), centro=(470, 300), caja=(370, 200, 200))
        ref = manos.referencia_alineada(bib, m, 20, lado_px=400)  # 2 px de salida = 1 px de imagen
        to_out = lambda p: (int((p[0] - 370) * 2), int((p[1] - 200) * 2))
        self.assertEqual(ref.getpixel(to_out((520, 300))), AZUL)  # antebrazo, entre muñeca y codo
        self.assertEqual(ref.getpixel(to_out((520, 315))), FONDO)  # fuera del antebrazo (mide 20)
        self.assertEqual(ref.getpixel(to_out((490, 300))), AZUL)  # el puño, pasada la muñeca
        # la izquierda: en espejo, y igual de bien colocada
        mi = manos.Mano("i", codo=(600, 300), muneca=(500, 300), centro=(470, 300), caja=(370, 200, 200))
        refi = manos.referencia_alineada(bib, mi, 20, lado_px=400)
        self.assertEqual(refi.getpixel(to_out((520, 300))), AZUL)


class TestCollageYPegar(unittest.TestCase):
    def test_rellenar_con_lo_de_los_lados(self):
        im = Image.new("RGB", (200, 200), FONDO)
        d = ImageDraw.Draw(im)
        d.rectangle([120, 40, 199, 160], fill=GRIS)  # shorts a la derecha
        d.rectangle([80, 60, 139, 140], fill=NEGRO)  # pesa encima del borde de los shorts
        d.rectangle([70, 60, 79, 140], fill=(255, 255, 255))  # su halo blanco
        d.line([(60, 100), (60, 100)], fill=NEGRO)  # un punto del contorno: no debe dejar raya
        mascara = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(mascara).rectangle([80, 60, 139, 140], fill=255)
        out = manos.rellenar(im, mascara)
        self.assertEqual(out.getpixel((90, 100)), FONDO)  # lado del halo: fondo, no blanco
        self.assertEqual(out.getpixel((130, 100)), GRIS)  # lado de los shorts: gris
        self.assertEqual(out.getpixel((90, 80)), FONDO)

    def test_pegar_sin_borde_suave_contra_el_borde_de_la_imagen(self):
        im = Image.new("RGB", (600, 400), FONDO)
        rehecho = Image.new("RGB", (768, 768), NEGRO)
        out, _ = manos.pegar(im, rehecho, (0, 0, 200))
        self.assertEqual(out.getpixel((1, 1)), NEGRO)  # la esquina toca la imagen: entra entera
        self.assertNotEqual(out.getpixel((198, 100)), NEGRO)  # el lado de dentro sí se funde

    def test_collage_borra_la_pesa_vieja_y_respeta_los_shorts(self):
        rec = Image.new("RGB", (400, 400), FONDO)
        d = ImageDraw.Draw(rec)
        d.rectangle([0, 0, 120, 399], fill=GRIS)  # shorts a la izquierda
        d.rectangle([250, 150, 330, 250], fill=NEGRO)  # pesa vieja, cerca del centro
        ref = Image.new("RGB", (400, 400), FONDO)
        ImageDraw.Draw(ref).rectangle([180, 180, 220, 220], fill=AZUL)  # la mano nueva
        out = manos.collage(rec, ref)
        self.assertEqual(out.getpixel((290, 200)), FONDO)  # la pesa vieja, borrada
        self.assertEqual(out.getpixel((60, 200)), GRIS)  # los shorts, igual
        self.assertEqual(out.getpixel((200, 200)), AZUL)  # la mano nueva, encima

    def test_collage_deja_el_antebrazo_del_personaje(self):
        rec = Image.new("RGB", (400, 400), FONDO)
        ref = Image.new("RGB", (400, 400), FONDO)
        ImageDraw.Draw(ref).rectangle([190, 0, 210, 399], fill=AZUL)  # brazo y mano de la biblioteca, de arriba abajo
        # muñeca en el centro y el codo abajo: lo de la biblioteca solo de la muñeca hacia arriba
        out = manos.collage(rec, ref, muneca=(200, 200), direccion=(0, -1), margen=20)
        self.assertEqual(out.getpixel((200, 100)), AZUL)  # la mano
        self.assertEqual(out.getpixel((200, 210)), AZUL)  # el margen hacia el codo
        self.assertEqual(out.getpixel((200, 320)), FONDO)  # el antebrazo: el del recorte

    def test_igualar_piel(self):
        rec = Image.new("RGB", (100, 100), FONDO)
        ImageDraw.Draw(rec).rectangle([0, 0, 60, 60], fill=(80, 150, 220))
        ref = Image.new("RGB", (100, 100), FONDO)
        ImageDraw.Draw(ref).rectangle([20, 20, 90, 90], fill=AZUL)
        out = manos.igualar_piel(ref, rec)
        self.assertEqual(out.getpixel((50, 50)), (80, 150, 220))
        self.assertEqual(out.getpixel((5, 5)), FONDO)
        sin_piel = Image.new("RGB", (100, 100), FONDO)
        self.assertEqual(manos.igualar_piel(ref, sin_piel).getpixel((50, 50)), AZUL)

    def test_preparar(self):
        im = Image.new("RGB", (1344, 768), FONDO)
        ImageDraw.Draw(im).rectangle([400, 290, 500, 309], fill=(80, 150, 220))  # antebrazo de 20 px
        bib = manos.ManoBiblioteca(mano_biblioteca(ancho=40, muneca_y=200), (200.0, 200.0), 40.0)
        (m,) = manos.cajas({"codo_d": (500, 300), "muneca_d": (400, 300)}, {}, 1344, 768)
        col, ref, zona = manos.preparar(im, m, bib, lado_px=384)
        self.assertEqual(col.size, (384, 384))
        self.assertEqual(zona.size, (384, 384))
        self.assertAlmostEqual(m.ancho_antebrazo, 20, delta=1.5)
        x, y, lado = m.caja
        k = 384 / lado
        self.assertEqual(col.getpixel((int((380 - x) * k), int((300 - y) * k))), (80, 150, 220))  # el puño, con su azul

    def test_pegar_solo_lo_que_cambia(self):
        im = Image.new("RGB", (600, 400), FONDO)
        ImageDraw.Draw(im).rectangle([400, 50, 450, 100], fill=AZUL)  # algo fuera de la caja
        rehecho = Image.new("RGB", (768, 768), FONDO)
        ImageDraw.Draw(rehecho).rectangle([300, 300, 468, 468], fill=NEGRO)  # algo nuevo en el centro
        out, n = manos.pegar(im, rehecho, (100, 100, 200))
        self.assertGreater(n, 1000)
        self.assertEqual(out.getpixel((200, 200)), NEGRO)  # el centro de la caja
        self.assertEqual(out.getpixel((420, 70)), AZUL)  # fuera de la caja, intacto
        self.assertEqual(out.getpixel((110, 110)), FONDO)
        # con zona: fuera de ella no se pega aunque cambie
        zona = Image.new("L", (768, 768), 0)
        out2, _ = manos.pegar(im, rehecho, (100, 100, 200), zona=zona)
        self.assertEqual(out2.getpixel((200, 200)), FONDO)
        # sin cambios: nada que pegar
        igual = im.crop((100, 100, 300, 300)).resize((768, 768))
        info = {}
        self.assertEqual(manos.pegar(im, igual, (100, 100, 200), info=info)[1], 0)
        self.assertEqual(info["desplazamiento"], [0, 0])

    def test_zona_desde_la_muneca_con_la_pesa_entera(self):
        """Al pegar, el antebrazo nuevo no entra más allá de la muñeca (se queda el del personaje), pero la pesa nueva
        que pasa por detrás de la muñeca sí entra entera."""
        rec = Image.new("RGB", (400, 400), FONDO)
        ImageDraw.Draw(rec).rectangle([180, 200, 400, 240], fill=AZUL)          # antebrazo viejo, muñeca en x=180
        ref = Image.new("RGB", (400, 400), FONDO)
        d = ImageDraw.Draw(ref)
        d.rectangle([140, 200, 400, 240], fill=AZUL)                          # antebrazo y mano nuevos
        d.line([(140, 199), (400, 199)], fill=NEGRO, width=3)                 # su contorno
        d.rectangle([190, 100, 230, 150], fill=NEGRO)                         # un disco de la pesa, detrás de la muñeca
        z = manos.zona_de_cambio(rec, ref, muneca=(180, 220), direccion=(-1, 0), margen=0.0, margen_pesa=60)
        self.assertGreater(z.getpixel((210, 125)), 200)   # la pesa, entera
        self.assertLess(z.getpixel((235, 220)), 50)       # el antebrazo, del personaje
        self.assertLess(z.getpixel((235, 199)), 50)       # y su contorno
        self.assertGreater(z.getpixel((160, 220)), 200)   # de la muñeca hacia la mano, todo
        sin = manos.zona_de_cambio(rec, ref, muneca=(180, 220), direccion=(-1, 0), margen=0.0)
        self.assertLess(sin.getpixel((215, 125)), 50)     # sin margen para la pesa, se cortaba

    def test_mano_vieja(self):
        """Se tapa la mano vieja (también los dedos que asoman sueltos por encima del mango), pero no un trozo de
        piel que se sale de cerca de la mano (una pierna) ni el antebrazo más allá de la muñeca."""
        rec = Image.new("RGB", (400, 400), FONDO)
        d = ImageDraw.Draw(rec)
        d.rectangle([150, 210, 400, 240], fill=AZUL)          # antebrazo, entra por la derecha
        d.rectangle([120, 195, 165, 255], fill=AZUL)          # el puño viejo (muñeca en x=165)
        d.rectangle([125, 160, 160, 180], fill=AZUL)          # dedos sueltos, por encima del mango
        d.rectangle([20, 300, 60, 400], fill=AZUL)            # una pierna: llega al borde
        m = manos.mascara_mano_vieja(rec, (165, 225), (-1, 0))
        self.assertEqual(m.getpixel((140, 225)), 255)       # el puño
        self.assertEqual(m.getpixel((142, 170)), 255)       # los dedos sueltos
        self.assertEqual(m.getpixel((40, 380)), 0)          # la pierna no
        self.assertEqual(m.getpixel((300, 225)), 0)        # el antebrazo, del codo a la muñeca, no

    def test_registrar(self):
        """FLUX devuelve el brazo corrido (3, -2) px: se mueve (-3, 2) para que case fuera de la zona."""
        viejo = Image.new("RGB", (200, 200), FONDO)
        d = ImageDraw.Draw(viejo)
        d.line([(0, 150), (200, 60)], fill=NEGRO, width=3)
        d.line([(0, 180), (200, 90)], fill=NEGRO, width=3)
        nuevo = Image.new("RGB", (200, 200), FONDO)
        nuevo.paste(viejo, (3, -2))
        zona = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(zona).ellipse([70, 70, 130, 130], fill=255)
        self.assertEqual(manos.registrar(viejo, nuevo, zona), (-3, 2))
        self.assertEqual(manos.registrar(viejo, viejo.copy(), zona), (0, 0))
        movido = manos.mover(nuevo, -3, 2, viejo)
        self.assertEqual(movido.getpixel((100, 105)), viejo.getpixel((100, 105)))

    def test_igualar_fondo(self):
        viejo = Image.new("RGB", (100, 100), (240, 230, 210))
        nuevo = Image.new("RGB", (100, 100), (236, 236, 236))
        ImageDraw.Draw(nuevo).rectangle([40, 40, 60, 60], fill=(10, 10, 10))
        out = manos.igualar_fondo(nuevo, viejo)
        self.assertEqual(out.getpixel((2, 2)), (240, 230, 210))
        # el negro sigue negro (sumando la diferencia se iba a azul marino o a marrón)
        self.assertEqual(out.getpixel((50, 50)), (10, 10, 9))
        muy_distinto = Image.new("RGB", (100, 100), (20, 20, 20))
        self.assertIs(manos.igualar_fondo(muy_distinto, viejo), muy_distinto)

    def test_igualar_tonos(self):
        """FLUX devuelve los shorts más claros (119 en vez de 84): fuera de la zona se ve la diferencia y se corrige
        también dentro (si no, quedaba una mancha clara en los shorts). El negro sigue negro y sin color."""
        viejo = Image.new("RGB", (200, 200), FONDO)
        ImageDraw.Draw(viejo).rectangle([0, 0, 99, 199], fill=(84, 88, 99))       # shorts
        nuevo = Image.new("RGB", (200, 200), FONDO)
        ImageDraw.Draw(nuevo).rectangle([0, 0, 99, 199], fill=(119, 121, 125))   # shorts más claros
        ImageDraw.Draw(nuevo).rectangle([120, 80, 160, 120], fill=(36, 36, 36))  # la pesa nueva (dentro de la zona)
        zona = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(zona).rectangle([60, 60, 170, 140], fill=255)
        out = manos.igualar_tonos(nuevo, viejo, manos._fuera_de_zona(zona, (200, 200)))
        r, g, b = out.getpixel((80, 100))  # shorts dentro de la zona
        self.assertLessEqual(abs(r - 84) + abs(g - 88) + abs(b - 99), 15)
        self.assertEqual(out.getpixel((190, 10)), FONDO)
        r, g, b = out.getpixel((140, 100))
        self.assertLess(max(r, g, b), 36)
        self.assertLessEqual(max(r, g, b) - min(r, g, b), 1)
        # sin nada fuera de la zona, no se toca
        todo = Image.new("L", (200, 200), 255)
        self.assertIs(manos.igualar_tonos(nuevo, viejo, manos._fuera_de_zona(todo, (200, 200))), nuevo)

    def test_lineas_mas_finas(self):
        """FLUX devuelve las líneas más finas que las del personaje: se miden fuera de la zona y se engordan en lo
        grande (la imagen de FLUX, 4 veces más grande que el recorte)."""
        def dibujo(lado, grosor):
            im = Image.new("RGB", (lado, lado), FONDO)
            d = ImageDraw.Draw(im)
            k = lado / 100
            for y in (20, 50, 80):
                d.line([(5 * k, y * k), (95 * k, y * k)], fill=NEGRO, width=max(1, round(grosor * k)))
            return im
        viejo, fino = dibujo(100, 4), dibujo(100, 1)
        zona = Image.new("L", (100, 100), 0)
        ImageDraw.Draw(zona).rectangle([40, 0, 60, 99], fill=255)
        fuera = manos._fuera_de_zona(zona, (100, 100))
        falta = manos.falta_grosor(fino, viejo, fuera)
        self.assertGreaterEqual(falta, 1.0)
        self.assertEqual(manos.falta_grosor(viejo, viejo, fuera), 0.0)
        grande = dibujo(400, 1)
        gordo = manos.engrosar_lineas(grande, manos.lineas_finas(fino), falta, 100).resize((100, 100), Image.LANCZOS)
        g_gordo = manos.grosor_lineas(gordo, fuera)[0]
        self.assertGreater(g_gordo, 2 * manos.grosor_lineas(fino, fuera)[0])
        self.assertLess(abs(g_gordo - manos.grosor_lineas(viejo, fuera)[0]), 0.35 * manos.grosor_lineas(viejo, fuera)[0])
        self.assertEqual(gordo.getpixel((50, 35)), FONDO)  # entre líneas, el fondo sigue igual


class TestPromptYFlujo(unittest.TestCase):
    def test_agarre_de_la_mano(self):
        """Una mano de la biblioteca puede traer su agarre en la ficha (una mancuerna vista de frente no tiene «una
        pesa a cada lado del puño»): va al prompt en vez del general, y se conserva si se vuelve a medir."""
        self.assertIn("one on each side of the fist", manos.prompt_mano("Dumbbell", "flat."))
        p = manos.prompt_mano("Dumbbell", "flat.", agarre="only ONE weight is visible, facing the viewer.")
        self.assertIn("only ONE weight is visible", p)
        self.assertNotIn("one on each side of the fist", p)
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "dumbbell_espalda.png"
            mano_biblioteca().save(ruta)
            ruta.with_suffix(".json").write_text(json.dumps({"tamano": [1, 1], "agarre": "end-on."}), encoding="utf-8")
            bib = manos.cargar_mano_biblioteca(ruta)  # el tamaño no casa: se vuelve a medir
            self.assertEqual(bib.agarre, "end-on.")
            self.assertEqual(json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))["agarre"], "end-on.")

    def test_prompt(self):
        p = manos.prompt_mano("Dumbbell", "thick clean black outlines.")
        self.assertIn("holding the dumbbell", p)
        self.assertIn("Only one hand and one dumbbell.", p)
        self.assertIn("handle passing straight through the fist", p)
        self.assertIn("thick clean black outlines.", p)
        self.assertEqual(manos.nombre_material("E-Z Curl Bar"), "e-z-curl-bar")

    def test_flujo(self):
        f = flujo_mano("a/collage.png", None, "a/ref.png", "p", 7, "x/y")
        self.assertNotIn("21", f)  # el collage ya viene recortado
        self.assertEqual(f["40"]["inputs"]["latent"], ["23", 0])  # image 1 = el collage
        self.assertEqual(f["42"]["inputs"]["latent"], ["32", 0])  # image 2 = la referencia
        self.assertEqual(f["10"]["inputs"]["width"], 768)
        g = flujo_mano("a/entera.png", (10, 20, 300), "a/ref.png", "p", 7, "x/y", referencia_primero=True)
        self.assertEqual(g["21"]["inputs"], {"image": ["20", 0], "width": 300, "height": 300, "x": 10, "y": 20})
        self.assertEqual(g["40"]["inputs"]["latent"], ["32", 0])


if __name__ == "__main__":
    unittest.main()
