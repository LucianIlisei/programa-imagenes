# Imágenes-Lucian (v0.9.2)

Una web en tu ordenador para hacer las ilustraciones de cada episodio: lee el CSV de escenas, te enseña los prompts y lo que va a costar, genera **una imagen por escena** cuando lo apruebas, te deja aprobar, corregir o regenerar cada una y exporta las aprobadas para el montaje. No publica nada.

Antes se llamaba «Programa de imágenes de 21 Days In». Desde la 0.7 no depende de un canal: **cada episodio lleva su propio estilo** (sus referencias y sus bloques de prompt) dentro de su carpeta.

## Abrirlo

1. La primera vez instala **Python 3.12 o posterior** desde <https://www.python.org/downloads/> y marca **«Add python.exe to PATH»** en el instalador.
2. Haz doble clic en **`imagenes.bat`**. La primera vez instala lo que falta (tarda un minuto) y luego abre la web en el navegador (`http://127.0.0.1:8765`).
3. Deja abierta la ventana negra mientras lo usas. Si cierras el navegador, vuelve a hacer doble clic en `imagenes.bat` y se abre otra vez.
4. La primera vez, ve a **Ajustes**, pega tu clave de la API de Gemini y pulsa «Probar la clave». La clave se crea en <https://aistudio.google.com/apikey> y necesita un proyecto con **facturación activada** (las imágenes no tienen nivel gratuito).

## La web

A la izquierda está el menú (en el móvil, arriba):

- **Episodios:** la tabla de todos los episodios.
- **Imágenes:** el estudio para crear o editar imágenes sueltas.
- Abajo: **lo gastado**, **Ajustes**, el botón para **contraer el menú** y el del **modo oscuro**.

**La tabla de episodios.** Arriba, cuatro cifras: cuántos episodios hay, el porcentaje de imágenes aprobadas, lo gastado y lo que se está generando ahora. Debajo puedes buscar por nombre, título o canal, filtrar (en revisión, terminados, con errores, sin empezar), ordenar y elegir un canal. Cada fila enseña el estado, el título, el canal, las escenas aprobadas, el progreso, lo que lleva gastado (con su Laboratorio) y cuándo se tocó por última vez. Pulsa una fila para abrir el episodio.

## Un episodio

