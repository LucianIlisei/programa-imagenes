# Guía visual — 21 Days In

> La leen los chats del Programa de imágenes y de Miniaturas. Última actualización: 9 de noviembre de 2026 (colores de maqueta en 2D en prueba para el ep. 2; el estilo maqueta en 3D se descarta). Antes, el 6/11/2026 (guía de miniaturas nueva, dada por el creador en el chat de Guiones, y el concepto «NO SUN» del ep. 2). Antes, el 31/10/2026: siluetas con la ropa de color; cambio pedido por el creador en el chat de Guiones. Antes, el 30/10/2026: plano de escala y tamaño de Gus con entorno.
> Se actualiza cada vez que se aprueba un estilo, un personaje, un color o una miniatura. Los prompts van siempre en inglés.

**Imágenes de referencia.** La imagen maestra de Gus (`gus-master.jpg`, 2400×1792, fondo crema) y la hoja de vistas (`gus-turnaround.jpg`, Higgsfield, con marca de agua) están en los archivos de este proyecto y en la [Biblia completa](https://claude.ai/artifact/HjB1AgAUB1EoVr8FiLUgnr), sección "Estilo visual". Se adjuntan en **todas** las peticiones en las que sale Gus. El 21/10/2026 se decidió quitar la sombra de debajo de los pies. Ese mismo día el creador hizo en el Estudio del programa versiones nuevas sin sombra y **sin marca de agua**, a partir de la imagen original de Gemini, y las puso en `refs\` con el mismo nombre: la imagen maestra (896×1200) y la hoja de vistas (1584×672, 21:9). Falta subirlas también a los archivos del proyecto.

## Paleta de colores (con códigos si los hay) y estética

**Estética:** meme dibujado a mano, aprobada el 20/10/2026 para distinguirse del contenido pulido hecho con IA.

- Contorno negro muy grueso, uniforme y seguro, como de rotulador, con alguna irregularidad leve.
- Colores planos: sin sombras, brillos, degradados, texturas ni efectos de luz.
- Formas mínimas, casi sin líneas interiores. Pequeñas imperfecciones (un ojo algo más grande que el otro).
- Sin sombra bajo los pies, ni siquiera garabatos (decidido el 21/10/2026; antes llevaba garabatos grises).
- Fondos casi vacíos: un color plano y como mucho 2–3 objetos sencillos con contorno negro grueso, **rellenos de su propio color plano**, no solo líneas negras (decidido el 21/10/2026).
- La luz de una linterna o lámpara es un triángulo plano amarillo pálido.
- Dos tipos de plano, como en un cómic: **plano general** al llegar a un sitio (2–3 objetos que sitúan) y **primer plano** el resto del tiempo (Gus sobre el color plano).
- **Los objetos salen en su sitio**, con un fondo sencillo que diga dónde están, como cuando sale Gus pero sin él. Solo los primeros planos van sobre el color plano, sea de un personaje o de un objeto visto de cerca, por ejemplo un billete donde se rotula texto en edición (decidido el 22/10/2026).
- En el plano general, Gus ocupa más o menos **el 40 % de la altura de la imagen y nunca más de la mitad**, entero y con aire por encima de la cabeza y por debajo de los pies, **a su tamaño real**: los muebles se ven grandes a su lado y pueden quedar cortados por el borde. Solo en un primer plano puede ocupar casi toda la altura (decidido el 22/10/2026 a las 19:07: con «acercar la cámara», en una escena sin muebles, Gus llenaba casi toda la altura; el creador lo quiere un 30 % más pequeño y, tras la primera prueba con «la mitad y nunca más del 60 %», un poco más pequeño todavía. Sustituye a «se acerca la cámara»).
- **Escala:** todo se dibuja a su tamaño real. Gus mide unos 80 cm, algo más que una capibara de verdad, y a una persona adulta le llega a la mitad o un poco menos (decidido el 21/10/2026).
- El color del fondo cuenta la historia: en cada lugar cambia con los días y vuelve al verde de casa al final.

**Paleta:**

| Uso | Color | Hex | Estado |
| --- | --- | --- | --- |
| Casa y color de marca | Verde salvia claro | `#D5E8C8` | Decidido |
| Foto de perfil, banner y miniaturas de marca | Verde medio | `#7FB77E` | Decidido |
| Hojas de referencia de personaje | Crema neutro | `#F4EBCF` | Decidido |
| Submarino | Gris acero | `#9AA7B0` | Decidido |
| Antártida, llegada y días 1–7 | Azul grisáceo frío claro | `#B8C7D3` | Propuesto |
| Antártida, días 8–11 | Azul grisáceo medio | `#7D90A3` | Propuesto |
| Antártida, días 12–20 y noche polar | Azul noche | `#1F2838` | Propuesto |
| Fiesta de Midwinter | Arena cálida | `#EBC9A0` | Propuesto |
| Primer sol de agosto | Dorado | `#F2C66D` | Propuesto |
| Primavera antes de volver | Azul hielo claro | `#D6E8F2` | Propuesto |
| Cueva | Gris pardo oscuro | `#5B5048` | Propuesto |
| Espacio | Índigo muy oscuro con estrellas | `#1B1F3B` | Propuesto |
| Ep. 1: parka del traje polar de Gus (E01-O02) | Mostaza | `#E3B23C` | Decidido (22/10/2026) |
| Ep. 1: bañador de Gus (E01-O09) | Turquesa | `#3FB8AF` | Decidido (22/10/2026) |
| Ep. 1: envoltorio de la chocolatina (E01-O01) | Dorado | `#E8B923` | Decidido (22/10/2026) |
| Ep. 1: avioneta de esquís (E01-O03) | Blanca, con morro, cola y franja rojos | — | Decidido (22/10/2026) |

- Los "propuestos" son valores iniciales sin aprobar por el creador.
- La chaqueta de Gus es azul marino `#394261`: los fondos nocturnos deben ser bastante más oscuros para que no se funda.
- No usar de fondo melocotón ni naranja (el gorro se perdería) ni verde intenso (taparía a Fernando).

## Personajes y elementos recurrentes (descripción física completa de cada uno)

**Gus** (colores medidos sobre la imagen maestra):

| Elemento | Cómo es | Color |
| --- | --- | --- |
| Tamaño | Unos 80 cm, algo más que una capibara real; a una persona adulta le llega a la mitad o un poco menos | — |
| Cuerpo | Mancha rechoncha con brazos y patas cortos y gruesos; casi sin líneas interiores | Marrón `#B0774C` |
| Hocico | Grande, rectangular redondeado; dos rayitas por nariz y boca en línea recta | Tostado claro `#D5A66B` |
| Ojos | Blancos, grandes y redondos, pupila negra diminuta, uno algo más grande; cejas de preocupación. En pánico, pupilas aún más pequeñas | Blanco y negro |
| Orejas | No se ven: quedan bajo el gorro en todas las vistas | — |
| Gorro | De lana, con banda gris oscuro y una linterna frontal redonda delante | Naranja `#E47A30` |
| Chaqueta | Lisa, sin costuras ni pliegues, con una sola línea vertical central | Azul marino `#394261` |
| Parche | Redondo, con "21", en el lado derecho del pecho visto de frente; solo visible de frente y en tres cuartos | Crema `#FBF2DF` |
| Sombra | Ninguna: sin garabatos ni sombra bajo los pies (desde el 21/10/2026) | — |
| Mochila | Grande y abultada, con un bolsillo delante, dos correas gris oscuro y la tapa que casi no cierra. Es lo único que lleva: no hay maleta (decidido el 22/10/2026). La lleva siempre que viaja o llega a un sitio nuevo, para que haya continuidad (pedido por el creador el 22/10/2026). Es un elemento fijo (ver «Elementos fijos y entornos») | Rojo `#C8413B` |

El naranja del gorro es su color identificativo.

**Fernando:** helecho en maceta. Maceta de terracota `#D9774A`, unas pocas frondas verde intenso `#3E9B4F`, contorno grueso, sin cara. Mide unos 35 cm con la maceta, menos de la mitad que Gus (decidido el 22/10/2026). Estados: sano, mustio y casi muerto; la hoja de estados añade un cuarto, frondoso: el doble de frondas, pero con la misma maceta y el mismo tamaño.

**Fernando, referencia:** `refs\fernando` en el programa de imágenes. Se crea en el Estudio, adjuntando la imagen maestra de Gus solo para el estilo, con este prompt:
```
Using the attached image only as a reference for the drawing style, draw Fernando, a small potted fern, alone and centered, front view, on a flat pale cream background (#F4EBCF). A simple orange terracotta pot (#D9774A) with a thick rim, and six or seven bright green fronds (#3E9B4F) that arch up and out, each one a simple long leaf shape with a few notches along the edges. Healthy and full, but still simple. Same crude meme style as the reference: very thick, bold black outlines like a felt-tip marker, flat colors only, minimal interior lines, a slightly imperfect hand-drawn look. No shading, no gradients, no textures, no highlights, no shadow under the pot. No face, no eyes. No text. Do not draw the capybara or anything else.
```
Hoja de estados, adjuntando ya la referencia de Fernando. Incluye un cuarto estado, frondoso, para cuando vuelve a casa: con el doble de frondas, pero con la misma maceta y el mismo tamaño, unos 35 cm (decidido el 22/10/2026, porque con «huge and bushy» Gemini lo dibujaba más grande que Gus):
```
Using the attached image as the exact reference, draw this same potted fern four times side by side, evenly spaced, all the same size and standing on the same ground line, on a flat pale cream background (#F4EBCF): 1) healthy, exactly like the reference; 2) wilting: the fronds drooping over the rim, two of them turning yellow-brown; 3) almost dead: only two limp brown fronds and one small green one left; 4) bushy, with twice as many fronds, in the same pot and at the same size, about 35 cm tall. Same crude meme style: very thick black outlines, flat colors, no shading, no shadow, no face, no text.
```

**Humanos:** siluetas simples sin cara, con contorno grueso. La cabeza, la cara y las manos son de un solo gris oscuro, sin rasgos. La ropa, el gorro y los zapatos van en sus propios colores planos, los que diga la escena (desde el 31/10/2026). Casi no salen; cuando salen, un adulto mide unos 1,7 m, algo más del doble que Gus. Las personas reales solo aparecen en fotos reales.

**Elementos de edición** (se montan en edición, no se piden a Gemini): contador de días en una esquina fija como calendario de hojas; marcador "Gus thinks / Reality"; medidor de snacks; medidor de Fernando (verde, amarillo, rojo); textos rotulados a mano en negro, a veces tachados en rojo; fotos reales como polaroid pegada con celo o con borde dibujado; subrayado amarillo de rotulador sobre artículos.

## Elementos fijos y entornos

Decidido el 22/10/2026. Así los sitios y objetos que se repiten salen siempre iguales.

**Elementos fijos del canal:** salen en todos los vídeos. Cada uno se crea una vez en el Estudio del programa de imágenes (con la imagen maestra de Gus adjunta solo para el estilo) y se guarda con «Guardar como referencia». La imagen vive en `refs\elementos\<id>.png` (o `.jpg`). Desde entonces, el programa la adjunta en las escenas cuya descripción usa alguna de sus palabras, y añade su frase al prompt. Los objetos se adjuntan en escenas, primeros planos y objetos; los entornos, en escenas, objetos y fondos.

| Elemento | Id | Tipo | Palabras que lo activan | Cómo es | Estado |
| --- | --- | --- | --- | --- | --- |
| Mochila de Gus | `mochila` | objeto | «backpack» | Mochila de montaña roja `#C8413B`, grande y abultada, un bolsillo delante, correas gris oscuro, la tapa casi sin cerrar | Hecha (22/10/2026) |
| Salón de Gus | `salon` | entorno | «living room», «at home», o `salon` en la columna entorno del CSV | Habitación vista de frente como una caja abierta (pared del fondo, parte de las laterales, techo y suelo con las esquinas en líneas rectas), todo verde salvia `#D5E8C8`; puerta marrón `#926B4C` a la izquierda, ventana cuadrada de cuatro cristales azul claro `#6DACD4` con marco beige al fondo, sofá naranja de dos plazas `#DF722D` a la derecha y alfombra beige `#C4C19A`. Sin planta: Fernando entra solo cuando la escena lo nombra (elegido por el creador el 22/10/2026 a partir de una prueba del Laboratorio). En la referencia guardada la ventana salió azul oscuro | Hecho (22/10/2026) |
| Móvil de Gus | `movil` | objeto | «phone», «smartphone» | Smartphone gris oscuro de esquinas redondeadas, pantalla azul claro vacía | Hecho (22/10/2026) |

Fernando también es fijo, pero tiene su propio bloque y su referencia (`refs\fernando`).

**Frase que se añade al prompt** cuando se adjunta cada objeto (va detrás de los personajes):

- Mochila de Gus:
  ```
  Gus's backpack is the red backpack in the attached reference image: keep the same shape and the same red color, drawn to scale with Gus.
  ```
- Móvil de Gus:
  ```
  Gus's phone is the one in the attached reference image: same shape and colors.
  ```

**Prompts para crearlos** (en el Estudio, formato indicado y 2K):

- Mochila de Gus (1:1):
  ```
  Using the attached image only as a reference for the drawing style, draw Gus's backpack alone and centered, front view, on a flat pale cream background (#F4EBCF): a big, overstuffed red hiking backpack (#C8413B) drawn as one rounded, bulging shape, with one front pocket, two dark grey shoulder straps and a top flap that barely closes. Same crude meme style as the reference: very thick, bold black outlines like a felt-tip marker, flat colors only, minimal interior lines, a slightly imperfect hand-drawn look. No shading, no gradients, no textures, no shadow, no logos, no text. Do not draw the capybara or anything else.
  ```
- Salón de Gus (16:9):
  ```
  Using the attached image only as a reference for the drawing style, draw an empty 16:9 wide shot of Gus's living room with no characters, seen from the front at eye level like a simple open box: the back wall, part of the two side walls, the ceiling and the floor, with the corners drawn as simple straight lines. The walls and the floor are one flat sage green color (#D5E8C8). A plain brown door (#926B4C) on the left wall, a square window with four light blue panes (#6DACD4) and a thin beige frame on the back wall, an orange two-seat couch (#DF722D) on the right, and a pale beige rug (#C4C19A) on the floor in front of the couch. Lots of empty floor in the middle where a small character will stand. Everything drawn at real-life size, with very thick black outlines like a felt-tip marker, every object filled with its own flat color, minimal interior lines and a slightly imperfect hand-drawn look. No shading, no gradients, no textures, no shadows, no text.
  ```
- Móvil de Gus (1:1):
  ```
  Using the attached image only as a reference for the drawing style, draw Gus's phone alone and centered, front view, on a flat pale cream background (#F4EBCF): a simple dark grey smartphone with rounded corners and a plain light blue screen with nothing on it. Same crude meme style as the reference: very thick, bold black outlines like a felt-tip marker, flat colors only, no shading, no gradients, no highlights, no reflections, no shadow, no logos, no icons, no text. Do not draw the capybara or anything else.
  ```

**Entornos de cada vídeo:** son los lugares que salen en 3 escenas o más de un episodio (la habitación de una base, el exterior de una estación con la cúpula del telescopio…). Van en el CSV de escenas (formato en la Guía de guiones):
- Cada entorno es una fila de modo `entorno` con la descripción del lugar vacío y sus 2–4 objetos.
- Cada escena que pasa allí lleva el id del entorno en la columna `entorno`.

Cómo funcionan en el programa:
- Al pulsar «Aprobar y generar», se generan primero los entornos, vacíos y sin personajes.
- Cuando el creador aprueba un entorno, se genera solo su **plano de escala** (el entorno con Gus de pie, en una pose neutra), si en ese sitio sale Gus. Cuando lo aprueba, se generan solas las escenas que pasan allí, con las dos imágenes adjuntas y los bloques ENTORNO y ESCALA. Las escenas sin Gus solo llevan el entorno. Desde el 30/10/2026; los episodios con bloques anteriores siguen como antes.
- Los objetos y su sitio se mantienen, pero el color de fondo puede cambiar con los días.
- Los entornos son referencias: no se exportan para el montaje.

**Elementos de cada vídeo** (desde el 22/10/2026): son los objetos, las ropas o disfraces de Gus y los personajes secundarios (una silueta con algo que la distingue) que salen en 3 escenas o más de un episodio. En el ep. 1: la chocolatina dorada, Gus con el traje polar, la avioneta, la médica, el cocinero, Gus en albornoz, con el disfraz de pingüino, con la bata pequeña y en bañador con sombrilla. Van en el CSV de escenas:
- Cada elemento es una fila de modo `elemento` (id `E01-O01`…), con el elemento solo, de frente y entero, sobre el crema `#F4EBCF`.
- Cada escena en la que sale lleva su id en la columna `elementos` (varios, separados por `|`).

Cómo funcionan en el programa:
- Se generan primero, junto a los entornos, en 1:1 y con la plantilla `elemento`. Si sale Gus (su ropa o un disfraz), con su imagen maestra y la hoja de vistas como referencia de personaje y el bloque GUS. Si no, con la imagen maestra solo por el estilo.
- Una escena espera a que estén aprobados su entorno y todos sus elementos, y se encarga sola cuando lo están.
- En la escena se adjunta la imagen aprobada de cada elemento y se añade su frase: ELEMENTO DEL VÍDEO para objetos y siluetas, o ROPA DE GUS para su ropa (con la imagen maestra adjunta, como siempre).
- El modelo admite hasta 4 imágenes de personajes (Gus, su hoja de vistas, sus ropas y las siluetas) y 10 de objetos y lugares, 14 en total. Si una escena pasa de 4 personajes, el programa quita la hoja de vistas y, si aún pasa, avisa.
- Los elementos son referencias: no se exportan para el montaje.
- Los colores nuevos de un elemento (una parka, un bañador…) son propuestas hasta que el creador los aprueba en el Laboratorio; entonces pasan a la paleta.

**Frases de los elementos de cada vídeo** (van detrás de las de los elementos fijos y antes de ENTORNO):

- ELEMENTO DEL VÍDEO (objetos y siluetas). `{nombre}` lo saca el programa de la descripción del elemento, de lo que va antes de «alone» («the small plane alone, side view: …» → «The small plane»):
  ```
  {nombre} is the one in the attached reference image with the cream background: keep the same shape, proportions and colors, drawn at real-life size in this scene. Do not copy the cream background.
  ```
- ROPA DE GUS (cuando el elemento es ropa o un disfraz de Gus, es decir, su descripción dice «Gus»):
  ```
  In this scene Gus wears the outfit shown in the attached reference image of Gus with the cream background: take from that image only what he wears and carries, with the same shapes and colors. His face and body still follow his main reference image. Do not copy the cream background.
  ```

## Miniaturas: estilo y composición

**Guía de miniaturas** (dada por el creador el 6/11/2026, «apply to every thumbnail I ask for»; sustituye a la composición de antes, que queda abajo):

- **Formato:** 16:9.
- **Dibujo:** 2D plano con aspecto hecho a mano, contorno negro grueso y limpio, colores planos e intensos y un sombreado de celuloide sencillo. Sin 3D, sin aspecto realista y sin texturas de foto. Es más pulido que el de las escenas del vídeo, que siguen con su estilo meme sin sombras ni brillos.
- **Cámara:** vista alta en tres cuartos, desde arriba, como si se mirara un mundo pequeño.
- **Color:** la escena es oscura (azul marino profundo, carbón, casi negro). Solo uno o dos elementos son vivos y saturados, y son los que cuentan la historia: agua que brilla en turquesa y azul, un líquido de neón, ventanas naranjas o una aurora verde. Los brillos son formas planas y brillantes con un halo suave. Mucho contraste entre lo oscuro y lo vivo.
- **Composición:** una sola acción principal, donde apunta la flecha. El personaje es pequeño pero se ve bien, para que el sitio parezca grande. Mucho espacio para el texto y nada recargado.
- **Personajes:** monos, con caras sencillas y expresivas. Nunca personas reales, mascotas que existan ni personajes con copyright.
- **Texto:** una o dos palabras en inglés, enormes, blancas, en una sans-serif muy gruesa, arriba a la derecha. Completa el título del vídeo y nunca lo repite. Sin números, salvo que el creador confirme que están comprobados. El «21» del parche de Gus es parte del personaje.
- **Flecha:** una sola, blanca y dibujada a mano, que apunta al detalle clave.
- **Nunca:** logotipos, banderas, marcas, más texto, sangre ni caras reales.
- **Ejemplo** (el creador, 6/11/2026): el ep. 1 en este estilo, con «ALONE». Concordia de noche con las ventanas naranjas, una aurora verde arriba, agua turquesa entre el hielo a la derecha y Gus pequeño en el centro, con la chaqueta azul marino, la bufanda roja y escarcha en el hocico; la flecha sale del texto y apunta a Gus.
  - **Correcciones para que cuadre con la realidad y con el vídeo** (chat de Guiones, 6/11/2026, pedidas por el creador): la base eran barracones alargados y en el vídeo Concordia son dos torres redondas unidas por una pasarela, sobre patas; en Dome C no hay mar, agua, rocas ni montañas, solo nieve plana; y fuera de la base Gus lleva el traje polar (E01-O02). Las cosas vivas quedan en la aurora y las ventanas naranjas. Prompt de edición, con la miniatura adjunta:
    ```
    Edit the attached thumbnail. Keep the same drawing style, the same high three-quarter camera, the same dark night colors, the green aurora at the top, the white "ALONE" text and the white arrow exactly as they are. Change only these things, so the place looks like the real Concordia station at Dome C, in Antarctica:

    1. Replace the long arched huts on the left with Concordia station: two big round towers, three floors tall, side by side and joined by a short covered walkway, standing on short legs above the snow. Their walls are white with a red band around the bottom, which look pale blue-grey in the dark, with rows of small square windows glowing warm orange and one heavy door at the bottom of one tower. Keep the station in the same place on the left and at about the same size.
    2. Replace all the open water, the ice cliffs and the floating ice blocks on the right with flat snow. Dome C is a flat, endless snow plateau more than 1,000 km from the sea: there is no water anywhere.
    3. Remove the rocks, the dark rocky ground and the slopes. The ground everywhere is flat dark blue-grey snow with low wind-carved ridges, all the way to a flat, empty horizon with no mountains and no hills.
    4. Let the green of the aurora reflect softly on the snow, so the aurora and the orange windows are the only vivid colors.
    5. Gus stays in the same place and at the same small size, with the same face and the same frost on his snout, but he wears his polar outfit: a huge puffy mustard-yellow parka that reaches his knees, with his round cream "21" patch on the chest, thick dark grey mittens and chunky dark grey snow boots, and his orange beanie with the headlamp. No red scarf.

    Do not change anything else. No new text, letters or numbers, except the "21" on Gus's patch.
    ```
- **Dónde se hacen:** en Imágenes, sin las reglas de ningún episodio (los bloques STYLE y BACKGROUND de las escenas prohíben las sombras y los brillos). Se adjuntan solo la imagen maestra de Gus, la de Fernando y una miniatura ya hecha en este estilo, como ejemplo de estilo (elegido por el creador el 6/11/2026); los elementos del episodio van descritos con palabras en el prompt. YouTube admite miniaturas de hasta 2 MB: se exporta en JPG de 1280×720 o más.

- **Lo que gusta al creador** (6/11/2026): la miniatura del submarino abierto como una casa de muñecas, con un solo cuarto encendido, le encantó. La de Concordia corregida, con las torres enteras sobre la nieve plana, le pareció más simple y menos divertida que la primera. Funciona mejor el sitio abierto por dentro, con muchos detalles pequeños a oscuras y una sola luz que cuenta la historia.
- **Ep. 1 — concepto «casa de muñecas»** (6/11/2026): Concordia abierta por dentro, a oscuras, con solo el cuarto de Gus encendido y la lámpara sobre Fernando. **Descartado** por el creador: «muy aburrida de concepto». Lo que funciona en la del submarino no es solo el corte, sino el chiste: un póster de una ventana con sol en un sitio sin ventanas ni sol. **Cada miniatura necesita su chiste o su contraste**, no solo un sitio bonito.
- **Ep. 1 — concepto «el té que se congela»** (chat de Guiones, 6/11/2026; propuesto, sin aprobar): Gus, pequeño, con el traje polar en la meseta de noche, acaba de lanzar al aire un termo de té hirviendo, y se convierte en una nube enorme de cristales de hielo que brilla. Él la mira con cara de pánico y asombro. Es el truco que sale en el vídeo (planos 121–126) y que hizo de verdad la médica de Concordia en 2024 (foto de la ESA). Texto «FROZEN»; «-84°C» solo si el creador lo confirma (−84,1 °C en julio de 2026, SnowBrains). Fernando no sale, porque fuera moriría. Se adjuntan Gus y la miniatura del submarino, solo por el estilo. Prompt:
    ```
    Create a 16:9 YouTube thumbnail. The attached image of Gus, the capybara, is the character reference: keep him identical (same face and body, orange beanie with a round headlamp). Use the attached submarine thumbnail only as a reference for the drawing style, the dark colors, the glow and the lettering: do not copy the submarine, the ocean or anything else from it.

    Style: flat 2D cartoon with a hand-drawn look, thick clean black outlines, flat bold colors and simple cel shading. No 3D, no realistic rendering, no photo textures.

    Camera: a high three-quarter top-down view, like looking down at a small world.

    Scene: the Antarctic polar night on a flat, endless snow plateau: dark blue-grey snow with low wind-carved ridges all the way to a flat, empty horizon, with no mountains, no rocks and no water. Far behind, on the left, Concordia station, small: two round towers on short legs joined by a short covered walkway, with a few small windows glowing warm orange. In the middle of the image, on the snow, stands Gus, small but clearly visible, in his polar outfit: a huge puffy mustard-yellow parka that reaches his knees, with his round cream "21" patch on the chest, thick dark grey mittens, chunky dark grey snow boots and his orange beanie with the headlamp switched on. He has just thrown a whole thermos of boiling tea up into the air, and it has turned instantly into a huge exploding cloud of ice crystals: a big sparkling arc high above him, much bigger than Gus, drawn as bright flat icy white and turquoise shapes with a soft glowing halo, lit from below by the flat yellow beam of his headlamp. The empty thermos is still in his raised mitten. Gus looks up at the cloud with huge round eyes, tiny pupils and his mouth wide open, half amazed and half terrified, with frost on his snout and eyebrows.

    Color: the scene is dark, in deep navy, charcoal and almost black. Only the glowing ice cloud and the small orange windows are vivid and saturated. Strong contrast between the dark night and the glowing ice cloud.

    Composition: Gus and his exploding ice cloud are the one clear focus. Gus is small, so the frozen plateau feels huge. Leave the top right of the image as empty dark sky for the text. Nothing cluttered.

    Text: in the top right, the word "FROZEN" in huge white heavy bold sans-serif letters. Exactly this word, nothing else.

    Arrow: one white hand-drawn arrow that starts just below the text and points down at the exploding ice cloud above Gus.

    No other text, letters or numbers anywhere, except the "21" on Gus's chest patch. No logos, no flags, no brand names, no real people, no gore.
    ```

Texto original del creador:

```
THUMBNAIL STYLE GUIDE — apply to every thumbnail I ask for

Format: YouTube thumbnail, 16:9.

Illustration: flat 2D cartoon, hand-drawn look, thick clean black outlines, flat bold colours, simple cel shading. No 3D, no realistic rendering, no photo textures.

Camera: high 3/4 top-down view of the scene, like looking down at a small world.

Colour rule: the scene is dark (deep navy, charcoal, almost black). Only one or two elements are vivid and saturated, and they carry the story: for example glowing water in turquoise and deep blue, a neon liquid, warm orange windows, or aurora green. Glows are drawn as bright flat shapes with a soft halo. Strong contrast between the dark scene and the vivid element.

Composition: one clear main action placed where the arrow points. The subject or character is small but clearly visible, so the place feels big. Plenty of space for the text. Nothing cluttered.

Characters: cute cartoon characters with simple expressive faces. Never real people, never existing mascots or copyrighted characters.

Text: one or two words, in English, huge, white, heavy bold sans-serif, top right. The text completes the video title and never repeats it. No numbers unless I confirm they are verified.

Arrow: one white hand-drawn arrow pointing at the key detail.

Never: logos, flags, brand names, extra text, gore, real faces.
```

**Ep. 2 — concepto «NO SUN»** (chat de Guiones, 6/11/2026; **aprobado** por el creador el mismo día, «esta miniatura es perfecta», con un ojo de Gus mal: uno miraba a cámara y el otro al póster, a distinta altura. Se corrige editando la imagen con la imagen maestra de Gus adjunta y un prompt que solo cambia los ojos):
- **La idea:** el submarino, largo y negro, cruza en diagonal el océano casi negro y está abierto por arriba como una casa de muñecas. Todo está a oscuras salvo un cuarto, el de las literas. Allí, Gus, pequeño, sentado en el borde de su litera y abrazado a Fernando mustio, mira lo único que brilla en toda la imagen: el póster de la ventana con sol (E02-O02). La flecha apunta a Gus y al póster.
- **El texto:** «NO SUN», con el título *21 Days In a Nuclear Submarine*. Alternativa: «NO WINDOWS». Si el título final de YouTube habla del sol o de las ventanas, se cambia la palabra.
- **Por qué:** es lo que cuenta el vídeo (sin ventanas ni sol, el póster es la única ventana) y lo que le pasa a Fernando, y el póster sale en el vídeo, así que la miniatura no promete nada que no esté.
- **Referencias que se adjuntan** (elegido por el creador el 6/11/2026): solo la imagen maestra de Gus, la de Fernando y la miniatura «ALONE» del ep. 1, por el estilo. El submarino (como E02-O01) y el póster (como E02-O02) van descritos con palabras.
- **Prompt:**
  ```
  Create a 16:9 YouTube thumbnail. The attached images are references: Gus, the capybara (keep him identical: same face and body, orange beanie with a round headlamp, plain navy-blue jacket with the round cream "21" patch), and Fernando, the small potted fern (keep him identical, but wilting). Use the attached Antarctic thumbnail only as a reference for the drawing style, the dark colors, the glow and the lettering: do not copy its place, its buildings, its objects or Gus's clothes from it.

  Style: flat 2D cartoon with a hand-drawn look, thick clean black outlines, flat bold colors and simple cel shading. No 3D, no realistic rendering, no photo textures.

  Camera: a high three-quarter top-down view, like looking down at a small world.

  Scene: the deep ocean, almost black: deep navy that fades to near-black at the bottom, with a few small dark bubbles. A very long, slim nuclear submarine crosses the image diagonally, from the bottom left to the middle right. It is about ten times longer than it is tall: a dark charcoal hull with a rounded nose, a small sail with a rounded front and a flat top about a fifth of the way back from the nose, a short flat fin sticking out on each side of the sail, a long flat deck behind the sail and a narrow tail with a small cross-shaped set of fins and one propeller. No windows anywhere. The top of the hull is cut away like a dollhouse, so we look down into its tiny compartments: narrow corridors, stacks of three narrow enclosed bunks with navy-blue curtains, and grey pipes, all in dark charcoal and navy, all unlit.

  Only one small compartment, a little left of center, is lit: the sleeping area. In it, Gus sits on the edge of his narrow bunk, small but clearly visible, hugging Fernando, who is about half his height, with his fronds drooping and wilting. Gus stares with big, sad, hopeful eyes at the only bright thing in the whole image: a square paper poster of a window taped flat to the steel wall, with a thick white frame and four square panes showing a bright blue sky and a round yellow sun, and a strip of tape on each corner. The poster glows: bright flat sun-yellow and sky-blue shapes with a soft warm halo that lights Gus's face and the little room in warm yellow. Everything else stays dark.

  Color: the scene is dark, in deep navy, charcoal and almost black. Only the glowing poster and its warm light are vivid and saturated. Strong contrast between the dark ocean and the glowing poster.

  Composition: the lit room with Gus is the one clear focus. Gus is small, so the ocean and the submarine feel huge. Leave the top right of the image as empty dark water for the text. Nothing cluttered.

  Text: in the top right, the words "NO SUN" in huge white heavy bold sans-serif letters. Exactly these two words, nothing else.

  Arrow: one white hand-drawn arrow that starts just below the text and points down at Gus and the glowing poster.

  No other text, letters or numbers anywhere, except the "21" on Gus's chest patch. No logos, no flags, no brand names, no real people, no gore.
  ```
- **Si las letras salen mal:** se quita la frase del texto del prompt y «NO SUN» se pone en edición, con la misma letra blanca y gruesa.

**Colores de maqueta en 2D (en prueba, 9/11/2026).** El creador trajo como referencia la miniatura de otro canal, una maqueta fotografiada con tilt-shift: costa oscura con pinos, agua turquesa y azul que brilla, un solo objeto rojo que destaca y el texto blanco enorme con una flecha. El primer prompt, «como una foto de una maqueta», salió en 3D y el creador no lo quiere: quiere esa composición y esos colores, con el rojo brillante, pero en 2D, con el estilo de esta guía. La referencia no se adjunta, porque es de otro canal: se describe con palabras. El rojo es la mochila de Gus. Se adjunta solo la imagen maestra de Gus. Para la prueba del ep. 2 (con «Probar y comparar», frente a «NO SUN»):
  ```
  Create a 16:9 YouTube thumbnail. The attached image of Gus, the capybara, is the character reference: keep him identical (same face and body, orange beanie with a round headlamp, plain navy-blue jacket with the round cream "21" patch).

  Style: a flat 2D cartoon illustration with a hand-drawn look, thick clean black outlines, flat bold colors and simple cel shading, like a cartoon map seen from above. Not 3D, not a photo, not a miniature model, no realistic rendering, no photo textures, no tilt-shift blur.

  Camera: a high three-quarter top-down view, like looking down at a small world.

  Scene: a cold, dark forested coastline fills the top left and bottom right corners: dark rocks and rows of simple pine trees drawn as flat dark green and almost black shapes. Between them, a wide channel of glowing water: bright saturated turquoise near the shore and deep vivid blue in the middle, drawn as flat bright shapes with a soft glow, with simple white foam lines along the rocks. Next to a short dark grey pier, a very long, slim black nuclear submarine floats at the surface, running diagonally across the image: rounded nose, small black sail with a short flat fin on each side, a long flat deck behind the sail and a cross-shaped tail. No windows, no markings, no numbers on the hull. On the deck, a round hatch is open.

  The main action, a little left of center: Gus, small but clearly visible, is stuck halfway into the open hatch. Only the top half of his body sticks out, his paws pushing on the deck and his face in full panic, because his big backpack is wedged in the hatch. The backpack is bright, saturated red, the only red thing in the whole image, with a soft red glow around it so it pops against the dark deck.

  Light: a low, warm late-afternoon sun from the right, drawn as a few flat golden glints on the water: the last sunlight Gus will see for 21 days.

  Color: dark forest and rocks in near-black greens and charcoal, glowing turquoise and deep blue water, and one bright red accent, the backpack. Strong contrast.

  Composition: Gus and the red backpack in the hatch are the one clear focus. The submarine is huge next to him. Leave the top right of the image as open water or dark forest, clear for the text. Nothing cluttered.

  Text: in the top right, the words "GOODBYE SUN" in huge white heavy bold sans-serif letters. Exactly these two words, nothing else.

  Arrow: one white hand-drawn arrow that starts just below the text and points down at Gus stuck in the hatch.

  No other text, letters or numbers anywhere, except the "21" on Gus's chest patch. No logos, no flags, no brand names, no markings on the submarine, no real people.
  ```

**Antes (hasta el 5/11/2026):**
- Gus grande en primer plano a la derecha, con cara exagerada (pánico, congelado, asco).
- Fondo plano y saturado con un solo objeto que sugiere el lugar.
- Hueco a la izquierda para como mucho cuatro palabras rotuladas a mano, añadidas en edición.
- La composición se repite en todos los vídeos; la escena cambia siempre.
- El título y la miniatura venden el lugar, no a Gus.
- Episodio 1: Gus congelado con cara de pánico, Fernando mustio y "-84°C" rotulado a mano.
- Prompt:
  ```
  Using the attached image as the exact reference, draw a 16:9 YouTube thumbnail in the same crude meme style: Gus large in the right foreground with an exaggerated [EXPRESSION] face, a flat saturated background color with one simple outlined shape that hints at [LOCATION], and empty space on the left for a short title. Very thick black outlines, flat colors. No text.
  ```

**Foto de perfil:** cabeza y hombros de Gus, centrado, cara de preocupación mirando al espectador, fondo `#7FB77E`, exportada a 800×800 px, legible a 98×98 px y con margen para el recorte circular.

## Prompt base para imágenes

Cada prompt se monta con la plantilla de su modo y estos bloques fijos.

**STYLE** (siempre):
```
Draw it in the same crude meme-comic style as the attached reference: very thick, bold black outlines like a felt-tip marker, flat colors only, no shading, no gradients, no textures, no highlights and no lighting effects. Extremely simple shapes with minimal interior lines and a slightly imperfect, hand-drawn look. Not a polished illustration, not a children's book, not 3D. No shadows at all, not even under the feet. No text, letters or numbers anywhere, except the "21" on Gus's chest patch.
```

**GUS** (cuando sale Gus):
```
Gus is the capybara in the attached reference images; keep him identical. Chubby brown blob body with short stubby arms and legs. Big round white eyes with tiny black pupils (one slightly bigger than the other) and worried eyebrows. Large light-tan snout with a flat straight mouth. Orange knitted beanie with a dark grey band and a round headlamp at the front; his ears are hidden under the beanie. Plain navy-blue jacket with a single vertical center line and a round cream patch with "21" on the chest. Do not add new details or accessories unless the scene asks for them. Gus is about 80 cm tall, a bit bigger than a real capybara; an adult human would be about twice his height. The first attached image is the main reference for his face and body; the sheet with five views only shows how he looks from other angles.
```

**GUS en escena** (solo en el modo `escena` cuando sale Gus; va justo detrás de GUS):
```
Unless the scene says otherwise, this is a medium-wide shot, not a close-up: Gus's whole body, from the top of his beanie to his feet, takes up about 40% of the image height and never more than half of it, with plenty of empty space above his head and below his feet. He keeps his real size of about 80 cm, so the furniture and objects around him look big next to him and can be cut off by the edges of the image.
```

**GUS en escena con entorno** (sustituye a GUS en escena cuando la escena pasa en un entorno):
```
Gus's size comes from the place, not from the frame: he is about 80 cm tall, so he reaches just above a 75 cm table and to about 40% of the height of a 2 m door. Keep him at this size even if he looks small in the image.
```

**GUS en primer plano** (solo en el modo `primer_plano` cuando sale Gus; va justo detrás de GUS):
```
Unless the scene says otherwise, show Gus from the chest up, big in the frame.
```

**FERNANDO** (cuando sale Fernando; con su referencia adjunta):
```
Fernando is the potted fern in the attached reference image; keep him identical: a simple orange terracotta pot and bright green fronds, thick black outlines, no face. He is about 35 cm tall, pot included. Change only the state of his fronds when the scene asks for it.
```

**BACKGROUND** (`{bg_hex}` sale del CSV de escenas):
```
The background is one flat solid color ({bg_hex}) with at most two or three simple shapes that suggest the place, drawn with the same thick black outlines and filled with their own simple flat colors, not just black line drawings. Keep it simple.
```

**BACKGROUND con entorno** (sustituye a BACKGROUND cuando se adjunta un entorno; el sitio ya lo da su imagen):
```
The background color is {bg_hex}.
```

**BACKGROUND sin objetos** (primeros planos; aprobado el 22/10/2026):
```
The background is one flat solid color ({bg_hex}) with no objects or shapes, and lots of empty space.
```

**ENTORNO** (cuando la escena pasa en un entorno del episodio o en un entorno fijo, como el salón; va justo antes de BACKGROUND):
```
This scene takes place in the place shown in the attached reference image with no characters: keep the same layout and the same objects with the same colors and in the same positions, even if the description does not mention them. Keep the same camera and framing as that image, even if a shot size is mentioned above, unless the description itself asks for a closer or different view. Do not move, resize or remove anything in this place. Only the background color can change, as described below.
```

**ESCALA** (cuando se adjunta el plano de escala de ese entorno; va justo detrás de ENTORNO):
```
The image with Gus standing in this place only shows how big he is compared with the place: keep that size relationship in this scene. Do not copy his pose, position or clothes from that image: they come only from the description.
```

**PLANO DE ESCALA** (el prompt de ese plano: edita la imagen aprobada del entorno, con la imagen maestra de Gus y su hoja de vistas adjuntas; detrás va STYLE):
```
Edit the first attached image: add Gus, the capybara in the other attached images, standing on the ground facing the viewer with his arms relaxed, right next to the door (or, if there is no door, next to the largest piece of furniture). He is about 80 cm tall: he reaches just above a 75 cm table and to about 40% of the height of a 2 m door. If the door or the furniture is too small to compare, move the camera closer. Change nothing else in the place. No other characters.
```

**GUS y FERNANDO** (cuando salen los dos; va justo detrás de FERNANDO):
```
Fernando is much smaller than Gus: with his pot he is less than half of Gus's height, and his pot is smaller than Gus's head.
```

**HUMANS** (cuando salen personas):
```
Humans appear only as simple faceless silhouettes: the head, the face and the hands are one flat dark grey color with no facial features. Their clothes, hats and shoes are simple flat shapes in their own flat colors, as the scene describes; if the scene does not say, they wear plain clothes in one muted flat color. Thick black outlines. Adults are about 1.7 m tall.
```

**SOLO ESTILO** (cuando no sale Gus y su imagen, u otras escenas de referencia, se adjuntan solo como ejemplo de estilo; va justo detrás de STYLE):
```
Any attached image of the capybara or of other scenes is only an example of the drawing style: do not draw the capybara and do not copy anything else from those images.
```

**Plantillas por modo** (van antes de STYLE):

| Modo | Plantilla |
| --- | --- |
| `escena` | Using the attached images as the exact reference for character and drawing style, draw a 16:9 medium-wide shot that shows the characters and the place around them: {escena_en}. Draw the characters, furniture and objects at their real-life sizes relative to each other. + (SOLO ESTILO si no sale Gus) + GUS + GUS en escena + FERNANDO/HUMANS si aparecen + elementos fijos + (ENTORNO) + BACKGROUND (o BACKGROUND con entorno) |
| `escena` cuando no sale Gus | Draw a 16:9 medium-wide shot that shows the place: {escena_en}. There is no capybara in this image. Draw the characters, furniture and objects at their real-life sizes relative to each other. + SOLO ESTILO + HUMANS si aparecen + elementos fijos + (ENTORNO) + BACKGROUND (o BACKGROUND con entorno) |
| `primer_plano` | Using the attached images as the exact reference, draw a 16:9 close-up, centered: {escena_en}. + GUS + GUS en primer plano (si sale Gus) + FERNANDO + elementos fijos + BACKGROUND sin objetos |
| `objeto` | Draw the object or objects as the main subject of a 16:9 shot, in the place where they are and at their real-life size: {escena_en}. No characters. + (SOLO ESTILO) + elementos fijos + (ENTORNO) + BACKGROUND (o BACKGROUND con entorno) |
| `fondo` | Draw an empty 16:9 establishing shot with no characters: {escena_en}. + (SOLO ESTILO) + (ENTORNO) + BACKGROUND (o BACKGROUND con entorno) |
| `entorno` | Draw an empty 16:9 wide shot of this place with no characters, seen from the front at eye level, with open floor space in the middle where the characters will stand: {escena_en}. Draw the furniture and objects at their real-life sizes. + (SOLO ESTILO) + BACKGROUND |
| `elemento` (1:1) | Using the attached images as the exact reference for the character and the drawing style, draw a 1:1 reference image of one element of the story, alone and centered, seen from the front unless the description says otherwise, whole and big in the frame: {escena_en}. Draw only what the description says: no place, no other characters and no other objects. + GUS + elementos fijos (la mochila, si la nombra) + BACKGROUND sin objetos |
| `elemento` cuando no sale Gus (1:1) | Using the attached image only as a reference for the drawing style, draw a 1:1 reference image of one element of the story, alone and centered, seen from the front unless the description says otherwise, whole and big in the frame: {escena_en}. There is no capybara in this image. Draw only what the description says: no place, no other characters and no other objects. + SOLO ESTILO + HUMANS si es una silueta + BACKGROUND sin objetos |

En los modos `objeto`, `fondo` y `entorno` (sus plantillas dicen «no characters») no se añaden GUS ni HUMANS aunque la descripción diga «Gus's station bedroom» o «Gus's phone»: la imagen maestra va solo por el estilo, con SOLO ESTILO. Fernando sí, porque puede ser el objeto protagonista (decidido el 22/10/2026).

Orden completo de los bloques: plantilla, STYLE, SOLO ESTILO, GUS, GUS en escena (GUS en escena con entorno, si hay entorno) o en primer plano, FERNANDO, GUS y FERNANDO, HUMANS, las frases de los elementos fijos que se adjuntan, las de los elementos de cada vídeo (ELEMENTO DEL VÍDEO o ROPA DE GUS), ENTORNO, ESCALA y el fondo que toque (BACKGROUND, BACKGROUND con entorno o BACKGROUND sin objetos).

**Biblioteca** (una sola vez; la hoja de expresiones con la imagen maestra adjunta):
```
Using the attached image as the exact reference, draw 8 head-and-shoulders versions of this same character in a 4x2 grid on a flat pale cream background, same crude meme style: very thick black outlines, flat colors, big round white eyes with tiny pupils. Expressions: deadpan worried, full panic with tiny pupils, proud of himself, sad and teary, determined, disgusted, shivering from cold, relieved. No new details, no text.
```
Hoja de estados de Fernando: el prompt de «Fernando, referencia» (cuatro estados), con la referencia de Fernando adjunta. Desde el 22/10/2026 sustituye al de tres estados sin referencia.

**Correcciones habituales** (en la misma conversación o con edición de varios turnos):
- "Too detailed. Make the outlines thicker, the shapes simpler and the colors flatter."
- "Remove all text, letters and numbers from the image. Keep everything else exactly the same."
- "Gus must match the reference exactly: [lo que falle]. Do not change anything else."

## Lo que nunca debe aparecer

- Texto, letras o números dentro de la imagen (salvo el "21" del parche): se añaden en edición.
- Imágenes que parezcan fotos reales: lo real tiene que ser real.
- Sombras de cualquier tipo (tampoco garabatos grises bajo los pies), brillos, degradados, texturas, luz cinematográfica o aspecto 3D.
- Gus más grande de lo que le toca (tan alto como una puerta, por ejemplo) o llenando la pantalla en un plano general: si hace falta presencia, se acerca la cámara.
- Objetos del fondo dibujados solo con líneas negras, sin relleno de color.
- Orejas de Gus asomando, chaqueta con costuras, mochila detallada o de otro color que no sea el rojo de su referencia.
- Una maleta: Gus solo lleva su mochila.
- Personajes, dibujos o estilos de otros creadores (tampoco como referencia adjunta).
- Aspecto de libro infantil o de juguete en colores pastel.
- Caras en las siluetas humanas.
- Gus en escenas donde no sale: su imagen solo se adjunta como ejemplo de estilo.
- Cosas que no existen en el lugar real: en la Antártida no hay árboles ni cabañas de madera (salieron en las pruebas del té del 22/10/2026).
- Marcas de agua de Higgsfield u otras en imágenes finales.

## Aprobados (un bloque por estilo o personaje, con fecha)

### Siluetas con la ropa de color — aprobado el 31/10/2026
- Descripción: las personas siguen siendo siluetas sin cara, con la cabeza, la cara y las manos de un solo gris oscuro, pero la ropa, el gorro y los zapatos van en color plano. Lo pidió el creador el 31/10/2026: «que los personajes que salen tengan la misma fisionomía, así negros, pero que la ropa que tengan sea de color». Antes eran todas de un solo gris oscuro, también la ropa. Solo se veían en color los detalles que pedía la fila, como la gorra roja del repartidor o los calcetines de rayas del compañero.
- Prompt: bloque HUMANS (texto completo en «Prompt base para imágenes»). Antes decía: «Humans appear only as simple faceless silhouettes in one flat dark grey color with thick black outlines. Adults are about 1.7 m tall.».
- Se usa para: el ep. 2 en adelante. El chat de Guiones lo escribió el 31/10/2026 en `bloques-prompt.toml`, en la carpeta del programa y en la del ep. 2, con la fecha «31/10/2026 (siluetas con la ropa de color)». El ep. 1 se queda como está.
- En el CSV, cada fila dice de qué color va la ropa: los marineros, «in navy-blue coveralls»; en la litera, «in a grey T-shirt». Los personajes que se repiten son elementos con su ropa: en el ep. 2, el compañero, el repartidor, el capitán y el cocinero. Las escenas antiguas «in greys» siguen solo en grises.
- Pendiente de probar en el Laboratorio.

### Plano de escala y tamaño de Gus con entorno — aprobado el 30/10/2026
- Descripción: en el ep. 1, Gus cambiaba de tamaño de una imagen a otra del mismo sitio y algunos muebles se movían. La causa estaba en los bloques: GUS en escena pedía un 40 % de la altura de la imagen, y en una habitación con la puerta al 60 % eso hace a Gus mucho más grande que sus 80 cm; y ENTORNO permitía mover la cámara. Ahora, con entorno, el tamaño lo da el sitio, la cámara y los objetos se quedan como en el entorno, y cada entorno donde sale Gus lleva un **plano de escala**, que el creador aprueba una vez: el entorno con Gus de pie, en una pose neutra.
- Prompt: bloques ENTORNO y GUS y FERNANDO cambiados; bloques nuevos GUS en escena con entorno, ESCALA y PLANO DE ESCALA (textos completos en «Prompt base para imágenes»).
- Se usa para: **los episodios siguientes**. El ep. 1 se queda con sus bloques y no se rehace. El creador acepta que Gus no cuadre exacto con la puerta: el dibujo es animado.
- Probado el 30/10/2026 con 15 imágenes a 1K: la habitación y la sala de botas del ep. 1 se mantienen. Gus aún cambia algo de tamaño cuando la acción pasa cerca de la cámara.
- Para los entornos siguientes: las puertas, a ras de suelo o con su escalera, y de 2 m; y los colores de lo importante, escritos en la descripción. Con la puerta nueva, E01-073 cuadró de escala, pero las torres perdieron el color porque la descripción no lo decía.

### Gus más pequeño en el plano general — aprobado el 22/10/2026
- Descripción: en la prueba de E01-004 (Gus junto a un conejillo de indias diminuto, sin muebles alrededor), Gus ocupaba casi toda la altura de la imagen. El creador lo quiere un 30 % más pequeño. Con «la mitad de la altura y nunca más del 60 %» mejoró, pero lo pidió un poco más pequeño (19:11), así que queda en: Gus entero ocupa más o menos el 40 % de la altura y nunca más de la mitad, con aire por encima de la cabeza y por debajo de los pies. Solo puede salir muy grande en un primer plano. La causa era la frase «frame the shot closer instead of making him bigger»: sin muebles con los que compararlo, Gemini acercaba la cámara hasta llenar la pantalla.
- Prompt: bloque GUS en escena nuevo (texto completo en «Prompt base para imágenes»).
- Se usa para: todas las escenas (modo `escena`) en las que sale Gus. Los primeros planos no cambian.
- Pendiente de comprobar en el Laboratorio.

### Fernando frondoso a su tamaño — aprobado el 22/10/2026
- Descripción: el cuarto estado de Fernando deja de ser «huge and bushy». Con «huge», Gemini lo dibujaba más grande que Gus, como pasó en la prueba de E01-184 del 22/10/2026. Ahora es «bushy, with twice as many fronds»: el doble de frondas, con la misma maceta y el mismo tamaño, unos 35 cm con la maceta. En el CSV del ep. 1 se escribe igual («Fernando, bushy, with twice as many fronds»). Lo pidió el creador.
- Prompt: hoja de estados de Fernando, estado 4: «4) bushy, with twice as many fronds, in the same pot and at the same size, about 35 cm tall.» (texto completo en «Fernando, referencia»).
- Se usa para: la hoja de estados de Fernando (biblioteca y Laboratorio) y las escenas del final del ep. 1.
- La hoja de estados que ya está hecha tiene el Fernando «huge»; no se adjunta en ninguna escena, pero conviene rehacerla con el prompt nuevo.

