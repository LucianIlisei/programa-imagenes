"""Precio orientativo por imagen de salida (US$, nivel de pago estándar).

Fuente: https://ai.google.dev/gemini-api/docs/pricing, consultada el 21/10/2026.
Solo cuenta la imagen de salida: las imágenes de referencia, el texto y el
razonamiento se cobran aparte y suman algo más. La Batch API cuesta la mitad.
"""

from __future__ import annotations

FECHA_PRECIOS = "21/10/2026"

POR_IMAGEN = {
    "gemini-nano-banana-2.1": {"1K": 0.0336, "2K": 0.0504, "4K": 0.113},
    "gemini-3.1-flash-image": {"1K": 0.067, "2K": 0.101, "4K": 0.151},
    "gemini-3.1-flash-lite-image": {"1K": 0.0336},
    "gemini-3-pro-image": {"1K": 0.134, "2K": 0.134, "4K": 0.24},
}


# Precio por millón de tokens (US$), de la misma página: entrada (texto e imágenes),
# salida de texto y razonamiento («thinking»), y salida de imagen.
POR_MILLON = {
    "gemini-nano-banana-2.1": {"entrada": 1.50, "texto": 7.50, "imagen": 30.0},
}
FECHA_PRECIOS_TOKENS = "26/10/2026"

# La Batch API (generar por lotes) cobra la mitad de todo: entrada, razonamiento e imagen
# (página de precios, 29/10/2026).
DESCUENTO_LOTES = 0.5


def coste_de(meta: dict) -> float:
    """Lo que costó una imagen según los tokens que devolvió Google (entrada con las
    referencias, razonamiento e imagen de salida). Si no hay tokens, el precio de la imagen
    (que en una imagen por lotes ya se guarda a mitad de precio)."""
    uso = meta.get("uso") or {}
    tarifa = POR_MILLON.get(meta.get("modelo", ""))
    estimado = float(meta.get("coste_estimado_usd") or 0)
    if not tarifa or not isinstance(uso, dict) or not uso.get("total_output_tokens") and not uso.get("total_input_tokens"):
        return estimado
    if meta.get("por_lotes"):
        tarifa = {k: v * DESCUENTO_LOTES for k, v in tarifa.items()}
    def num(x):
        try:
            return float(x or 0)
        except (TypeError, ValueError):
            return 0.0
    salida_imagen = sum(num(m.get("tokens")) for m in uso.get("output_tokens_by_modality") or [] if m.get("modality") == "image")
    salida_texto = max(0.0, num(uso.get("total_output_tokens")) - salida_imagen) + num(uso.get("total_thought_tokens"))
    coste = (num(uso.get("total_input_tokens")) * tarifa["entrada"] + salida_texto * tarifa["texto"]
             + salida_imagen * tarifa["imagen"]) / 1_000_000
    return coste if coste > 0 else estimado


def precio_imagen(modelo: str, tamano: str) -> float | None:
    return POR_IMAGEN.get(modelo, {}).get(tamano)


def dolares(valor: float) -> str:
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " US$"


def estimar(n_imagenes: int, modelo: str, tamano: str) -> str:
    precio = precio_imagen(modelo, tamano)
    if precio is None:
        return f"{n_imagenes} imágenes (no tengo el precio de {modelo} a {tamano})"
    return (
        f"{n_imagenes} imágenes × {precio:.4f} US$ = unos {dolares(n_imagenes * precio)} "
        f"solo por las imágenes de salida (más entrada y razonamiento; precios del {FECHA_PRECIOS})"
    )
