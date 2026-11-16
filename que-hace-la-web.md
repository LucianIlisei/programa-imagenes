# Imágenes-Lucian: qué hace la web de imágenes (v0.9.2, 16/11/2026)

> Este documento es para un chat que prepara material para imágenes. Explica qué hace hoy la web en la que el creador genera las ilustraciones de sus vídeos, qué recibe, cómo monta los prompts y qué devuelve. **Al final hay unas preguntas:** con tus respuestas, Claude Code adaptará la web a lo que necesites.

---

## 1. Qué es, en pocas palabras

- Una **web que funciona en el ordenador del creador** (Windows 11, Python, se abre en el navegador en `http://127.0.0.1:8765`). La usa una sola persona.
- Genera las **ilustraciones de los vídeos de YouTube** con la **API de Gemini** de Google (modelo `gemini-nano-banana-2.1`). Ojo: la web es local, pero **las imágenes se generan en los servidores de Google y se pagan** (unos 0,06–0,07 € por imagen a 2K). Hoy no usa ningún modelo instalado en el ordenador.
- Está pensada para el canal **21 Days In**: Gus, una capibara que no sabe decir que no, pasa 21 días en un lugar extremo con Fernando, su helecho. Estilo: cómic-meme tosco, contornos negros muy gruesos, colores planos, sin sombras y sin texto. Los humanos son siluetas sin cara.
- Desde la v0.7 **cada episodio lleva su propio estilo** (sus bloques de prompt y sus imágenes de referencia), con su canal y su título. Así, en el futuro, podría usarse para otros canales con otros estilos.
- **Principio básico:** una imagen por escena, todas aprobadas a mano, nada se borra (cada cambio es una versión nueva) y al final se exporta todo listo para el montaje. No publica nada en internet.

---

## 2. El flujo de un episodio

1. **Añadir el episodio:** se sube el **CSV de escenas** (y, si hay, el **guion plano a plano**). Se elige el canal, el título y de dónde copiar el estilo.
2. **Prompts y coste:** la web enseña, escena por escena, el prompt completo en inglés, qué bloques lleva, qué imágenes adjunta, los avisos y el coste total. El creador pulsa **«Aprobar y generar»** o **«Por lotes, a mitad de precio»** (Google tarda hasta 24 h y cobra la mitad).
3. **Orden de generación automático:**
   - primero los **entornos** (lugares vacíos que se repiten) y los **elementos** (objetos, ropas de Gus y personajes secundarios que se repiten, solos, en 1:1);
   - cuando se aprueba un entorno donde sale Gus, se genera su **plano de escala** (el entorno con Gus de pie, para fijar su tamaño);
   - cada escena **espera** a que estén aprobados su entorno, su plano de escala y todos sus elementos, y entonces se genera sola **con esas imágenes adjuntas**, para que todo cuadre entre planos.
4. **Revisión:** cada imagen se **aprueba** (obligatorio) o se arregla:
   - **Corregir/Editar:** un cambio sobre esa misma imagen, escrito en inglés (hay botones con correcciones habituales).
   - **Regenerar:** desde cero, con una indicación extra opcional.
   - **Editar el prompt:** el prompt completo, cambiado a mano solo para esa versión.
   - **Subir una imagen:** sustituirla por una hecha fuera (gratis).
   - Hay **Storyboard** (una escena cada vez, en orden, con su frase del guion debajo) y **Redo list** (las retocadas que faltan por aprobar).
5. **Exportar:** solo cuando todo está aprobado. Deja una imagen por plano con su id (`E02-006.jpg`), las copias de los planos repetidos, placas de color para los planos de solo texto y `lista-montaje.csv` (orden, id, sección, modo, segundos, archivo y lo que se rotula en edición).

---

## 3. Lo que la web recibe

### 3.1 CSV de escenas (`escenas-epNN.csv`) — el contrato principal

Lo escribe hoy el chat de Guiones. Una fila por ilustración:

```
id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos
```