### Elementos de cada vídeo — aprobado el 22/10/2026
- Descripción: con la v3 del guion del ep. 1, los objetos, las ropas de Gus y los personajes secundarios que salen en 3 escenas o más son filas de modo `elemento` del CSV, y las escenas los citan en la columna `elementos`. Se generan una vez, solos y de frente sobre crema en 1:1, y se adjuntan aprobados en cada escena que los cita, con su frase. Si el elemento es ropa de Gus, se adjunta también su imagen maestra y la frase le recuerda que la cara sale de ella. Además, en objeto, fondo y entorno ya no se añade a Gus aunque la descripción diga «Gus's…». Lo pidió el creador el 22/10/2026 y aprobó las plantillas y las frases.
- Prompt: plantillas `elemento` (con y sin Gus) y frases ELEMENTO DEL VÍDEO y ROPA DE GUS. Textos completos en «Elementos fijos y entornos» y en «Prompt base para imágenes». Parten del prompt de la mochila.
- Se usa para: los elementos de cada vídeo y las escenas que los citan.
- Pendiente de comprobar en el Laboratorio (ep. 1: traje polar, avioneta, habitación y las escenas E01-047, E01-011 y E01-145). Probado en el Laboratorio el 22/10/2026 (traje polar, avioneta, bañador, escenas E01-011 y E01-145, y más escenas de prueba): al creador le gustan. Colores aprobados ese día y pasados a la paleta: parka mostaza `#E3B23C`, bañador turquesa `#3FB8AF`, chocolatina dorada `#E8B923` y avioneta blanca con morro, cola y franja rojos.

