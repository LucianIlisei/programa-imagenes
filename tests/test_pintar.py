"""Pintar el músculo con los puntos de DWPose (0.10.1), sin ComfyUI."""
import json
import unittest

from PIL import Image, ImageDraw

from programa import pintar

AZUL, CREMA, GRIS = (60, 150, 230), (243, 231, 209), (70, 70, 75)


def muneco():
    """Un muñeco azul de frente, de pie, con shorts grises, y sus puntos OpenPose (en un lienzo de 512)."""
    im = Image.new("RGB", (1024, 768), CREMA)
    d = ImageDraw.Draw(im)
    p = {"cuello": (512, 150), "hombro_d": (440, 160), "hombro_i": (584, 160), "codo_d": (420, 280), "codo_i": (604, 280),
         "muneca_d": (410, 390), "muneca_i": (614, 390), "cadera_d": (470, 400), "cadera_i": (554, 400),
         "rodilla_d": (465, 560), "rodilla_i": (559, 560), "tobillo_d": (462, 720), "tobillo_i": (562, 720)}
    d.ellipse([482, 60, 542, 140], fill=AZUL)
    d.polygon([p["hombro_d"], p["hombro_i"], p["cadera_i"], p["cadera_d"]], fill=AZUL)
    for a, b in (("hombro", "codo"), ("codo", "muneca"), ("cadera", "rodilla"), ("rodilla", "tobillo")):
        for l in ("_d", "_i"):
            d.line([p[a + l], p[b + l]], fill=AZUL, width=44)
    d.rectangle([455, 390, 569, 470], fill=GRIS)  # shorts
    orden = pintar.PUNTOS
    kp = []
    for nombre in orden:
        if nombre in p:
            kp += [p[nombre][0] / 2, p[nombre][1] / 2, 0.9]  # lienzo de DWPose a la mitad
        else:
            kp += [0, 0, 0]
    js = json.dumps([{"people": [{"pose_keypoints_2d": kp}], "canvas_width": 512, "canvas_height": 384}])
    return im, js, p


def rojos(im, caja):
    x0, y0, x1, y1 = caja
    return sum(1 for y in range(y0, y1) for x in range(x0, x1) if im.getpixel((x, y))[0] > 150 and im.getpixel((x, y))[2] < 80)