1. **Añade el episodio.** Descarga el CSV del proyecto (`claude/escenas-ep02.csv`) y, en la web, pulsa «Añadir episodio». Elige el CSV y escribe el canal y, si quieres, el título del vídeo. En **Estilo** deja «21 Days In, con los últimos bloques de la Guía visual» (o elige otro episodio) para que lleve sus referencias y sus bloques. También vale crear a mano la carpeta `episodios\ep02\` y meter el CSV dentro.
2. **Prompts y coste.** La web enseña el prompt de cada escena, los bloques que lleva, las imágenes que adjunta y el coste total. Si está bien, pulsa **«Aprobar y generar»**. Se genera una imagen por escena; puedes pararlo cuando quieras y, si se corta, al volver a pulsar solo hace lo que falta. Si no tienes prisa, pulsa **«Por lotes, a mitad de precio»** (ver «Por lotes» más abajo).
3. **Revisión.** Cada imagen hay que aprobarla. Ábrela y elige:
   - **Aprobar** (o la tecla `A`): pasa sola a la siguiente pendiente, al momento. Si el programa no pudiera guardarlo, la imagen vuelve a «Por aprobar» y sale un aviso.
   - **Corregir esta imagen:** escribe el cambio en inglés (o pulsa una de las correcciones habituales). Se hace sobre la misma imagen.
   - **Regenerar:** una imagen nueva desde cero con el mismo prompt, con una indicación extra opcional.
   - **Editar el prompt:** sale el prompt completo que se envió; lo cambias y se hace una imagen nueva con ese texto exacto y las mismas imágenes adjuntas. Solo para esa versión: el CSV no cambia («Volver al prompt del CSV» lo deja como estaba). En el historial sale como «Prompt editado».
   - **Subir una imagen para sustituirla** (o arrastrarla encima del visor): la imagen que subes pasa a ser una versión nueva, en uso y pendiente de aprobar; la anterior se queda en el historial. No pasa por Gemini, así que no cuesta nada. Avisa si no tiene la forma de la escena (16:9, o 1:1 en los elementos).
   Las versiones anteriores no se borran: están en el historial por si quieres volver a una.
4. **Exportar.** Cuando todo está aprobado, deja en `episodios\ep02\exportadas\` una imagen por plano con su id (`E02-006.png`), las copias de los planos repetidos, las placas de color de los planos de solo texto y `lista-montaje.csv` (se abre en Excel) con lo que hay que rotular.

Al lado de los tres pasos, cada episodio tiene dos pestañas más:

- **Laboratorio:** para probar prompts de ese episodio, con su estilo, antes de generarlo. Puedes escribir una descripción o **«Probar una fila de este episodio»**: escribe el id (por ejemplo `E01-O02`), pulsa «Cargar» y genera a 1K. Si te gusta un entorno o un elemento, ábrelo y pulsa **«Aprobar para el episodio»**: queda aprobado sin volver a generarlo. Las pruebas se guardan en `episodios\ep02\laboratorio\` y su coste cuenta en el episodio.
- **Estilo:** las referencias que se adjuntan (imagen maestra, hoja de vistas, Fernando, referencias de estilo y elementos fijos) y los bloques de prompt de ese episodio. Se actualiza sola. Si el episodio aún no tiene estilo, desde aquí le copias el de otro (o pones a mano `bloques-prompt.toml` y la carpeta `refs` dentro de la carpeta del episodio). Cambiar el estilo de un episodio no toca a los demás.

Con «cambiar canal y título», debajo del nombre del episodio, puedes corregirlos cuando quieras.

**Borrar un episodio:** al lado está «borrar episodio». Hay que escribir su nombre para confirmarlo. No se pierde nada: la carpeta entera pasa a `episodios\.papelera\ep02-fecha\` y sale de la web. Para recuperarlo, mueve esa carpeta de vuelta a `episodios\`, quítale la fecha del nombre y recarga la página. Si quieres liberar espacio, borra tú esa carpeta a mano. Lo que costó sigue contando en lo gastado, como «Episodios borrados». No se puede borrar mientras se generan imágenes o tiene un lote en Google, ni tampoco la biblioteca.

**Entornos y elementos.** El CSV puede traer lo que se repite en el episodio:
- **Entornos:** lugares (filas de modo `entorno` y la columna `entorno` en cada escena).
- **Elementos:** objetos, ropas de Gus o personajes secundarios (filas de modo `elemento` y la columna `elementos` en cada escena, con los ids separados por `|`).

Al pulsar «Aprobar y generar» se hacen primero los entornos (vacíos) y los elementos (solos, en 1:1). Cada escena espera a que estén aprobados su entorno y todos sus elementos, y entonces se genera sola con sus imágenes adjuntas, para que todo cuadre. Si un elemento es ropa de Gus, se adjunta también su imagen maestra. Ni los entornos ni los elementos se exportan. Para probarlos antes sin gastar en todo el episodio, usa su **Laboratorio**.

**Plano de escala** (desde la 0.9, en los episodios que empiezan con los últimos bloques; el ep. 1 sigue como estaba). Sirve para que Gus no cambie de tamaño ni se muevan las cosas entre imágenes del mismo sitio. Cuando apruebas un entorno en el que sale Gus, se genera solo su plano de escala (`E02-L03-E`): el entorno con Gus de pie, en una pose neutra. Mira que Gus tenga buen tamaño y apruébalo. Entonces se generan las escenas de ese sitio con Gus, con el entorno y el plano adjuntos. Las escenas sin Gus solo esperan al entorno. No se exporta y cuesta como una imagen más. El salón y los otros entornos fijos no llevan plano de escala de momento.

Además, en **Prompts y coste** salen dos avisos, sin gastar nada: una escena con Gus en un entorno que no da ninguna medida (mesa de 75 cm, puerta de 2 m), y una escena que no dice dónde está Fernando en un sitio donde otras sí lo nombran. Si no se nombra, Fernando no sale.

**Guion.** Si en la carpeta del episodio está también `guion-ep02.csv` (lo crea el chat de Guiones; se sube con el mismo botón «Añadir episodio»), en «Revisión → Todo el guion» ves la historia entera plano a plano: las ilustraciones con su imagen y las fotos, motion y artículos con un hueco que dice qué son. Cada plano lleva la frase que suena, y al abrir una imagen ves su frase con la de antes y la de después, para comprobar que cuadra.

Las escenas que son corrección de otra (en el ep. 1, E01-061: «same shot as E01-060») se generan solas cuando apruebas la escena de la que salen.

### Por lotes (a mitad de precio)

Google hace las mismas imágenes, con el mismo modelo y las mismas referencias, **a mitad de precio**, a cambio de esperar: tardan **hasta 24 horas**, aunque suele ser antes.

- En **Prompts y coste** verás los dos precios. Pulsa **«Por lotes, a mitad de precio»** y confirma. **La primera vez, deja marcado «Mandar solo 3, para probar»**: así compruebas con poco gasto que todo va bien.
- El programa sube tus referencias a Google (no cuesta nada) y manda las escenas en un lote. Después mira cada 5 minutos, gratis, cómo va, y **recoge las imágenes solo**. Si cierras la ventana negra, sigue al volver a abrir `imagenes.bat`. Con «Comprobar ahora» lo mira en el momento.
- Mientras tanto, esas escenas salen **«En lote»**: no se pueden regenerar ni sustituir. Puedes ir aprobando las demás.
- Solo van las escenas que ya se pueden hacer. Las que esperan a otra imagen (su entorno, su plano de escala, sus elementos o la escena de la que salen) **no se generan solas** en este modo: cuando apruebes lo que necesitan, vuelve a Prompts y mándalas en otro lote.
- Al terminar sale un aviso con las imágenes nuevas y las que han fallado. Las que fallan se pueden mandar en otro lote o pulsar «Reintentar» (al momento, a precio normal). Pulsa «Entendido» para quitar el aviso.
- **«Cancelar lote»:** Google deja de hacer las que faltan. Las que ya estén hechas se recogen y se cobran, a mitad de precio.
- Si el lote no llega a enviarse (sin conexión, la clave…), sale el motivo y no se cobra nada.
- Corregir, regenerar, el Laboratorio e Imágenes siguen siendo al momento y a precio normal.

### Storyboard y redo list

- **Storyboard** (botón en Revisión): una escena cada vez, en orden (primero los elementos del episodio y luego la historia; los entornos no salen, se aprueban en la cuadrícula). La imagen en grande y debajo su frase del guion. Botones: **Aprobar**, **Editar**, **Regenerar**, **Editar el prompt** y **Subir imagen**. Al aprobar pasa a la siguiente por revisar. Las que aún esperan a un entorno o elemento también salen, con lo que les falta. Teclas: ← → para moverte y A para aprobar. Abajo, la tira con todas las escenas (verde = aprobada, ámbar = en la redo list).
- **Redo list**: las que has editado, regenerado, con el prompt cambiado o sustituidas, desde el storyboard o desde cualquier otro sitio. Desde ahí las vuelves a editar, regenerar o cambiar el prompt, o las apruebas; al aprobarlas salen de la lista. Pulsa la imagen para verla en grande con su historial.

## Canales de ejercicios (ComfyUI, gratis) — desde la 0.10

Para canales como el del personaje azul: cada imagen es el personaje haciendo un ejercicio, con el músculo que trabaja en rojo. Se genera **en tu ordenador con ComfyUI, gratis**, y un **juez** elige la mejor de varias candidatas.

**Antes de empezar:** abre ComfyUI (Comfy Desktop) y espera a ver el lienzo. Déjalo abierto mientras se genera. Si usa otro puerto, cámbialo en **Ajustes → ComfyUI**.

1. **El guion → el CSV.** Pásale el guion al chat de claude.ai: te devuelve `escenas-epNN.csv` (y, si hace falta, `checks-epNN.json`). Además de las columnas de siempre, lleva:
   - `vista`: `frontal`, `lateral`, `espalda` o `tres_cuartos` (qué imagen del personaje se adjunta);
   - `ejercicio`: desde la 0.11, el nombre del ejercicio en el **catálogo** (`catalogo-ejercicios.csv`, por ejemplo `Barbell_Curl` o `Wall_Sit`; ver abajo). Vale también un id de Free Exercise DB que no esté en el catálogo (por ejemplo `Side_Lateral_Raise`). Vacío = la pose solo por el texto;
   - `fase`: `0` (posición inicial) o `1` (final);
   - `zona_roja`: el músculo, con su clave de `musculos.toml` (por ejemplo `deltoides_lateral`); vacío = sin rojo;
   - `posicion`: `left`, `center` o `right` (dónde va el personaje, para dejar hueco al texto).
   Modos: `ejercicio` (con foto de la base) y `personaje` (sin foto).
2. **Añadir episodio** y, en «Estilo», elige **Canal de ejercicios: Blue Gains (ComfyUI, gratis)**. Copia al episodio el estilo del canal: las 4 vistas del personaje y sus prompts.
3. **Prompts:** verás el prompt de la pose y, debajo, el de la segunda pasada (la que pinta el músculo). Arriba, cuántas escenas y cuánto tardará. Pulsa **Generar**.
4. **Lo que pasa en cada escena:** 4 candidatas con la pose (sin rojo); en cada una, el detector de poses de ComfyUI (DWPose) encuentra hombros, codos, rodillas y tobillos, y **el programa pinta el músculo** sobre la piel azul (nunca los shorts, las manos ni las pesas); con esos mismos puntos mide si las manos están a la altura pedida y si los brazos están rectos; el juez de píxeles (rojo, posición, fondo) y el juez visual (Qwen3-VL: la pose, el lado del brazo, la palma, si el rojo cae en su sitio). Se queda la de más nota que pasa todo lo importante. Si no pasa ninguna, reescribe el prompt con lo que ha fallado y lo intenta otra vez (hasta 3 rondas). Si aun así no hay ninguna buena, deja la de más nota y la escena va a la **Redo list** para que la mires.
5. **Revisión:** como siempre, apruebas cada imagen (o la corriges, la regeneras o subes otra). Cada imagen lleva la nota del juez.
6. **Juez** (pestaña del episodio, donde estaba el Laboratorio): todas las candidatas de cada escena, con su nota y cada comprobación (❌ importante, ⚠️ aviso). Puedes **usar otra candidata** y marcar cada una como **buena, regular o mala**: con eso se mide cuánto acierta el juez (arriba, en %). Todo queda en `episodios\epNN\juez\` (`informe.csv` se abre con Excel).
7. **Exportar**, igual que siempre.

**Desde la 0.11: el banco de imágenes y el catálogo de ejercicios.** Cada ejercicio se llama igual en el CSV, en tu colección y en las ilustraciones de Simply Fitness: con el nombre que tiene en `catalogo-ejercicios.csv`. Son 229 ejercicios: el id de Free Exercise DB si existe (`Barbell_Curl`) y, si no, uno propio con el mismo formato (`Wall_Sit`). Con eso:
1. **Al añadir el episodio**, cada escena con `ejercicio`, `vista` y `fase` busca en el **banco de imágenes del canal** una imagen que ya muestre justo eso. Primero mira tus poses aprobadas (`biblioteca-poses\blue-gains\`) y después tu colección: la misma vista y la misma fase (en las posturas estáticas, cualquier fase), sin rojo y sin «técnica mal».
   - Si la hay, la pone **sin generar**. En Revisión sale «Del banco» y la apruebas o la cambias como cualquier otra.
   - En un mismo episodio no repite una imagen si hay otra.
2. **Si no la hay**, al pulsar **Generar** se dibuja tu personaje (imagen 1) con la pose de la ilustración de **Simply Fitness** de ese ejercicio (imagen 2).
   - Cada ilustración trae el inicio y el final: el programa recorta la posición que toca, le quita el rojo y la pone sobre blanco. Lo guarda en `referencias\simplyfitness\posiciones\`.
   - El prompt pide tu personaje y tu estilo, sin copiar la persona, la ropa ni el dibujo de la ilustración.
   - Una ilustración tuya del mismo ejercicio en `referencias\blue-gains\` va antes.
   - Una imagen de tu colección con rojo, o a medio movimiento, ya no va antes que la ilustración.
3. Si tampoco hay ilustración, se hace como antes: con una imagen parecida de tu colección o con la foto de Free Exercise DB.

**El catálogo para el chat de Guiones** es `docs-proyecto\07-catalogo-de-ejercicios.csv`, con su guía `07-catalogo-de-ejercicios.md`. Súbelos los dos al proyecto. Para cada ejercicio dice:
- qué vistas y fases ya están en el banco (esas escenas no se generan);
- la vista de su ilustración: es mejor pedir esa, porque FLUX copia la vista de la ilustración.

Cuando el banco crezca (cada escena que apruebas va a la biblioteca), rehaz el catálogo y vuelve a subirlo al proyecto. En la ventana negra:

```
.venv\Scripts\python herramientas\catalogo_ejercicios.py
```

Para añadir un ejercicio o corregir uno, cambia `catalogo-ejercicios.csv` (se abre con Excel). Estas son sus columnas:
- `coleccion`: las carpetas de tu colección que son ese ejercicio, separadas por `|`;
- `estatico`: `sí` si es una postura que se mantiene;
- `simplyfitness`: el nombre de su ilustración;
- `sf_vista`: la vista de la ilustración;
- `sf_figuras`: cuántas figuras trae la ilustración;
- `sf_orden`: `ab` si la primera figura es el inicio, `ba` si es al revés.

**Desde la 0.12: el flujo simple.** Con `flujo = "simple"` en `[generacion]` (ya puesto en el estilo de Blue Gains y en bg08):
- La imagen de la pose (imagen 2) sale solo de **tu personaje** haciendo ese ejercicio (aunque sea en otra vista; nunca una con rojo), de **tus ilustraciones** de `referencias\blue-gains\` o de la ilustración de **Simply Fitness si es de un hombre**. Si no hay ninguna, la pose sale **solo del texto**. Ya no se usan la foto de Free Exercise DB ni imágenes de ejercicios parecidos.
- El prompt es corto: la vista, tu personaje, la pose, el texto de la escena, el material y el estilo. Sin frases añadidas.
- Se dibujan **4 candidatas de golpe** y se pone en uso la de más nota. **Tú eliges** la buena en la pestaña **Juez** («Usar esta»). No hay rondas, ni una a una, ni se rehacen las manos.
- Para volver al flujo de antes, quita la línea `flujo = "simple"`.
- El personaje es «calvo, sin pelo» en su descripción (0.12.1): con la ilustración de un hombre, el modelo le copiaba el pelo.

**Arreglar una zona (0.12):** en el visor de una imagen, pestaña **Arreglar una zona**. Arrastra sobre la imagen para marcar el recuadro que está mal (una mano, una pesa, un pie), escribe qué cambiar (mejor en inglés) y, si quieres, añade una imagen de referencia de cómo tiene que quedar. Solo cambia lo de dentro del recuadro: el resto de la imagen queda igual, píxel a píxel. Sale una versión nueva (la anterior se queda en el historial) y la escena va a la Redo list. Tarda unos segundos.

**Probar Qwen-Image-Edit (0.13):** es un modelo más grande que FLUX, mejor para mantener el personaje. Ya está descargado en tu ComfyUI y configurado; no se ha generado nada. Para probarlo:
1. Abre ComfyUI y la web.
2. **Añadir episodio** con `csv-de-prueba\escenas-qwen01.csv` (5 escenas que salían mal con FLUX), y en «Estilo» elige **Canal de ejercicios: Blue Gains, con Qwen-Image-Edit**.
3. Pulsa **Generar**. Hace 2 candidatas por escena. En el portátil tarda bastante más que FLUX (el modelo no cabe en la tarjeta y ComfyUI usa la RAM): mira cuánto tarda la primera antes de esperar a las demás.
4. Compara en la pestaña **Juez** y en Revisión.

**En el portátil no cabe** (lo probamos el 21/11/2026: ComfyUI se cerró por falta de memoria). Para probarlo en una gráfica alquilada, sigue **`GRAFICA-ALQUILADA.md`**: con doble clic en `gpu-alquilada.bat` se descargan allí los modelos y se abre el túnel. **Reutilizar imágenes (0.15.0):** en Blue Gains, al **aprobar** una escena su imagen se guarda tal cual (con su fondo y su rojo) en `biblioteca-poses/blue-gains/aprobadas/`. Al **añadir un episodio** (o con «Poner del banco»), cada escena que pida lo mismo (misma vista, fondo, músculo en rojo y una descripción casi igual; o el mismo ejercicio y fase) recibe esa imagen **sin dibujar**. Las escenas sin ejercicio buscan además en tu **colección** una imagen con el mismo gesto: si es igual hasta en el fondo y el rojo, se pone tal cual; si es igual pero con otro fondo, se dibuja copiando su postura; si se parece, se usa como guía. En la lista de referencias de cada escena se ve cuál ha cogido. Si **quitas la aprobación** de una escena (0.15.4), su imagen sale del banco y ya no se reutiliza (se guarda aparte, en `aprobadas/quitadas/`).

**Mancuernas y primeros planos (0.15.1–0.15.3):** las mancuernas salen bien con la mancuerna de muestra. El repaso de mancuernas (una segunda pasada solo para ellas) está apagado desde la 0.15.3: no mejoraba nada y tardaba 26 s más por escena; se enciende con `repaso_mancuernas = true` en el estilo. En los primeros planos el personaje de referencia va de medio cuerpo, para que no dibuje el cuerpo entero. Y el gimnasio sale siempre igual: los estilos de Qwen llevan una imagen del gimnasio vacío (`refs/fondo-gimnasio.png`) que se adjunta en cada escena con el fondo del canal (en los primeros planos no: con ella salían de cuerpo entero).

**Siempre de cuerpo entero y primero la colección (0.16.6):** Blue sale siempre de cuerpo entero (solo se recortan los planos de una parte del cuerpo con el músculo en rojo). Antes de dibujar un ejercicio, el programa busca en tu colección algo que lo haga y, si lo hay, lo pone tal cual. Todo se dibuja a 8 pasos.

**La colección sin el rojo (0.16.7):** si una imagen de tu colección lleva el músculo en rojo y el plano no es un primer plano, al ponerla el rojo se pinta del azul de Blue (el fondo y las líneas no cambian). Y para no repetir la misma imagen en varias escenas, en `checks-<ep>.json` se puede poner una imagen de la colección como guía de la pose («referencia»), y esa escena se dibuja con Qwen copiando la pose.

**El músculo en rojo (0.16.4):** solo en los primeros planos, como en el vídeo de gemelos; en los planos enteros Blue va todo azul. El músculo sale del texto del plano si el CSV no lo dice.

**Colección y manos (0.16.3):** al preparar un episodio de Blue Gains, además de tus aprobadas, el programa busca en tu colección del canal: si una imagen muestra lo mismo, la pone tal cual, sin dibujar. Y en las escenas con mancuernas hace una pasada más centrada en las manos, para que sujeten bien (unos 1,5 minutos más por imagen; las demás siguen saliendo en unos 20 s).

**Planos de una parte del cuerpo (0.16.2):** si el guion pide un primer plano de los gemelos, el abdomen, el pecho, los hombros, las piernas o la espalda, el programa dibuja a Blue entero y recorta solo esa parte (como en el vídeo de gemelos del canal). Con los brazos sale de medio cuerpo. Cómo escribirlo en el guion: ficha 08.

**El estilo nuevo de Blue Gains (0.16.0–0.16.1):** el programa genera solo a Blue, centrado y con margen, sobre crema liso sin sombra, con lo que toca (pesas, banco, escalón, máquina, espejo, móvil). El fondo, la sombra, el tamaño, el lado y los textos los pone la edición, como en el vídeo de gemelos del canal. Vale para los episodios nuevos de Blue Gains; los que ya tienes (bg11) siguen como estaban. Si un plano necesita un sitio de verdad, escríbelo en la columna `fondo`.

**Ejercicios que Qwen no sabe dibujar (0.15.12):** dame una imagen del ejercicio (como la del banco Scott) y la paso a tu personaje con Qwen; tú eliges la mejor y queda en la biblioteca de poses para todos los episodios. Las dos mancuernas ya no se juntan en una larga, y el gimnasio sale siempre (antes, a veces, el fondo crema).

**8 pasos y pasada de afinado (0.15.11):** todos los planos se dibujan a 8 pasos (salen bien colocados), y los que llevan pesas reciben encima una pasada de afinado: se redibuja la mitad de la imagen con más detalle, sin mover la pose ni el fondo, para que las manos se cierren sobre el mango o la barra. Unos 2 minutos por plano con pesas en la gráfica alquilada. Se cambia con `afinar_pesas` (0 = sin pasada) en el estilo.

**Manos y primeros planos (0.15.7):** las escenas en las que sujeta algo (barra, mancuernas) se dibujan con 40 pasos y sin el acelerador, para que las manos se cierren sobre la barra y se vea el pulgar. Tardan unos 4 minutos cada una en la gráfica alquilada (las demás, 15-25 s); se cambia con `pasos_manos` en el estilo. Los primeros planos se dibujan enteros en el gimnasio de siempre y el programa los recorta de la cintura para arriba. El gimnasio de muestra ya no tiene banco ni barra (salían dos bancos).

**Lo que arreglé con tu feedback de bg11 (0.15.5):** la cara ya no saca boca ni cejas aunque el texto diga «disappointed» o «puzzled» (el sentimiento va en el cuerpo); los hombres grises, grises de pies a cabeza; las manos, cerradas sobre la barra o la mancuerna; la mancuerna, de tamaño normal; los primeros planos, en el mismo gimnasio; la ilustración de Simply Fitness se pasa a azul y gris antes de dársela a Qwen (salían abdominales blancos y pantalón azul marino).

**Fondo y músculo en rojo (0.14.0):** en Blue Gains el programa dibuja ya el fondo: el gimnasio del canal en las escenas normales, el fondo crema liso si en la columna `fondo` del CSV pones `crema`, o el sitio que escribas ahí en inglés (por ejemplo «a small bathroom with a mirror»). El músculo de la columna `zona_roja` se puede pintar de rojo en la misma imagen (`pintar_musculo = true` en el estilo), pero desde el 23/11/2026 Blue Gains va **sin pintar**. Para que el gimnasio salga siempre igual, se le puede dar una imagen de muestra (`fondo = "refs/fondo-gimnasio.png"` en las referencias del estilo).

**Mancuerna de muestra (0.13.6):** los estilos de Blue Gains llevan una mancuerna dibujada (`refs/mancuerna.png`, la elegiste tú) que se adjunta sola en las escenas con mancuernas, para que salgan lisas, hexagonales y sin letras. En la lista de referencias de cada escena sale como «mancuerna.png (muestra de mancuerna)». Para no usarla, quita la línea `mancuerna = …` del estilo. Hay tres estilos: **«con Qwen-Image-Edit (rápido, 4 pasos)»** (1 candidata por escena; la mitad de tiempo, quizá con algo menos de detalle: compáralo con el de 8 al empezar la sesión), **«con Qwen-Image-Edit»** (8 pasos) y **«con Qwen-Image-Edit (calidad completa)»** (40 pasos, más lento). Con el túnel abierto, en **Ajustes → ComfyUI** pon `http://127.0.0.1:8189`, pulsa **Comprobar** (prueba lo que has escrito) y **Guardar ajustes**; la cabecera del episodio dirá entonces que se genera en la gráfica alquilada.