### Objetos en su sitio — aprobado el 22/10/2026
- Descripción: el creador quiere que los objetos (por ejemplo, los generadores) salgan en el sitio donde están, con un fondo como el de las escenas, y no sobre un color vacío. El color plano sin nada queda para los primeros planos, como Fernando solo en la mesa.
- Prompt: plantilla `objeto` nueva («…as the main subject of a 16:9 shot, in the place where they are and at their real-life size…») con BACKGROUND en vez de BACKGROUND sin objetos. Un objeto también puede pasar en un entorno (columna `entorno`, o «at home»/«living room» para el salón).
- Se usa para: el modo `objeto`.
- Pendiente de comprobar en el Laboratorio.

### Sin Gus de más y Fernando a escala — 22/10/2026
- Descripción: en las pruebas de la revisión, Gus apareció en las tres escenas que no lo pedían. Fueron dos de siluetas en la puerta de la base y una de generadores, aunque el bloque SOLO ESTILO decía que no lo dibujara. Además le salían los ojos negros, porque lo dibujaba sin su descripción. La causa era la plantilla de escena, que pide usar las imágenes adjuntas «as the exact reference for character», cuando la única imagen adjunta es la de Gus. En el sofá, Fernando salió casi tan alto como Gus.
- Prompt: plantilla `escena` cuando no sale Gus (sin «reference for character», con «There is no capybara in this image.») y bloque GUS y FERNANDO. Textos completos en «Prompt base para imágenes».
- Se usa para: escenas sin Gus y escenas con Gus y Fernando.
- Comprobado el 22/10/2026 entre las 15:19 y las 15:20 (v0.4.3). Las siluetas en la puerta de la base y los generadores ya salen sin Gus. Fernando solo sale igual que su referencia. Gus llega con su mochila roja tal como es, y sin árboles al nombrar «flat Antarctic snow». Queda por ajustar: cuando Gus abraza a Fernando, Fernando sigue un poco grande (unos dos tercios de la altura de Gus), y un marco de puerta salió sin relleno de color.