| Columna | Qué es |
|---|---|
| `id` | `E02-008` (escena), `E02-L01` (entorno), `E02-O03` (elemento) |
| `seccion` | parte del vídeo (`gancho`, `entornos`, `elementos`…) |
| `modo` | tipo de imagen (ver abajo) |
| `fondo_hex` | color de fondo de la paleta (`#9AA7B0`) |
| `seg` | segundos en pantalla |
| `escena_en` | **la descripción en inglés de lo que pasa**: es lo único del CSV que entra en el prompt |
| `en_edicion` | lo que se rotula en el montaje (en español). Nunca va al prompt |
| `entorno` | id del entorno donde pasa la escena (o `salon`, un entorno fijo) |
| `elementos` | ids de los elementos que salen, separados por `\|` |

**Modos:**

| Modo | Qué genera | Formato |
|---|---|---|
| `escena` | plano medio-general con personajes y lugar | 16:9 |
| `primer_plano` | primer plano centrado, fondo liso | 16:9 |
| `objeto` | objeto(s) como protagonista, en su sitio, sin personajes | 16:9 |
| `fondo` | plano de situación vacío, sin personajes | 16:9 |
| `entorno` | lugar vacío que se repite; se aprueba antes que sus escenas y no se exporta | 16:9 |
| `elemento` | objeto, ropa de Gus o personaje secundario, solo, sobre crema `#F4EBCF`; no se exporta | 1:1 |
| `solo_texto` | no se genera: al exportar, placa del color `fondo_hex` | — |
| `repetir:<id>` | no se genera: copia de la imagen aprobada de ese id | — |

**Reglas que conviene saber al escribir `escena_en`:**

- **Palabras que activan bloques:** «Gus» añade la descripción de Gus y adjunta sus imágenes; «Fernando» añade la de Fernando y su imagen; «silhouette(s)» añade las reglas de los humanos. Si no se nombra a alguien, **no sale**.
- **«same shot as E02-002, but…»:** la escena se genera como **edición** de la imagen aprobada de E02-002.
- Elementos fijos que se activan por palabra: `backpack` (mochila roja), `phone`/`smartphone` (móvil), `living room`/`at home` (salón de Gus).
- **Medidas reales en los entornos** (mesa de 75 cm, puerta de 2 m a ras de suelo, litera a 40 cm…): sirven para que Gus (80 cm), Fernando (35 cm) y los adultos (1,7 m) salgan a escala. Si un entorno con Gus no da ninguna medida, la web avisa.
- **Colores escritos:** si la descripción no dice un color, Gemini lo inventa o lo pierde.
- Escribir **solo lo que pasa en la escena**: el estilo lo pone la web. Si se pega un prompt entero, avisa.
- Un elemento es **ropa de Gus** si su descripción dice «Gus», **personaje** si dice «silhouette» y **objeto** en el resto.
- Avisa de ids repetidos, modos desconocidos, colores mal escritos, ids citados que no existen, etc. Acepta CSV de Excel en español (con «;»).

Ejemplo real (ep. 2, un submarino):

```
E02-L01,entornos,entorno,#9AA7B0,,"the crew sleeping area of a submarine, seen from the front: on the left, a stack of three narrow bunks … the bottom bunk is 40 cm above the dark grey floor; … a small grey steel locker, 75 cm tall …; on the right, an open doorway at floor level, 2 m tall …",Literas de la tripulación,,
E02-O02,elementos,elemento,#F4EBCF,,"the window poster alone, front view: a rectangular paper poster of a window with a thick white frame and four panes showing a bright blue sky and a round yellow sun, with a strip of tape on each corner",El póster de la ventana,,
E02-008,gancho,escena,#9AA7B0,2,"closer view of the bottom bunk, 40 cm above the floor: Gus lying on his side on it, hugging Fernando, almost dead, tightly against his chest; …",Contador DAY 14; solo zumbido del submarino,E02-L01,E02-O02
```

### 3.2 Guion plano a plano (`guion-epNN.csv`, opcional)

```
plano,id,tipo,imagen,audio,seg
```

Una fila por plano del vídeo (ilustraciones, fotos, motion, artículos…), con la frase que suena. **Nunca va al prompt:** sirve para revisar cada imagen con su frase y ver la historia entera en orden.

### 3.3 El estilo de cada episodio (dentro de su carpeta)