A mano, en otra gráfica: copia allí los 4 archivos (`qwen_image_edit_2511_fp8mixed.safetensors`, `qwen_2.5_vl_7b_fp8_scaled.safetensors`, `qwen_image_vae.safetensors` y `Qwen-Image-Edit-2511-Lightning-8steps-V1.0-bf16.safetensors`, en las carpetas de modelos de su ComfyUI), pon su dirección en **Ajustes → ComfyUI** y, antes de generar, comprueba que está todo con `.venv\Scripts\python herramientas\comprobar_qwen.py <dirección de su ComfyUI>`.

**Siempre el mismo hombre (0.11.3):** de la ilustración solo se copia la pose. Al principio, si era de una mujer, el modelo copiaba también su cuerpo (el good morning de bg08). Ahora el estilo dice `sexo = "hombre"`, el prompt pide el cuerpo de tu personaje (y, si la ilustración es de una mujer, que no copie su cuerpo), y el juez mira si el cuerpo es de hombre: si no, esa candidata no vale. En el catálogo, `sf_persona` dice quién sale en cada ilustración y `frase` añade una frase propia al prompt de un ejercicio (por ejemplo, que la barra de dominadas va sujeta por dos postes).

Cinco ilustraciones no se pueden partir bien y no se usan: fondos en banco, pullover con mancuerna, burpees, crunch oblicuo y frog pump en Smith.