### Revisión de los prompts — aprobado el 22/10/2026
- Descripción: tras revisar los prompts que monta el programa para cada tipo de escena del ep. 1, el creador aprobó estos cambios:
  - **SOLO ESTILO:** cuando no sale Gus y se adjunta su imagen solo por el estilo, se dice que no lo dibuje. Antes la plantilla decía «exact reference for character» y podía colarlo.
  - **Primer plano:** ya no dice siempre «head and shoulders». Eso no encaja con Fernando solo ni con un plano de un dedo. «Del pecho para arriba» queda solo para Gus, con el bloque GUS en primer plano.
  - **Objeto:** «the object or objects», porque hay escenas con varios.
  - **FERNANDO:** usa su referencia, mide unos 35 cm y solo cambia el estado de las frondas.
  - **HUMANS:** un adulto mide unos 1,7 m (en Midwinter salió una silueta casi tan alta como Gus).
  - **BACKGROUND:** pierde «Leave lots of empty space», que chocaba con el plano más cerrado. Con un entorno adjunto se usa BACKGROUND con entorno, que solo da el color, para que no invente muebles.
  - **Salón:** se activa también con «at home».
  - **BACKGROUND sin objetos:** aprobado (era una propuesta desde el 21/10/2026).
- Prompt: textos completos en «Prompt base para imágenes».
- Se usa para: todas las escenas.
- Probado el 22/10/2026 entre las 15:08 y las 15:10. Midwinter, generadores y Gus en el sofá salieron bien, y el salón se adjuntó con «at home». Fernando en la mesa salió bien, con la fronda que se cae, que es lo que pide la escena. Fallos que se corrigieron después: Gus aparecía en escenas sin él y Fernando salía demasiado grande al lado de Gus (ver el bloque anterior). Esas pruebas se hicieron con el tipo «Escena», así que los cambios de primer plano y de objeto siguen sin probar.

