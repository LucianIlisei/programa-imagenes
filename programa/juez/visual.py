"""Juez visual: Qwen3-VL 4B, dentro de ComfyUI, mira cada candidata y contesta preguntas CERRADAS en JSON.

Nada de «¿está bien?»: las preguntas salen de los checks de la escena y la respuesta se compara aquí
con lo que se pedía. Probado el 16/11/2026 con las 6 imágenes de muestra (tests/fixtures/juez): unos
4 s por imagen y el mismo veredicto que el creador, sumado al juez de píxeles.

Lo que sabe ver bien: cuántos brazos están levantados, en qué lado de la IMAGEN, la palma, qué zonas
son rojas, líneas de suelo y cosas que sobran. Lo que no: distinguir tres cuartos de frente (por eso
la vista es solo un aviso).
"""
from __future__ import annotations

import json
import re

VISTA_EN = {"frontal": "front", "espalda": "back", "lateral": "side", "tres_cuartos": "three_quarter",
            "front": "front", "back": "back", "side": "side", "three_quarter": "three_quarter"}
PALMA_EN = {"down": {"facing_floor"}, "abajo": {"facing_floor"}, "up": {"facing_up"}, "arriba": {"facing_up"},
            "forward": {"facing_forward"}, "delante": {"facing_forward"},
            "open": {"facing_floor", "facing_up", "facing_forward", "facing_viewer", "open"},
            "abierta": {"facing_floor", "facing_up", "facing_forward", "facing_viewer", "open"},
            "fist": {"fist"}, "puño": {"fist"}, "thumb_up": {"thumb_up"}, "pulgar": {"thumb_up"}}
LADO_EN = {"left": "left", "izquierda": "left", "right": "right", "derecha": "right", "both": "both", "ambos": "both",
           "none": "none", "ninguno": "none"}
SOBRAN_GRAVE = ("text", "letter", "word", "arrow", "number", "logo", "watermark", "label", "person", "people", "second character")
SOBRAN_LEVE = ("ground line", "floor line", "line", "shadow")


def con_mancuernas(material: str) -> bool:
    return "dumbbell" in _norm(material)


# El material de Free Exercise DB que tiene que verse en la imagen → la palabra que lo delata (0.10.11). El curl con
# mancuernas de bg06 salió con una barra y el juez le dio 100 (20/11/2026).
PALABRA_VISIBLE = {"dumbbell": "dumbbell", "barbell": "barbell", "kettlebells": "kettlebell", "e-z curl bar": "bar"}


def material_visible(material: str) -> str:
    return PALABRA_VISIBLE.get(_norm(material), "")


def pregunta(checks: dict, personaje: str, zona: str = "", material: str = "", cuerpo: str = "") -> str:
    """La pregunta para el juez (en inglés). `personaje` es el bloque PERSONAJE del estilo del canal;
    `zona`, la zona roja esperada (o vacío si no hay rojo); `material`, el de Free Exercise DB («dumbbell»…);
    `cuerpo`, «male» o «female» si el personaje del canal es siempre un hombre o una mujer (0.11.3)."""
    campos = [
        '"view": "front" | "back" | "three_quarter" | "side"',
        '"same_character": true | false   (is it ' + personaje.strip().rstrip(".") + "?)",
        *(['"body": "male" | "female"   (male: a man\'s body with a broad flat chest and narrow hips; female: a woman\'s '
           'body with breasts, a narrow waist and wide hips, or a ponytail or long hair)'] if cuerpo in CUERPOS else []),
        '"raised_arms": number of arms lifted away from the body above waist height (0, 1 or 2)',
        '"raised_arm_image_side": "left" | "right" | "both" | "none"   (side of the IMAGE, as the viewer sees it)',
        '"palm_of_raised_hand": "facing_floor" | "facing_up" | "facing_forward" | "facing_viewer" | "fist" | "thumb_up" | "open" | "unclear"',
        '"other_hand": short description of what the other hand does',
        '"red_areas": list of every body area painted red, as precise as possible (e.g. "outer cap of the right shoulder", '
        '"whole upper back", "upper arm like a sleeve", "front of the thighs"), or []',
        '"red_patches": number of separate red patches',
    ]
    if zona:
        campos.append('"red_matches_expected": true | false   (true only if the red covers exactly this area and nothing else: '
                      + zona.strip().rstrip(".") + ")")
        # bg01, 16/11/2026: el rojo salía como una franja en el borde de los shorts y «red_matches_expected» decía true
        campos.append('"red_only_on_clothing_edge": true | false   (true if the red is only a thin band or outline along '
                      'the edge of the shorts or of another piece of clothing, instead of filling the bare muscle itself)')
    if _norm(checks.get("equipo")) or material_visible(material):
        campos.append('"equipment": list of every piece of gym equipment visible anywhere in the image, held or not '
                      '(e.g. "dumbbell", "barbell", "bench", "kettlebell"), or []')
    # Recuento (0.10.5): con las 10 de prueba del 19/11/2026 daba por buenas imágenes con dos personajes o con cuatro
    # mancuernas. Contando, acertó en 58 de 58. Los brazos no: contaba 4 en imágenes normales.
    campos.append('"characters": number of characters (people or figures) in the whole image, count carefully')
    if con_mancuernas(material):
        campos.append('"dumbbells": total number of dumbbells you can see in the whole image, count carefully')
    campos.append('"extra_elements": list of anything that is not the character or the exercise equipment he is using, on '
                  'the plain background (ground line, shadow, text, arrows, other objects), or []')
    return ("You are a strict quality inspector for flat 2D illustrations of a cartoon character. Look ONLY at the "
            "attached image and answer with a single JSON object, no other text:\n{\n " + ",\n ".join(campos) + "\n}")


