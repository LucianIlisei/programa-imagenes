# Catálogo de ejercicios — para escribir el CSV de escenas de un canal de ejercicios

> Lo mantiene el Programa de imágenes (Claude Code), desde la v0.11.0 (21/11/2026). Va con `07-catalogo-de-ejercicios.csv`, que se rehace con `herramientas\catalogo_ejercicios.py` cada vez que crece el banco de imágenes. Para el chat de Guiones de Blue Gains.

## Para qué sirve

El programa necesita que **el CSV y las imágenes del canal llamen igual a cada ejercicio**. Con el catálogo:

1. Al añadir el episodio, cada escena con `ejercicio`, `vista` y `fase` busca en el **banco de imágenes del canal** una imagen que ya muestre justo eso. Si la hay, se usa **tal cual, sin generar**. El creador la revisa como las demás.
2. Si no la hay, al pulsar Generar se dibuja con el personaje y el estilo del canal, copiando la pose de la **ilustración de referencia** de ese ejercicio.

## Las columnas que importan en el CSV

`id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,vista,ejercicio,fase,zona_roja,posicion`

- **`ejercicio`**: **exactamente** el valor de la columna `ejercicio` del catálogo, por ejemplo `Barbell_Curl`, `Pushups` o `Wall_Sit`, con sus mayúsculas, guiones y guiones bajos. Si el ejercicio no está en el catálogo, se puede usar un id de Free Exercise DB, pero sale peor (la pose sale de una foto).
- **`vista`**: `frontal`, `lateral`, `espalda` o `tres_cuartos`.
- **`fase`**: `0` = posición inicial y `1` = posición final del movimiento: en un press, los brazos estirados; en un curl, la pesa arriba; en un remo, la barra pegada al cuerpo; en una sentadilla, abajo; en un peso muerto, de pie. En los ejercicios con `estatico = sí` (plancha, sentadilla en la pared…) da igual.
- **`modo`**: `ejercicio` para un ejercicio; `personaje` para el personaje sin ejercicio (de pie, saludando…), con `ejercicio` vacío.
- **`zona_roja`**: el músculo que se pinta de rojo en esa imagen (desde el 23/11/2026 el canal vuelve a pintarlo): un músculo de `musculos.toml` (`biceps`, `triceps`, `pectoral`, `dorsal`, `cuadriceps`, `gluteos`, `isquiotibiales`, `gemelos`, `abdominales`, `deltoides_lateral`…) o la zona escrita en inglés («both forearms, from the elbows to the wrists. The upper arms stay blue»). Vacía = sin rojo.
- **`fondo`** (opcional, última columna): vacía = el gimnasio del canal; `crema` = fondo liso sin suelo (patrocinio, despedidas); o un sitio en inglés («a small bathroom with a mirror and a sink»).
- **`escena_en`**: la pose en inglés, como siempre. Si la imagen sale del banco, el texto no se usa; si se genera, sí. Para un **primer plano** (solo la mano, el brazo o el torso), que el texto diga «close-up of…» (desde la v0.13.4 del programa, así no sale el cuerpo entero).

## Cómo elegir vista y fase

- **Columna `en_el_banco`**: las vistas y fases que ya tienen imagen (por ejemplo `lateral 0 · frontal 1`). Si la escena pide una de esas, **no se genera**: sale la del banco al momento. Conviene pedirlas siempre que encajen con el guion.
- **Columna `ilustracion`**: la vista de la ilustración de referencia. Si hay que generar, **pide esa vista**: el modelo suele copiar la vista de la ilustración aunque el texto pida otra.
- Si las dos columnas están vacías, la pose sale de una foto de Free Exercise DB o de una imagen parecida del canal: hay más riesgo de que salga mal.
- El personaje es siempre el mismo hombre: aunque la ilustración de referencia sea de una mujer, el programa copia solo la pose.
- `material`: lo que lleva en las manos (`dumbbell`, `barbell`, `cable`, `machine`, `kettlebells`, `bands`, `e-z curl bar`, `medicine ball`, `other` = barra, banco o pared sin pesas, `body only` = nada). El texto de `escena_en` no debe contradecirlo.