**Biblioteca de poses (desde la 0.10.2):** cuando apruebas una imagen de un ejercicio, su pose (sin el rojo) se guarda en `biblioteca-poses\<canal>\` con el nombre del ejercicio, la fase y la vista (por ejemplo `Side_Lateral_Raise_1_frontal.png`). La próxima vez que salga ese ejercicio en esa vista, el modelo copia la pose de ese dibujo en vez de la foto de Free Exercise DB, y sale mucho mejor: brazos, manos y mancuernas. Se queda la primera que apruebas; para cambiarla, en el visor de la imagen pulsa **Usar como pose de la biblioteca** (o borra el archivo).

**Tu colección como referencia (desde la 0.10.6):** si no hay pose en la biblioteca para ese ejercicio, el programa busca en tu colección ordenada (`coleccion\<nombre>\ordenadas\ejercicios\<Ejercicio>\`) una imagen de tu personaje haciendo ese ejercicio y la usa en vez de la foto de Free Exercise DB. Solo usa **una**, de más fiel a menos:
1. **El mismo ejercicio, la misma vista y la misma fase:** FLUX copia la pose.
2. **El mismo ejercicio en otra vista o fase** (primero una vista cercana: tres cuartos ↔ frente o lado): copia de ella el personaje, el material y cómo se agarra, y **la pose y la cámara las saca del texto**.
3. **Ninguna de ese ejercicio, pero sí de uno parecido** (por ejemplo, para el curl con barra, un curl inverso con barra; para el goblet squat, la sentadilla; para la extensión de piernas, la prensa): de ella **solo** el personaje y el dibujo; el ejercicio, el material, la pose y la cámara, del texto.

Entre las del mismo ejercicio gana la de la misma fase y sin rojo; nunca las de «técnica mal». Siempre le dice que no copie el rojo (el músculo lo pinta luego el programa). Si no hay nada parecido, se usa la foto, como antes. En «Prompts» verás en las referencias de la escena «(colección del canal)» y, si no es exacta, de qué manera se usa.

**Desde la 0.10.7:**
- **Sin pintar:** con `pintar_musculo = false` en `[generacion]` no se pinta el músculo, y el juez exige que no haya nada rojo (así también tumba las que copian el rojo de tus imágenes). El estilo de Blue Gains y bg05 ya lo llevan así; bg01, bg02 y bg04 siguen pintados.
- **El material, según el ejercicio:** la frase del material decía en todos los ejercicios «mancuernas negras hexagonales», y FLUX ponía pesas en la barra del jalón o una mancuerna en el goblet squat. Ahora cambia según el material del ejercicio: con mancuernas pide **dos pesas por mancuerna**; con barra, una barra recta con discos; con kettlebell, una kettlebell; con polea, el agarre sin pesas.
- **Si tu imagen lleva otro material que la escena** (un peso muerto con mancuernas para uno con barra), el material sale del texto. Lo sabe por lo que apuntó el juez al clasificar tu colección.
- **Una escena con la foto:** si para una escena prefieres la foto de Free Exercise DB aunque haya imagen tuya, pon en `checks-epNN.json` `"BG05-006": {"referencia": "foto"}`.
- **Una escena con una imagen concreta de tu colección (0.10.8):** pon su nombre, tal como está en `ordenadas`: `"BG05-008": {"referencia": "Barbell_Deadlift_lateral_inicio__BG 29_b29_dl_bot2_fix2_freak.png", "referencia_modo": "exacta"}`. Con `"exacta"` copia su pose; con `"suelta"`, el personaje, el material y el agarre, y la pose sale del texto. Sirve también una imagen de otro ejercicio (para el peso muerto rumano con barra, un peso muerto con barra de lado). Si no la encuentra, lo avisa en «Prompts» y usa la que toca.
- **Desde la 0.10.11:**
  - **Miembros de más:** el juez cuenta manos, pies, brazos y piernas en una pregunta aparte; si ve más de dos por personaje, la candidata no pasa. Caza los casos claros (cuatro brazos); los miembros de más mezclados con el cuerpo (el crunch de bg06, con tres piernas) todavía se le escapan.
  - **El material que falta:** si la escena es con mancuernas, barra o kettlebell y el juez no lo ve, no pasa (el curl con mancuernas salía con barra). Si el texto pide una mancuerna en cada mano y ve menos de dos, tampoco (salvo de lado, desde la 0.10.12: ahí la otra queda tapada por el cuerpo).
  - **Ilustraciones de fuera** como referencia: déjalas en `referencias\blue-gains\` con el nombre del ejercicio de Free Exercise DB y la fase (`Barbell_Bench_Press_-_Medium_Grip_1.png`), **una sola persona por imagen**. Se usan como la foto: copia la pose, no a la persona, su ropa ni su dibujo. Van después de la biblioteca y de una imagen tuya del mismo ejercicio en la misma vista y fase. Ojo con los derechos: mejor ilustraciones de licencia libre o tuyas. Esta carpeta no va a git.
  - **La fase de tu colección, por el nombre:** si el texto dice abajo (bottom, deep…) o arriba (at the top, chin above the bar…), elige la imagen cuyo nombre original lo diga (`squat_bot`, `pu_top`…).
  - **El mismo ejercicio con otro nombre** (tu «Crunch» por «Crunches», «Dumbbell_Hammer_Curl» por «Hammer_Curls») se usa como el mismo, no como uno parecido; y un parecido nunca con otro material.
  - **Una a una** se queda también con la primera que solo tenga avisos de fondo (máquina, banco, línea de suelo).
  - **Sin pintar, las manos vuelven a mirarse:** en los ejercicios con mancuernas se buscan los puntos del cuerpo aunque no se pinte, para mirar las manos de cerca y rehacerlas si hace falta.
- **La pasada de manos, más prudente (0.10.15)**, tras ver bg07 (pegó una mancuerna sobre la cara, otra en la mano apoyada en el banco y otra en un pie):
  - solo rehace **las manos que el juez ve mal**, no todas;
  - **no toca una mano con la cabeza o un pie dentro de su recorte**;
  - si solo encuentra una mano, no la toca (podía ser un pie);
  - y el juez **vuelve a mirar la imagen** con las manos rehechas: si ya no pasa, se queda la de antes.
  En bg07 la pasada de manos está desactivada (`pasada_manos = false` en su estilo).
- **Una mano sin pesa (0.11.2):** si el juez no ve ninguna pesa en una mano (la apoyada en el banco en la patada de tríceps o el remo a una mano), no se toca: la pasada le ponía una mancuerna.
- **Una sola pesa a dos manos (0.11.1):** en el goblet squat, la elevación frontal a dos manos, la extensión de tríceps o el pullover con una mancuerna (o si el texto dice «goblet» u «one dumbbell… with both hands») no hay pasada de manos: ponía una mancuerna en cada mano y en bg08 dejó la del goblet squat emborronada.
- **Candidatas una a una (0.10.10):** con `una_a_una = true` en `[generacion]`, el programa dibuja una candidata, el juez la mira y, si saca **100** (todo bien, sin avisos), se queda con ella y pasa a la escena siguiente; si no, dibuja otra, hasta 4. Si ninguna saca 100, sigue como siempre (la mejor que pase, o reescribe y otra ronda). Va más rápido cuando la primera sale bien, pero tendrás menos candidatas donde elegir. Desde el 21/11/2026 está activado en el estilo de Blue Gains: los episodios nuevos lo copian.
- **Usar una candidata sin pintar:** en la pestaña Juez puedes usar también la pose sin pintar (`…_pose.png`) de una candidata, y se guarda con lo que dijo el juez de ella. Para no usarla, pon `usar_coleccion = false` en `[generacion]` del `estilo-ejercicios.toml`; para usar solo una colección, `coleccion = "bg_coleccion_1131"`.

**Pasada de manos (desde la 0.10.3):** si el ejercicio lleva material (de momento, mancuernas) y en `biblioteca-poses\<canal>\manos\` hay una mano para ese material (`dumbbell.png`), al terminar cada escena el programa rehace las dos manos de la imagen elegida mirando esa mano: el puño cerrado en el mango y una pesa a cada lado. Tarda unos 15 segundos por mano. Para las escenas de espaldas usa `dumbbell_espalda.png` (el dorso de la mano y la mancuerna colgando, vista desde atrás); si no existe, usa la general. Vale lo mismo para cualquier vista: `dumbbell_<vista>.png`. Desde la 0.10.5 también puede haber una mano para un ejercicio concreto, que va antes que la de la vista: `dumbbell_<ejercicio>_<fase>_<vista>.png` (por ejemplo `dumbbell_Side_Lateral_Raise_1_frontal.png`, con la palma hacia el suelo), `dumbbell_<ejercicio>_<vista>.png` o `dumbbell_<ejercicio>.png`. Si en el `.json` de la mano pones `"agarre"` (en inglés), esa frase sustituye a la del prompt que dice cómo se coge la mancuerna. La mano de referencia es un primer plano del personaje con el antebrazo entrando recto desde abajo o desde arriba (colgando); si la cambias, el programa vuelve a medirla solo. Para no hacerla, pon `pasada_manos = false` en `[generacion]` del `estilo-ejercicios.toml`.

Desde la 0.10.4, la mano nueva se nota menos pegada:
- se pone sobre el antebrazo tal como está dibujado, con su centro y su ancho de cerca de la muñeca;
- lo que FLUX devuelve se iguala en claridad con la imagen, así no quedan manchas claras en los shorts;
- sus líneas se engordan hasta el grosor de las del personaje;
- el antebrazo se queda el del personaje hasta la muñeca (la costura cae ahí, donde empieza la mano), pero la pesa nueva entra entera;
- si se ha corrido unos píxeles, se recoloca.

Si no pasa ninguna candidata, la de más nota también pasa por las manos y el juez la vuelve a mirar: si con la mano nueva ya pasa, la escena no va a la Redo list. Cada vez que regeneras una escena se usan semillas nuevas: salen imágenes distintas y las candidatas de antes no se sobrescriben.

**Desde la 0.10.5, las manos que ya están bien no se rehacen.** Antes de la pasada de manos, el juez mira cada mano de cerca (un recorte agrandado) y contesta dos cosas: si se ven los dedos y cuántas pesas ve. Si es de frente o de lado y en las dos manos se ven los dedos y 1 o 2 pesas, se quedan como están. Se rehacen siempre:
- de espaldas (ahí el juez no distingue una mano buena de una mala, y la mano de la biblioteca ya da la pesa de canto);
- si el juez ve la palma mal (la mano de la biblioteca la puede arreglar);
- si DWPose no encuentra las dos manos.

Tarda unos 5-10 segundos más por escena. Para no mirarlas (y rehacerlas siempre, como antes), pon `mirar_manos = false` en `[generacion]`. En el `.json` de la imagen, `manos.mirada` dice qué vio el juez y `manos.pasada` si se rehicieron.

**El juez cuenta personajes y mancuernas (0.10.5):** si ve más de un personaje, o más de dos mancuernas en un ejercicio con mancuernas, la candidata no pasa. Se probó con 58 imágenes: cazó las tres que tenían cosas de más (dos personajes, cuatro mancuernas, cuatro brazos con cuatro mancuernas) y dio una falsa alarma (contó 4 mancuernas en una buena); eso solo cuesta una ronda más. Las frases para reescribir el prompt cuando falla vienen con el programa; si quieres otras, ponlas en `juez-reglas.toml` con las claves `[personajes]` y `[mancuernas]`.

Qué se puede cambiar (con el Bloc de notas):
- `episodios\epNN\estilo-ejercicios.toml`: el personaje, las plantillas de los prompts, cuántas candidatas por escena (`semillas`), cuántas rondas, y si se pinta en dos pasadas.
- `musculos.toml` (carpeta del programa): la zona roja de cada músculo en cada vista. Se describe por su **forma y posición** y diciendo lo que se queda azul (el modelo no sabe qué es «el trapecio»).
- `juez-reglas.toml`: las frases con las que el juez reescribe el prompt según lo que falle.
- Un **canal nuevo** con el mismo estilo y otro personaje: copia `estilos\blue-gains` con otro nombre, cambia las 4 imágenes de `refs\` y el bloque `personaje` (y `canal`). Sale solo en «Añadir episodio».

Lo que necesita ComfyUI (ya instalado el 16/11/2026): `flux-2-klein-4b.safetensors`, `qwen_3_4b.safetensors`, `flux2-vae.safetensors`; para el juez, `qwen3vl_4b_fp8_scaled.safetensors`; y, para pintar el músculo, el paquete de nodos **comfyui_controlnet_aux** (DWPose; sus modelos se bajan solos la primera vez).

**Ordenar una colección de imágenes del canal (0.10.5):** con ComfyUI abierto, el juez puede mirar una carpeta entera de imágenes y decir qué es cada una (ejercicio, vista, fase, material, músculo en rojo). Pon las imágenes en `coleccion\<nombre>\imagenes\` y, en la ventana negra (en la carpeta del programa):
1. `.venv\Scripts\python herramientas\clasificar_coleccion.py coleccion\<nombre>` → `juez.jsonl` (unos 4-5 s por imagen; si se corta, al volver a lanzarlo sigue por donde iba). Con `--muestra 40` mira solo 40 al azar, para probar.
2. `.venv\Scripts\python herramientas\renombrar_coleccion.py coleccion\<nombre>` → copias con el nombre del ejercicio en `ordenadas\` (`ejercicios\<Ejercicio>\`, `variantes\`, `otras\` y `descartadas\`) y la lista de todas en `ficha.csv` (se abre con Excel). Las correcciones a mano van en `revision.json`.
Las imágenes originales no se tocan nunca, y las copias que ya existen no se sobrescriben. La colección `bg_coleccion_1131` (1.219 imágenes) ya está ordenada.

## Las otras páginas

- **Imágenes** (el estudio, común a todos los episodios): para crear o editar imágenes con libertad, como en Higgsfield. El prompt se envía tal cual, sin las reglas de ningún episodio, salvo que marques «Añadir el estilo de» y elijas el episodio.
  - **Crear:** escribe el prompt y, si quieres, adjunta imágenes. En «Añadir referencias de» eliges de qué episodio se ven sus referencias.
  - **Editar una imagen:** sube una imagen (botón, arrastrar o Ctrl+V) o elige una del programa; la primera adjunta es la que se edita. Escribe el cambio en inglés.
  - En el resultado: **Seguir editando** (el siguiente cambio se hace sobre esa imagen), **Usar como entrada**, **Descargar** o **Guardar como referencia de un episodio**: eliges el episodio y qué referencia es (imagen maestra, hoja de vistas, Fernando, un elemento fijo o estilo). La que tenía ese episodio no se borra: se mueve a su `refs\anteriores\`.
  - Todo se guarda en `estudio\` (lo que subes, en `estudio\entradas\`).
- **Elementos fijos** (en la pestaña Estilo de cada episodio): Fernando, la mochila, el salón y el móvil, en el estilo de 21 Days In. Cada uno tiene su botón «Crear en Imágenes», que deja el prompt preparado con la imagen maestra adjunta. Cuando te guste el resultado, pulsa «Guardar como referencia» y elige el episodio y el elemento. Desde entonces se adjunta solo en las escenas de ese episodio que lo nombran (*backpack*, *living room*, *phone*…).
- **Ajustes:** clave, modelo, resolución, imágenes a la vez, si se adjunta la hoja de vistas de Gus y la moneda de los precios. «Generar una imagen de prueba» hace una imagen sencilla en Imágenes. En euros, el cambio de referencia del Banco Central Europeo se actualiza solo cada día y se guarda en `cambio.json`. Google cobra en dólares, así que en euros es una estimación.
- **Lo gastado (abajo en el menú, y la cifra «Gastado» de la tabla):** lo que llevas gastado en la API de Gemini y lo de hoy. Se actualiza solo en cuanto termina cada imagen. Si lo pulsas, sale por episodio (con su Laboratorio), Imágenes y mes, y lo que cuesta de media una imagen. Se calcula con los tokens que devuelve Google en cada imagen (entrada con las referencias, razonamiento e imagen) y la tarifa de `programa/precios.py`. No cuenta las peticiones que fallaron. Para que cuadre con lo que te cobra Google, en **Ajustes → Ajustar lo gastado con tu saldo de Google** escribe lo que llevas gastado según AI Studio (lo que metiste menos lo que te queda), cuando no se esté generando nada: el programa saca la proporción y la usa en todos los precios. Se guarda en `ajuste-gasto.json`.
- **Modo oscuro:** el botón redondo de abajo del menú cambia entre Automático (como Windows), Oscuro y Claro. Se recuerda en ese navegador, igual que si el menú está contraído.

## Carpetas

```
programa-imagenes\
  imagenes.bat           doble clic para abrir la web
  instalar.bat           reinstala o actualiza lo necesario (lo llama imagenes.bat)
  bloques-prompt.toml    la copia de la Guía visual de 21 Days In (lo actualiza Claude); de aquí salen
                         los bloques de los episodios nuevos del canal
  config.toml            ajustes (se cambian desde la web)
  .env                   tu clave (no se comparte)
  catalogo-ejercicios.csv  el nombre de cada ejercicio, sus carpetas de la colección y su ilustración (0.11)
  biblioteca-poses\      las poses aprobadas de cada canal de ejercicios (y manos\)
  coleccion\             tus colecciones de imágenes del canal (originales y ordenadas\)
  referencias\           ilustraciones de fuera: blue-gains\ (las tuyas) y simplyfitness\ (con posiciones\)
  refs\                  las referencias comunes de 21 Days In: de aquí salen las de los episodios nuevos
  episodios\
    ep01\                escenas-ep01.csv, episodio.json (canal y título),
                         bloques-prompt.toml y refs\ (su estilo), laboratorio\,
                         imagenes\, estado.json, lotes-google.json (los lotes enviados), exportadas\
    biblioteca\          biblioteca.csv (hoja de expresiones, estados de Fernando, fondos, recortables)
    .papelera\           los episodios que has borrado desde la web, enteros
  pruebas\               lo del Laboratorio común de antes de la 0.7 (las pruebas hechas desde una fila
                         de un episodio salen también en el Laboratorio de ese episodio)
  estudio\               lo de Imágenes (entradas\ = imágenes que subes)
  programa\              el código
  tests\                 pruebas sin gastar: .venv\Scripts\python -m unittest discover -s tests