- `bloques-prompt.toml`: los bloques de texto del prompt, las plantillas por modo, las palabras que activan cada bloque, los elementos fijos, las correcciones habituales y la paleta. Es copia de la sección «Prompt base para imágenes» de la Guía visual.
- `refs/`: imagen maestra de Gus (`gus-master`), su hoja de cinco vistas (`gus-turnaround`), Fernando (`fernando`), referencias de estilo (`estilo/`) y elementos fijos (`elementos/`: mochila, salón, móvil).
- `episodio.json`: canal y título.

---

## 4. Cómo monta cada prompt

El prompt se monta solo, en inglés, en este orden:

1. **Plantilla del modo** con la `escena_en` dentro (por ejemplo, `draw a 16:9 medium-wide shot …: {escena_en}`). Si no sale Gus, una versión que dice «There is no capybara in this image».
2. **STYLE** (siempre): contornos negros gruesos, colores planos, sin sombras, sin texto salvo el «21» del parche de Gus.
3. **GUS** (si sale) + su encuadre según el modo (40 % de la altura en el plano general; con entorno, el tamaño lo da el sitio; en el primer plano, del pecho hacia arriba).
4. **FERNANDO** (si sale) y, si salen los dos, **GUS y FERNANDO** (Fernando mide menos de la mitad que Gus).
5. **HUMANS** (si hay siluetas): sin cara, gris oscuro, ropa de colores planos, 1,7 m.
6. Frase de cada **elemento fijo** o **elemento del vídeo** que salga («The window poster is the one in the attached reference image…»), o **ROPA DE GUS**.
7. **ENTORNO** (misma cámara, mismos objetos en su sitio) y **ESCALA** (el plano de escala solo indica el tamaño de Gus).
8. **BACKGROUND**: color plano `fondo_hex` con 2–3 formas, liso en primeros planos y elementos, o solo el color si hay entorno.
9. Si se regenera con indicación extra: `Additional direction for this image: …`.

**Imágenes adjuntas:** imagen maestra y hoja de vistas de Gus (si sale; si no, la maestra «solo por el estilo»), Fernando, cada elemento aprobado, el entorno aprobado y su plano de escala. Límite del modelo: **14 por petición, como mucho 4 de personajes y 10 de objetos/lugares**.

Ejemplo real de lo que se envía para E02-008 (6 imágenes adjuntas: Gus, su hoja de vistas, Fernando, el póster, las literas y el plano de escala de las literas):

```
Using the attached images as the exact reference for character and drawing style, draw a 16:9 medium-wide shot that shows the characters and the place around them: closer view of the bottom bunk, 40 cm above the floor: Gus lying on his side on it, hugging Fernando, almost dead, tightly against his chest; … Draw the characters, furniture and objects at their real-life sizes relative to each other.

Draw it in the same crude meme-comic style as the attached reference: very thick, bold black outlines like a felt-tip marker, flat colors only, no shading, … No text, letters or numbers anywhere, except the "21" on Gus's chest patch.

Gus is the capybara in the attached reference images; keep him identical. Chubby brown blob body … Gus is about 80 cm tall …

Gus's size comes from the place, not from the frame: he is about 80 cm tall, so he reaches just above a 75 cm table and to about 40% of the height of a 2 m door. …

Fernando is the potted fern in the attached reference image; keep him identical … about 35 cm tall, pot included. …

Fernando is much smaller than Gus: … his pot is smaller than Gus's head.

The window poster is the one in the attached reference image with the cream background: keep the same shape, proportions and colors, drawn at real-life size in this scene. Do not copy the cream background.

This scene takes place in the place shown in the attached reference image with no characters: keep the same layout and the same objects … Keep the same camera and framing as that image …

The image with Gus standing in this place only shows how big he is compared with the place: … Do not copy his pose, position or clothes from that image …

The background color is #9AA7B0.
```

Los cambios de estos bloques los aprueba siempre el creador, y se apuntan con fecha en la Guía visual.

---

## 5. Las otras herramientas de la web