### Elementos fijos y entornos — aprobado el 22/10/2026
- Descripción: la mochila (roja `#C8413B`), el salón de Gus (sofá naranja `#DF722D` sobre verde salvia, como en la prueba del Laboratorio que eligió el creador) y el móvil se generan una vez y se adjuntan como referencia siempre que salen. Gus solo lleva la mochila, sin maleta. Los lugares que se repiten en un episodio se generan primero como entornos, y sus escenas se hacen con ellos adjuntos. Así lo eligió el creador: los entornos van marcados en el CSV, con filas de modo `entorno` y una columna `entorno`.
- Prompt: bloque ENTORNO, plantilla `entorno`, frases de la mochila y del móvil y prompts para crear cada elemento (textos completos en «Elementos fijos y entornos» y en «Prompt base para imágenes»).
- Se usa para: todas las escenas en las que sale un elemento fijo o que pasan en un entorno.
- Hechos el 22/10/2026: Fernando, la mochila, el móvil y el salón (este, sacado de la prueba del Laboratorio que eligió el creador, quitando a Gus en el Estudio).

### Escala real con plano más cerrado — aprobado el 22/10/2026
- Descripción: en el plano general, Gus ocupa más o menos la mitad de la altura de la imagen y mide sus 80 cm de siempre. Para que tenga presencia se acerca la cámara: los muebles y objetos se ven grandes a su lado y pueden quedar cortados por el borde. Si la escena pide otra cosa (por ejemplo, «a tiny Gus alone in a huge runway»), manda la escena. Lo eligió el creador tras la prueba de Gus sonriendo en el salón (22/10/2026). En esa prueba la sonrisa salió bien a la primera y el salón adjunto se copió casi tal cual, pero Gus medía como la puerta.
- Prompt: plantilla `escena` («…draw a 16:9 medium-wide shot that shows the characters and the place around them: {escena_en}. …»), bloque GUS en escena y bloque ENTORNO («Move the camera closer or further away if the scene needs it, but never change the size of the furniture compared with the characters.»). Textos completos en «Prompt base para imágenes».
- Se usa para: escenas (plano general) y escenas en un entorno. Los primeros planos no cambian.
- 22/10/2026, 19:07: el bloque GUS en escena queda sustituido por el de «Gus más pequeño en el plano general» (sin «frame the shot closer»).
- Expresiones: el bloque GUS no impide cambiar la cara. «a big open-mouthed smile and happy raised eyebrows» salió bien a la primera (22/10/2026). Al sonreír, los ojos y la forma de la cabeza y el cuerpo cambiaban algo respecto a la imagen maestra (lo vio el creador). Por eso, desde el 22/10/2026, el bloque GUS dice que la imagen maestra manda en la cara y el cuerpo, y que la hoja de vistas solo enseña otros ángulos. Pendiente de comprobar con otra prueba sonriendo.