def leer_respuesta(texto: str) -> dict | None:
    """El JSON de la respuesta, aunque venga con texto alrededor, con ```json o con comas de más."""
    if not texto:
        return None
    t = texto.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    bloque = t[i:j + 1]
    for intento in (bloque, re.sub(r",\s*([}\]])", r"\1", bloque)):
        try:
            d = json.loads(intento)
            return d if isinstance(d, dict) else None
        except ValueError:
            continue
    return None


CUERPOS = ("male", "female")


def _norm(v) -> str:
    return str(v or "").strip().lower()


def _entero(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def evaluar(respuesta: dict | None, checks: dict, zona: str = "", material: str = "", cuerpo: str = "") -> list[dict]:
    """Compara la respuesta con los checks. Cada resultado es {id, ok, valor, motivo, critico}, como
    los del juez de píxeles. Sin respuesta legible: un único fallo no crítico."""
    if respuesta is None:
        return [{"id": "juez_visual", "ok": False, "valor": None, "motivo": "el juez visual no ha dado una respuesta legible",
                 "critico": False}]
    res: list[dict] = []

    def add(id_, ok, valor, motivo, critico):
        res.append({"id": id_, "ok": bool(ok), "valor": valor, "motivo": motivo, "critico": critico})

    if "same_character" in respuesta:
        ok = respuesta.get("same_character") is not False
        add("mismo_personaje", ok, respuesta.get("same_character"),
            "es el personaje del canal" if ok else "no parece el personaje del canal (color, ojos o ropa)", True)

    # 0.11.3: con la ilustración de una mujer como referencia, el modelo copiaba su cuerpo (BG08-013, el good morning)
    visto = _norm(respuesta.get("body"))
    if cuerpo in CUERPOS and visto in CUERPOS:
        ok = visto == cuerpo
        add("cuerpo", ok, visto, ("cuerpo de hombre" if visto == "male" else "cuerpo de mujer") if ok else
            ("tiene cuerpo de mujer y el personaje es un hombre" if cuerpo == "male" else
             "tiene cuerpo de hombre y el personaje es una mujer"), True)

    vista = VISTA_EN.get(_norm(checks.get("vista")))
    if vista:
        vista_vista = _norm(respuesta.get("view"))
        parecidas = {vista, *({"front", "three_quarter"} if vista in ("front", "three_quarter") else set())}
        add("vista", vista_vista in parecidas, vista_vista, f"vista {vista_vista or '?'} (se pedía {vista})", False)

    pedidos = checks.get("brazos_levantados")
    brazos = respuesta.get("raised_arms")
    if pedidos is not None:
        try:
            brazos_n = int(brazos)
        except (TypeError, ValueError):
            brazos_n = None
        add("brazos_levantados", brazos_n == int(pedidos), brazos,
            f"{brazos if brazos is not None else '?'} brazo(s) levantado(s); se pedía(n) {pedidos}", True)

    lado = LADO_EN.get(_norm(checks.get("lado_brazo_levantado_en_imagen")))
    if lado:
        visto = LADO_EN.get(_norm(respuesta.get("raised_arm_image_side")), _norm(respuesta.get("raised_arm_image_side")))
        add("lado_brazo", visto == lado, visto,
            f"brazo levantado en el lado {visto or '?'} de la imagen; se pedía {lado}"
            + (" (lados invertidos)" if {visto, lado} == {"left", "right"} else ""), True)

    palma = _norm(checks.get("palma"))
    if palma in PALMA_EN:
        vista_palma = _norm(respuesta.get("palm_of_raised_hand"))
        add("palma", vista_palma in PALMA_EN[palma] or vista_palma == "unclear", vista_palma,
            f"palma {vista_palma or '?'}; se pedía {palma}", vista_palma != "unclear")

    rojas = respuesta.get("red_areas") or []
    if not isinstance(rojas, list):
        rojas = [str(rojas)]
    if zona:
        coincide = respuesta.get("red_matches_expected")
        add("zona_roja", coincide is True, {"zonas": rojas, "manchas": respuesta.get("red_patches")},
            ("el rojo cae en la zona pedida" if coincide is True else "el rojo no coincide con la zona pedida")
            + (f": {', '.join(map(str, rojas))}" if rojas else ": no hay rojo"), True)
        if respuesta.get("red_only_on_clothing_edge") is True:
            add("rojo_en_borde", False, rojas, "el rojo es solo una franja en el borde de los shorts (o de otra prenda), "
                "no el músculo", True)
    elif checks.get("manchas_rojas_esperadas") == 0:
        add("sin_rojo", not rojas, rojas, "no hay rojo" if not rojas else f"hay rojo y no debería: {', '.join(map(str, rojas))}", True)

    equipo = _norm(checks.get("equipo"))
    if equipo:
        visto = respuesta.get("equipment") or []
        if not isinstance(visto, list):
            visto = [str(visto)]
        visto = [str(v) for v in visto if _norm(v) not in ("", "none", "nothing")]
        if equipo in ("none", "ninguno"):
            add("equipo", not visto, visto, "sin material, como se pedía" if not visto
                else f"lleva material y es un ejercicio sin nada: {', '.join(visto)}", True)
        else:
            ok = any(equipo.rstrip("s") in _norm(v) for v in visto)
            add("equipo", ok, visto, f"material: {', '.join(visto) or 'ninguno'} (se esperaba {equipo})", False)

    palabra = material_visible(material)
    if palabra and not _norm(checks.get("equipo")):
        visto = respuesta.get("equipment") or []
        if not isinstance(visto, list):
            visto = [str(visto)]
        visto = [str(v) for v in visto if _norm(v) not in ("", "none", "nothing")]
        if "equipment" in respuesta:
            ok = any(palabra in _norm(v) for v in visto)
            add("material", ok, visto, f"material: {', '.join(visto) or 'ninguno'}" + ("" if ok else f"; falta: {palabra}"), True)
    esperadas = _entero(checks.get("mancuernas_esperadas"))
    vistas_m = _entero(respuesta.get("dumbbells"))
    if esperadas and vistas_m is not None and con_mancuernas(material) and vistas_m < esperadas:
        add("faltan_mancuernas", False, vistas_m, f"se ven {vistas_m} mancuerna(s) y se pedían {esperadas}", True)

    personajes = _entero(respuesta.get("characters"))
    if personajes is not None:
        add("personajes", personajes <= 1, personajes,
            "un solo personaje" if personajes <= 1 else f"hay {personajes} personajes; tiene que haber uno", True)
    mancuernas = _entero(respuesta.get("dumbbells"))
    if con_mancuernas(material) and mancuernas is not None:
        add("mancuernas", mancuernas <= 2, mancuernas,
            f"{mancuernas} mancuerna(s)" if mancuernas <= 2 else f"hay {mancuernas} mancuernas; como mucho, una en cada mano",
            True)

    sobran = respuesta.get("extra_elements") or []
    if not isinstance(sobran, list):
        sobran = [str(sobran)]
    graves = [s for s in sobran if any(p in _norm(s) for p in SOBRAN_GRAVE)]
    leves = [s for s in sobran if s not in graves and not any(p in _norm(s) for p in ("shadow",))]
    if graves:
        add("sobra_algo", False, sobran, f"sobra: {', '.join(map(str, graves))}", True)
    elif leves:
        add("sobra_algo", False, sobran, f"sobra: {', '.join(map(str, leves))}", False)
    else:
        add("sobra_algo", True, sobran, "no sobra nada" + (" (solo una sombra)" if sobran else ""), False)
    return res


# --------------------------------------------------------------------------
# Las manos, de cerca (0.10.5)
# --------------------------------------------------------------------------
# Con la imagen entera, el juez decía que todas las manos estaban bien (58 de 58, también las 42 malas), y
# preguntándole «¿está bien dibujada?» con la mano recortada, también. Lo que sí distingue, con la mano de cerca:
# si se ven los dedos y cuántas pesas ve. Probado el 19/11/2026 con 58 imágenes y la opinión del creador: de frente
# y de lado, «dedos y 1 o 2 pesas en las dos manos» no dio por buena ninguna mano mala.
def pregunta_mano() -> str:
    return (
        "This is a close-up of one hand of a blue cartoon character in a flat 2D illustration. The hand should be "
        "holding one black hexagonal dumbbell. Answer with a single JSON object, no other text:\n{\n"
        ' "fingers_visible": true | false   (you can see the fingers of the hand),\n'
        ' "fist_around_handle": true | false   (the fingers are closed around a short handle),\n'
        ' "weights": number of black weights on this dumbbell that you can see (0, 1 or 2),\n'
        ' "hand_merged_with_weight": true | false   (the hand disappears into the weight, as if glued to it),\n'
        ' "looks_correct": true | false   (anyone would clearly understand that the hand is gripping a dumbbell, '
        "and it is well drawn)\n}"
    )


def evaluar_mano(respuesta: dict | None) -> dict:
    """{ok, dedos, pesas, motivo} de una mano recortada. Solo cuentan los dedos y las pesas: «looks_correct» y
    «fist_around_handle» decían que sí casi siempre. Sin respuesta legible, no está bien (se hace la pasada)."""
    if respuesta is None:
        return {"ok": False, "dedos": None, "pesas": None, "motivo": "el juez no ha dado una respuesta legible"}
    dedos = respuesta.get("fingers_visible") is True or _norm(respuesta.get("fingers_visible")) == "true"
    pesas = _entero(respuesta.get("weights"))
    ok = dedos and pesas is not None and 1 <= pesas <= 2
    if ok:
        motivo = f"se ven los dedos y {pesas} pesa(s)"
    elif not dedos:
        motivo = "no se ven los dedos (la pesa tapa la mano o está fundida con ella)"
    else:
        motivo = f"ve {pesas if pesas is not None else '?'} pesas"
    return {"ok": ok, "dedos": dedos, "pesas": pesas, "motivo": motivo}


# --------------------------------------------------------------------------
# Miembros de más (0.10.11)
# --------------------------------------------------------------------------
# Con una pregunta solo de contar, en 30 imágenes normales de bg05 y bg06 no dio ninguna falsa alarma (a veces cuenta de
# menos), y cazó la de los cuatro brazos (BG01-015). No ve los miembros de más cuando están mezclados (el crunch de
# bg06, con tres piernas y tres brazos, lo contó como 2 y 2). Contar brazos dentro de la pregunta larga daba falsas alarmas.
def pregunta_miembros() -> str:
    return ("Look closely at this flat 2D cartoon illustration of a blue character. Count carefully, one by one, only "
            "the body parts that are really drawn. Answer with a single JSON object, no other text:\n{\n"
            ' "characters": number of characters,\n'
            ' "hands": total number of hands you can see,\n'
            ' "feet": total number of feet you can see,\n'
            ' "arms": total number of arms you can see,\n'
            ' "legs": total number of legs you can see,\n'
            ' "extra_limbs": true | false   (does any character have more than two arms or more than two legs?)\n}')


def evaluar_miembros(respuesta: dict | None) -> list[dict]:
    """Un fallo importante si el juez ve más de dos manos, pies, brazos o piernas por personaje, o miembros de más.
    Sin respuesta legible, nada (no se suspende por eso)."""
    if not respuesta:
        return []
    personajes = max(1, _entero(respuesta.get("characters")) or 1)
    nombres = {"hands": "manos", "feet": "pies", "arms": "brazos", "legs": "piernas"}
    de_mas = [f"{_entero(respuesta.get(k))} {v}" for k, v in nombres.items()
              if (_entero(respuesta.get(k)) or 0) > 2 * personajes]
    if respuesta.get("extra_limbs") is True or _norm(respuesta.get("extra_limbs")) == "true":
        de_mas.append("miembros de más")
    return [{"id": "miembros", "ok": not de_mas, "valor": {k: respuesta.get(k) for k in nombres},
             "motivo": "brazos y piernas normales" if not de_mas else f"de más: {', '.join(de_mas)}", "critico": True}]


def nota(*listas: list[dict]) -> int:
    """0 a 100: los fallos críticos (pose, lado, palma, rojo, personaje) pesan mucho más que el resto."""
    n = 100
    for lista in listas:
        for c in lista:
            if not c["ok"]:
                n -= 30 if c["critico"] else 8
    return max(0, n)