```

Al abrir la 0.7 por primera vez, el programa **copia** el estilo de 21 Days In (`refs\` y `bloques-prompt.toml`) a cada episodio que ya había y les pone el canal «21 Days In». No borra nada. Lo hace una sola vez: los episodios que añadas después llevan el estilo que les copies.

## Si algo falla

- **Falta la clave / 401 / 403:** ponla en Ajustes y comprueba que el proyecto tenga la API de Gemini y la facturación activadas.
- **429 que no se va:** límite de ritmo o cupo del día. Baja «Imágenes a la vez» a 1 o espera.
- **«No encuentra el modelo» (404):** Google ha cambiado el nombre. Cámbialo en Ajustes (mira <https://ai.google.dev/gemini-api/docs/image-generation>).
- **«Este episodio todavía no tiene estilo»:** ve a su pestaña Estilo y cópiale el de otro episodio.
- **«No se ha podido enviar el lote»:** lee el motivo en el aviso. No ha llegado a Google, así que no se ha cobrado nada; vuelve a mandarlo cuando esté resuelto.
- **Un lote que no termina:** Google lo cancela solo a las 48 horas, sin cobrar lo que no hizo. Esas escenas vuelven a quedar libres.
- **Algo raro en las imágenes de Gus (marca de agua):** desactiva «Adjuntar la hoja de vistas» en Ajustes.
- Los fallos de cada episodio quedan en `episodios\epNN\errores.log` (los de su Laboratorio, en `episodios\epNN\laboratorio\errores.log`).

La ficha técnica vive en el proyecto de Claude: `claude/06-programa-de-imagenes.md`.
