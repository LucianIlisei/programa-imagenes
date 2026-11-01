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