### Escala de Gus y objetos del fondo a color — aprobado el 21/10/2026
- Descripción: en el plano general Gus no llena la pantalla. Ocupa más o menos el 40 % de la altura de la imagen, nunca más de la mitad, y está a escala con lo que le rodea: mide unos 80 cm y a una persona adulta le llega a la mitad o un poco menos. Los objetos del fondo (muebles, puertas, cuadros…) llevan contorno negro grueso y su propio color plano, no solo líneas negras. Lo pidió el creador tras la primera imagen real (Gus en el salón con la mochila, 21/10/2026), en la que Gus ocupaba casi toda la altura y el sofá, la puerta y el cuadro eran solo líneas negras.
- Prompt: plantilla `escena` nueva («…draw a 16:9 wide shot that shows the place: {escena_en}. Draw the characters, furniture and objects at their real-life sizes relative to each other.»), frase de tamaño al final del bloque GUS, bloque nuevo GUS en escena y bloque BACKGROUND con objetos rellenos de color (textos completos en «Prompt base para imágenes»).
- Se usa para: escenas (plano general) y fondos. Los primeros planos no cambian: no llevan el bloque GUS en escena ni objetos.
- 22/10/2026: el «40 % de la altura» queda sustituido por «Escala real con plano más cerrado».

### Sin sombra bajo los personajes — aprobado el 21/10/2026
- Descripción: ni garabatos grises ni ninguna otra sombra bajo los pies de Gus, de Fernando ni de los objetos. Sustituye a los garabatos grises aprobados el 20/10/2026 (al creador no le gustan).
- Prompt: en el bloque STYLE, «No shadows at all, not even under the feet.» en lugar de «A few grey scribbles under the feet as a shadow.». Las imágenes de referencia de Gus se sustituyen por versiones sin sombra (edición sobre las actuales: «Remove the grey scribbled shadow under his feet. Keep everything else exactly the same.»).
- Se usa para: todas las imágenes, miniaturas y piezas de biblioteca.

