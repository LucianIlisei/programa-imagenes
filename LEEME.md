# Programa de imágenes — 21 Days In (v0.6.1)

Una web en tu ordenador para hacer las ilustraciones de cada episodio: lee el CSV de escenas, te enseña los prompts y lo que va a costar, genera **una imagen por escena** cuando lo apruebas, te deja aprobar, corregir o regenerar cada una y exporta las aprobadas para el montaje. No publica nada.

## Abrirlo

1. La primera vez instala **Python 3.12 o posterior** desde <https://www.python.org/downloads/> y marca **«Add python.exe to PATH»** en el instalador.
2. Haz doble clic en **`imagenes.bat`**. La primera vez instala lo que falta (tarda un minuto) y luego abre la web en el navegador (`http://127.0.0.1:8765`).
3. Deja abierta la ventana negra mientras lo usas. Si cierras el navegador, vuelve a hacer doble clic en `imagenes.bat` y se abre otra vez.
4. La primera vez, ve a **Ajustes**, pega tu clave de la API de Gemini y pulsa «Probar la clave». La clave se crea en <https://aistudio.google.com/apikey> y necesita un proyecto con **facturación activada** (las imágenes no tienen nivel gratuito).

## Un episodio

1. **Añade el episodio.** Descarga el CSV del proyecto (`claude/escenas-ep02.csv`) y, en la web, pulsa «Añadir episodio» y elígelo. También vale crear a mano la carpeta `episodios\ep02\` y meter el CSV dentro.
2. **Prompts y coste.** La web enseña el prompt de cada escena, los bloques que lleva, las imágenes que adjunta y el coste total. Si está bien, pulsa **«Aprobar y generar»**. Se genera una imagen por escena; puedes pararlo cuando quieras y, si se corta, al volver a pulsar solo hace lo que falta.
3. **Revisión.** Cada imagen hay que aprobarla. Ábrela y elige:
   - **Aprobar** (o la tecla `A`): pasa sola a la siguiente pendiente.
   - **Corregir esta imagen:** escribe el cambio en inglés (o pulsa una de las correcciones habituales). Se hace sobre la misma imagen.
   - **Regenerar:** una imagen nueva desde cero con el mismo prompt, con una indicación extra opcional.
   - **Editar el prompt:** sale el prompt completo que se envió; lo cambias y se hace una imagen nueva con ese texto exacto y las mismas imágenes adjuntas. Solo para esa versión: el CSV no cambia («Volver al prompt del CSV» lo deja como estaba). En el historial sale como «Prompt editado».
   - **Subir una imagen para sustituirla** (o arrastrarla encima del visor): la imagen que subes pasa a ser una versión nueva, en uso y pendiente de aprobar; la anterior se queda en el historial. No pasa por Gemini, así que no cuesta nada. Avisa si no tiene la forma de la escena (16:9, o 1:1 en los elementos).
   Las versiones anteriores no se borran: están en el historial por si quieres volver a una.
4. **Exportar.** Cuando todo está aprobado, deja en `episodios\ep02\exportadas\` una imagen por plano con su id (`E02-006.png`), las copias de los planos repetidos, las placas de color de los planos de solo texto y `lista-montaje.csv` (se abre en Excel) con lo que hay que rotular.

**Entornos y elementos.** El CSV puede traer lo que se repite en el episodio:
- **Entornos:** lugares (filas de modo `entorno` y la columna `entorno` en cada escena).
- **Elementos:** objetos, ropas de Gus o personajes secundarios (filas de modo `elemento` y la columna `elementos` en cada escena, con los ids separados por `|`).

Al pulsar «Aprobar y generar» se hacen primero los entornos (vacíos) y los elementos (solos, en 1:1). Cada escena espera a que estén aprobados su entorno y todos sus elementos, y entonces se genera sola con sus imágenes adjuntas, para que todo cuadre. Si un elemento es ropa de Gus, se adjunta también su imagen maestra. Ni los entornos ni los elementos se exportan.

Para probarlos antes sin gastar en todo el episodio, usa el **Laboratorio → «Probar una fila de un episodio»**. Escribe el id (por ejemplo `E01-O02`), pulsa «Cargar» y genera a 1K. Si te gusta un entorno o un elemento, ábrelo y pulsa **«Aprobar para el episodio»**: queda aprobado en el episodio sin volver a generarlo. Las escenas que cargues después en el Laboratorio ya lo llevan adjunto.

**Guion.** Si en la carpeta del episodio está también `guion-ep02.csv` (lo crea el chat de Guiones; se sube con el mismo botón «Añadir episodio»), en «Revisión → Todo el guion» ves la historia entera plano a plano: las ilustraciones con su imagen y las fotos, motion y artículos con un hueco que dice qué son. Cada plano lleva la frase que suena, y al abrir una imagen ves su frase con la de antes y la de después, para comprobar que cuadra.

Las escenas que son corrección de otra (en el ep. 1, E01-061: «same shot as E01-060») se generan solas cuando apruebas la escena de la que salen.

### Storyboard y redo list

- **Storyboard** (botón en Revisión): una escena cada vez, en orden (primero los elementos del episodio y luego la historia; los entornos no salen, se aprueban en la cuadrícula). La imagen en grande y debajo su frase del guion. Botones: **Aprobar**, **Editar**, **Regenerar**, **Editar el prompt** y **Subir imagen**. Al aprobar pasa a la siguiente por revisar. Las que aún esperan a un entorno o elemento también salen, con lo que les falta. Teclas: ← → para moverte y A para aprobar. Abajo, la tira con todas las escenas (verde = aprobada, ámbar = en la redo list).
- **Redo list**: las que has editado, regenerado, con el prompt cambiado o sustituidas, desde el storyboard o desde cualquier otro sitio. Desde ahí las vuelves a editar, regenerar o cambiar el prompt, o las apruebas; al aprobarlas salen de la lista. Pulsa la imagen para verla en grande con su historial.

## Las otras páginas

- **Laboratorio:** para probar prompts del canal (con los bloques de la Guía visual) sin tocar ningún episodio. Las pruebas se guardan en `pruebas\`. También puedes cargar una fila de un episodio, con su entorno y sus elementos (ver arriba).
- **Estudio:** para crear o editar imágenes con libertad, como en Higgsfield. El prompt se envía tal cual (sin las reglas del canal, salvo que marques «Añadir el estilo del canal»).
  - **Crear:** escribe el prompt y, si quieres, adjunta imágenes de referencia.
  - **Editar una imagen:** sube una imagen (botón, arrastrar o Ctrl+V) o elige una del programa; la primera adjunta es la que se edita. Escribe el cambio en inglés.
  - En el resultado: **Seguir editando** (el siguiente cambio se hace sobre esa imagen), **Usar como entrada**, **Descargar** o **Guardar como referencia** (imagen maestra, hoja de vistas, Fernando o estilo). La referencia anterior no se borra: se mueve a `refs\anteriores\`.
  - Todo se guarda en `estudio\` (lo que subes, en `estudio\entradas\`).
- **Elementos fijos** (en la página Estilo): Fernando, la mochila, el salón y el móvil, que salen en todos los vídeos. Cada uno tiene su botón «Crear en el Estudio», que deja el prompt preparado con la imagen maestra adjunta para el estilo. Cuando te guste el resultado, pulsa «Guardar como referencia» y elige el elemento. Desde entonces se adjunta solo en las escenas que lo nombran (*backpack*, *living room*, *phone*…). Se guardan en `refs\elementos\`.
- **Estilo:** los bloques de prompt que se usan ahora (copia de la Guía visual) y las imágenes de referencia que se adjuntan. Se actualiza sola: si cambias una imagen de `refs\` (mismo nombre, JPG o PNG) la verás al momento. Desde aquí se comprueba si los bloques coinciden con la Guía.
- **Ajustes:** clave, modelo, resolución, imágenes a la vez, si se adjunta la hoja de vistas de Gus y la moneda de los precios. En euros, el cambio de referencia del Banco Central Europeo se actualiza solo cada día y se guarda en `cambio.json`. Google cobra en dólares, así que en euros es una estimación.
- **Lo gastado (arriba a la derecha):** lo que llevas gastado en la API de Gemini y lo de hoy. Se actualiza solo en cuanto termina cada imagen. Si lo pulsas, sale por episodio, Laboratorio, Estudio y mes, y lo que cuesta de media una imagen. Se calcula con los tokens que devuelve Google en cada imagen (entrada con las referencias, razonamiento e imagen) y la tarifa de `programa/precios.py`. No cuenta las peticiones que fallaron. Para que cuadre con lo que te cobra Google, en **Ajustes → Ajustar lo gastado con tu saldo de Google** escribe lo que llevas gastado según AI Studio (lo que metiste menos lo que te queda), cuando no se esté generando nada: el programa saca la proporción y la usa en todos los precios. Se guarda en `ajuste-gasto.json`.

- **Modo oscuro:** el botón redondo de arriba a la derecha cambia entre Automático (como Windows), Oscuro y Claro. Se recuerda en ese navegador.

## Carpetas

```
programa-imagenes\
  imagenes.bat           doble clic para abrir la web
  instalar.bat           reinstala o actualiza lo necesario (lo llama imagenes.bat)
  bloques-prompt.toml    los bloques de la Guía visual (lo actualiza Claude)
  config.toml            ajustes (se cambian desde la web)
  .env                   tu clave (no se comparte)
  refs\                  gus-master.jpg, gus-turnaround.jpg, fernando.png, estilo\, elementos\, anteriores\
  episodios\
    ep01\                escenas-ep01.csv, imagenes\, estado.json, exportadas\
    biblioteca\          biblioteca.csv (hoja de expresiones, estados de Fernando, fondos, recortables)
  pruebas\               lo del Laboratorio
  estudio\               lo del Estudio (entradas\ = imágenes que subes)
  programa\              el código
  tests\                 pruebas sin gastar: .venv\Scripts\python -m unittest discover -s tests
```

## Si algo falla

- **Falta la clave / 401 / 403:** ponla en Ajustes y comprueba que el proyecto tenga la API de Gemini y la facturación activadas.
- **429 que no se va:** límite de ritmo o cupo del día. Baja «Imágenes a la vez» a 1 o espera.
- **«No encuentra el modelo» (404):** Google ha cambiado el nombre. Cámbialo en Ajustes (mira <https://ai.google.dev/gemini-api/docs/image-generation>).
- **Algo raro en las imágenes de Gus (marca de agua):** desactiva «Adjuntar la hoja de vistas» en Ajustes.
- Los fallos de cada episodio quedan en `episodios\epNN\errores.log`.

La ficha técnica vive en el proyecto de Claude: `claude/06-programa-de-imagenes.md`.