class PruebaPintar(unittest.TestCase):
    def setUp(self):
        self.im, self.js, self.p = muneco()

    def test_puntos_escalados(self):
        pts = pintar.puntos_de(self.js, *self.im.size)
        self.assertAlmostEqual(pts["codo_i"][0], 604, delta=1)
        self.assertAlmostEqual(pts["rodilla_d"][1], 560, delta=1)
        self.assertNotIn("nariz", pts)  # confianza 0
        self.assertEqual(pintar.puntos_de(json.dumps({"people": []}), 10, 10), {})

    def test_biceps_solo_el_brazo(self):
        out, info = pintar.pintar_musculo(self.im, self.js, "biceps")
        self.assertGreater(info["pintados"], 1000)
        self.assertEqual(info["avisos"], [])
        self.assertGreater(rojos(out, (380, 200, 460, 260)), 300)   # brazo derecho, entre hombro y codo
        self.assertEqual(rojos(out, (380, 300, 460, 390)), 0)       # antebrazo: azul
        self.assertEqual(rojos(out, (480, 200, 540, 380)), 0)       # tronco: azul
        self.assertEqual(rojos(out, (440, 480, 580, 720)), 0)       # piernas: azul

    def test_gemelos_y_cuadriceps_no_tocan_los_shorts(self):
        out, _ = pintar.pintar_musculo(self.im, self.js, "gemelos")
        self.assertGreater(rojos(out, (440, 575, 590, 640)), 300)   # justo bajo la rodilla
        self.assertEqual(rojos(out, (440, 690, 590, 720)), 0)       # tobillos: azul
        out, _ = pintar.pintar_musculo(self.im, self.js, "cuadriceps")
        self.assertEqual(rojos(out, (455, 390, 569, 470)), 0)       # los shorts grises nunca
        self.assertGreater(rojos(out, (440, 480, 590, 540)), 300)

    def test_sombreado_y_contornos(self):
        im = self.im.copy()
        d = ImageDraw.Draw(im)
        d.line([(400, 262), (470, 262)], fill=(10, 10, 10), width=3)            # una línea negra
        d.rectangle([425, 236, 435, 246], fill=(30, 90, 140))                   # azul oscuro (sombra)
        out, _ = pintar.pintar_musculo(im, self.js, "biceps")
        self.assertEqual(out.getpixel((430, 262)), (10, 10, 10))
        oscuro, claro = out.getpixel((430, 241)), out.getpixel((440, 225))
        self.assertGreater(claro[0], oscuro[0])                                  # la sombra sigue siendo más oscura
        self.assertLess(oscuro[2], 80)

    def test_sin_cuerpo_o_musculo_raro(self):
        out, info = pintar.pintar_musculo(self.im, json.dumps({"people": []}), "biceps")
        self.assertEqual(info["pintados"], 0)
        self.assertIn("DWPose", info["avisos"][0])
        _, info = pintar.pintar_musculo(self.im, self.js, "gluteos")
        self.assertIn("no sé dónde", info["avisos"][0])

    def test_no_salta_los_contornos(self):
        """El bíceps no pasa al tronco aunque la cápsula lo toque: hay un contorno negro entre los dos."""
        im = self.im.copy()
        d = ImageDraw.Draw(im)
        d.rectangle([462, 170, 466, 300], fill=(0, 0, 0))  # contorno entre el brazo derecho y el tronco
        d.rectangle([467, 170, 500, 300], fill=AZUL)
        out, _ = pintar.pintar_musculo(im, self.js, "biceps")
        self.assertEqual(rojos(out, (468, 170, 500, 300)), 0)

    def test_tronco(self):
        for m in ("pectoral", "abdominales", "dorsal", "trapecio_superior", "deltoides_lateral"):
            _, info = pintar.pintar_musculo(self.im, self.js, m)
            self.assertGreater(info["pintados"], 100, m)


class PruebaBrazos(unittest.TestCase):
    """Puntos reales de DWPose de la elevación lateral de bg02 (16/11/2026): 427211 bien, 427190 en U y alta."""
    BIEN = {"hombro_d": (312, 164), "codo_d": (220, 181), "muneca_d": (129, 148),
            "hombro_i": (456, 168), "codo_i": (553, 179), "muneca_i": (641, 148)}
    MAL = {"hombro_d": (304, 171), "codo_d": (210, 189), "muneca_d": (126, 139),
           "hombro_i": (448, 175), "codo_i": (547, 189), "muneca_i": (619, 139)}
    CH = {"altura_manos": "hombros", "brazos_rectos": True}

    def test_bien(self):
        r = {c["id"]: c for c in pintar.comprobar_brazos(self.BIEN, self.CH)}
        self.assertTrue(r["altura_manos"]["ok"] and r["brazos_rectos"]["ok"])

    def test_mal(self):
        r = {c["id"]: c for c in pintar.comprobar_brazos(self.MAL, self.CH)}
        self.assertFalse(r["altura_manos"]["ok"])
        self.assertFalse(r["brazos_rectos"]["ok"])
        self.assertIn("por encima", r["altura_manos"]["motivo"])

    def test_sin_puntos_o_sin_checks(self):
        self.assertEqual(pintar.comprobar_brazos(self.BIEN, {}), [])
        r = pintar.comprobar_brazos({}, self.CH)
        self.assertEqual(r[0]["id"], "puntos_brazos")
        self.assertFalse(r[0]["critico"])


if __name__ == "__main__":
    unittest.main()