### Gus, imagen maestra — aprobado el 20/10/2026
- Descripción: capibara rechoncha en estilo meme, de pie en tres cuartos, cara de susto inexpresiva, gorro naranja con linterna, chaqueta azul marino con parche "21", sombra garabateada, fondo crema. Es la referencia de personaje y de estilo para todo. El 21/10/2026 el creador la sustituyó en el programa por la misma imagen sin la sombra garabateada y sin marca de agua (896×1200). La hizo en el Estudio, editando la imagen original de Gemini con «Quita las rayas de debajo que es la sombra del personaje». Falta subir la nueva a los archivos del proyecto.
- Prompt (generado en Gemini):
  ```
  Draw a single funny meme-style cartoon of an original capybara named Gus, standing, front view, on a flat pale cream background. Draw it like a quick internet meme comic made in a basic drawing app with a thick round brush: very thick black outlines, extremely simple shapes and as few lines as possible.

  His body is one simple chubby blob with short stubby arms and legs. Face: two big round white eyes close together with tiny black dot pupils, a heavy worried brow line, a big simple snout and a flat straight mouth, giving a deadpan, slightly panicked look. He wears a plain orange beanie with a small round headlamp, and a plain navy-blue jacket drawn as one simple shape with no quilting lines and no folds. A small white circle patch on the chest with "21". No backpack.

  Flat colors only: one brown for the fur, a lighter tan for the snout, orange, navy, white and black. No shading, no highlights, no gradients, no texture, no extra details. It should look deliberately crude and simple, like a meme drawing, not a children's book illustration or a professional character design.
  ```