- **Laboratorio (de cada episodio):** pruebas a 1K con el estilo del episodio (tipo de imagen, color de la paleta, descripción, indicación extra), viendo el prompt en directo. «Probar una fila de este episodio» carga una fila del CSV con su entorno y sus elementos. Un entorno o elemento que sale bien se puede **aprobar para el episodio** sin volver a generarlo.
- **Estilo (de cada episodio):** enseña los bloques, su fecha, las referencias y los elementos fijos. Comprueba que los bloques coinciden con la Guía visual. Copia el estilo de otro episodio.
- **Imágenes (el «Estudio»):** crear o editar imágenes sueltas **sin las reglas de ningún episodio**, como en Higgsfield. El prompt va tal cual (opcionalmente con el bloque STYLE), hasta 14 imágenes adjuntas (subidas, arrastradas o pegadas), formatos de 1:1 a 21:9 y 1K, 2K o 4K. Permite seguir editando sobre el resultado y **guardarlo como referencia** de un episodio (imagen maestra, Fernando, un elemento fijo o estilo).
- **Biblioteca:** un «episodio» especial con prompts fijos: hoja de 8 expresiones de Gus y hoja de 4 estados de Fernando.
- **Quitar el fondo** de una imagen aprobada (para recortables).
- **Lo gastado:** en euros, por episodio, Laboratorio, Estudio y mes, con la media por imagen, ajustable con el saldo real de Google.
- **Ajustes:** clave, modelo, resolución (1K/2K/4K), imágenes a la vez, razonamiento, moneda.

---

## 6. Números de referencia

- Ep. 1: ~205 filas en el CSV y ~306 planos en el guion. Ep. 2: ~243 filas y ~341 planos.
- Coste real: ~0,056 US$ por imagen a 1K y ~0,068 US$ a 2K (incluye referencias y razonamiento). Por lotes, la mitad.
- Cada imagen tarda unos 15–30 s; se pueden pedir varias a la vez.

---

## 7. Lo que la web **no** hace hoy

- No genera con modelos locales (Stable Diffusion, Flux, ComfyUI…): solo con Gemini, por internet y pagando.
- No hace vídeo, animación, motion graphics, voz ni música.
- No hace **miniaturas** de YouTube (está pedido y sin empezar; las reglas están en la Guía visual: Gus grande a la derecha con cara exagerada, fondo plano saturado con un objeto del lugar y hueco a la izquierda para un máximo de cuatro palabras, que se rotulan en edición).
- No genera varias variantes por escena para elegir: una por escena y, si no vale, se corrige o se regenera.
- No pone texto fiable dentro de las imágenes (Gemini cambia las letras): el texto se rotula en el montaje.
- No escribe los guiones ni los CSV: los recibe.
- Solo formatos horizontales 16:9 en los episodios (1:1 en los elementos); el Estudio sí admite otros (9:16, 4:5…).
- No publica ni sube nada a YouTube ni a redes.

---

## 8. Lo que necesito de ti (para pasárselo a Claude Code)

Cuéntame qué produces tú y qué te haría falta de la web. Por ejemplo:

1. **Qué vas a preparar:** ¿CSV de escenas como el de arriba, prompts sueltos, miniaturas, hojas de personaje, otra cosa? ¿Para el canal 21 Days In o para otro canal con otro estilo?
2. **Formato de entrega:** ¿te vale el CSV actual tal cual? Si no, qué columnas o modos nuevos necesitarías (y un ejemplo de 3–5 filas).
3. **Estilo:** si es otro canal o personaje, sus bloques de prompt (en inglés), las palabras que los activan, sus imágenes de referencia y su paleta.
4. **Tipos de imagen nuevos:** miniaturas, formato vertical 9:16 para Shorts, recortables con fondo transparente, hojas de expresiones, varias variantes para elegir…
5. **Dónde generar:** ¿seguir con Gemini o quieres que la web use otro generador (por ejemplo, uno instalado en el ordenador)? Si es otro, cuál.
6. **Qué quieres recibir de vuelta:** carpetas, nombres de archivo, una lista para el montaje, otro formato…
7. **Lo que te sobra o te molesta** de cómo funciona hoy.

Responde, si puedes, con esta forma para que sea fácil programarlo:

```
## Qué necesito
- …
## Ejemplo de lo que te daré
(3–5 filas o prompts reales)
## Qué quiero recibir
- …
## Prioridad
1. … 2. … 3. …
```