- Se usa para: referencia adjunta en todas las escenas, miniaturas y piezas de biblioteca.

### Gus, hoja de vistas — aprobado el 20/10/2026
- Descripción: cinco vistas en fila (frente, tres cuartos, perfil, tres cuartos de espaldas, espaldas), mismo estilo, orejas ocultas, parche solo de frente y en tres cuartos. Tiene marca de agua de Higgsfield: solo referencia interna. Detalle menor pendiente: en la vista de espaldas asoman dos bultos que pueden leerse como orejas.
- 21/10/2026: el creador la sustituyó en el programa por una versión nueva, sin sombra y sin marca de agua (1584×672, 21:9, cinco vistas, la parte de atrás del gorro lisa). La hizo en el Estudio, adjuntando la imagen original de Gemini, con este prompt (es el que vale ahora; el de abajo es el de Higgsfield, con sombra):
  ```
  Using the attached image as the exact reference, create a character turnaround sheet of this same capybara character on a plain off-white background, in a wide 21:9 format. Show five full-body views side by side in a single row, evenly spaced, all the same size and standing on the same ground line, all turning toward the right: 1) front view 2) three-quarter front view (like the reference) 3) side profile facing right 4) three-quarter back view 5) back view. Keep the design identical in every view: chubby round brown body with short stubby arms and legs; big round white eyes with small black pupils and worried eyebrows; large light-tan snout with a flat straight mouth; orange knitted beanie with a dark grey band and a round headlamp at the front of the beanie (centered in the front view, not visible from the back); plain navy-blue jacket with a single vertical center line and a round cream patch with "21" on the right side of the chest as seen from the front (the patch is only visible in the front and three-quarter front views); ears hidden under the beanie in every view, and the back of the beanie is smooth and rounded, with no ears or bumps showing. No shadow of any kind under the feet. Same drawing style as the reference: very thick, slightly uneven black outlines, flat colors, no shading, no gradients, no textures, no extra details. Simple meme-comic look. No text other than the "21" on the patch.
  ```
- Falta subirla a los archivos del proyecto.
- Prompt (Higgsfield, 16:9, con la imagen maestra adjunta):
  ```
  Using the attached image as the exact reference, create a character turnaround sheet of this same capybara character on a plain off-white background. Show five full-body views side by side in a single row, evenly spaced, all the same size and standing on the same ground line, all turning toward the right: 1) front view 2) three-quarter front view (like the reference) 3) side profile facing right 4) three-quarter back view 5) back view. Keep the design identical in every view: chubby round brown body with short stubby arms and legs; big round white eyes with small black pupils and worried eyebrows; large light-tan snout with a flat straight mouth; orange knitted beanie with a dark band and a round headlamp on the right side; plain navy-blue jacket with a single center line and a round cream patch with "21" on the chest (the patch is only visible in the front and three-quarter front views); ears hidden under the beanie, exactly like the reference; a small grey scribbled shadow under the feet. Same drawing style as the reference: very thick, slightly uneven black outlines, flat colors, no shading, no gradients, no textures, no extra details. Simple meme-comic look. No text other than the "21" on the patch.
  ```
- Se usa para: segunda referencia adjunta cuando Gus sale de lado o de espaldas.

### Color de marca verde salvia — aprobado el 20/10/2026
- Descripción: `#D5E8C8` para casa y vídeos; `#7FB77E` para perfil, banner y miniaturas de marca; Fernando en `#3E9B4F` con maceta `#D9774A` para que no se pierda sobre el verde; submarino en gris acero `#9AA7B0`.
- Prompt: —
- Se usa para: fondos de casa, perfil, banner y miniaturas de marca.

### Pendientes de generar
- Los estados de Fernando por separado (mustio, casi muerto y frondoso), para que el programa adjunte solo el que toca. Se propuso el 22/10/2026 y falta que el creador lo confirme.
- Hechas el 22/10/2026 en el Estudio y guardadas como referencia: Fernando (`refs\fernando.jpg`), la mochila y el móvil (`refs\elementos\`). La hoja de estados de Fernando también está hecha, pero no se adjunta.
- Hoja de expresiones de Gus: [POR DEFINIR].
- Foto de perfil y banner: [POR DEFINIR].
