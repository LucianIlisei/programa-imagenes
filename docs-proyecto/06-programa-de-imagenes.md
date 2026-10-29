# Programa de imágenes — ficha técnica

> La mantiene el chat del Programa de imágenes y, desde el 29/10/2026, Claude Code en la carpeta del programa. Última actualización: 29 de octubre de 2026 (paso a Claude Code; v0.6.1).
> Se actualiza cada vez que cambia el programa: cómo se usa, qué lee y qué genera. El código no vive en el proyecto; aquí solo está su ficha.

## Qué es y estado

- **Qué es:** una aplicación web local (Python y la API de Gemini) que se usa entera desde el navegador. Lee el CSV de escenas de un episodio, enseña los prompts y el coste, genera **una imagen por escena** cuando el creador lo aprueba, obliga a aprobar cada imagen (con opción de corregirla o regenerarla) y exporta las aprobadas para el montaje. Tiene además un **Estudio** para crear o editar imágenes sueltas con libertad, como en Higgsfield. También gestiona **elementos fijos** (mochila, salón, móvil), y **entornos** y **elementos** de cada episodio (lugares, objetos, ropas de Gus y personajes secundarios), para que lo que se repite salga igual. No publica nada.
- **Estado:** v0.6.1, probada sin gastar con 78 pruebas automáticas (10 de ellas de la conexión con la API contra un servidor falso) y recorridos completos en el navegador con un Gemini falso. **La primera imagen real se generó el 21/10/2026 a las 20:36** en el Laboratorio (1K, 16,8 s, a la primera, unos 4.900 tokens): la facturación ya está activa y la conexión funciona en el ordenador del creador.
- **Dónde vive el código:** en el ordenador del creador (Windows 11), en `C:\Users\lucia\Documents\21 Days In\programa-imagenes`. El chat del Programa de imágenes lo escribe ahí directamente cuando la sesión está enlazada al ordenador. Al copiar: cada envío va en una carpeta de envío nueva, y después se lee de vuelta el archivo para comprobar que ha llegado bien. El 22/10/2026, dos archivos subidos varias veces seguidas desde la misma ruta llegaron con la versión anterior. Sin repositorio: [POR DEFINIR] si se quiere subir a GitHub.
- **Desarrollo con Claude Code (desde el 29/10/2026):** el creador va a ampliar la web con Claude Code abierto en la carpeta del programa.
  - Allí están `CLAUDE.md` (reglas, mapa del código, cómo probar sin gastar y lo pendiente) y `docs-proyecto\`, con copias del 29/10/2026 de los documentos 01, 02, 03, 04 y 06 y de los CSV del ep. 1 del 28/10/2026.
  - Para probar la web sin gastar, `herramientas\demo_sin_gastar.py` la abre con un Gemini falso, sobre una copia de los datos.
  - Claude Code no escribe en el proyecto: cuando cambie esta ficha (o la Guía visual), el creador sube `docs-proyecto\06-programa-de-imagenes.md` al proyecto y sustituye `claude/06-programa-de-imagenes.md`.
  - Si este chat vuelve a tocar el programa, antes lee la ficha de la carpeta, por si es más nueva que esta.
- **Requisitos:** Python 3.12 o posterior (con «Add python.exe to PATH»; el creador tiene el 3.15.1), conexión a internet y una clave de la API de Gemini cuyo proyecto tenga la **facturación activada**: los modelos de imagen tienen cuota 0 en el nivel gratuito. Según la [documentación de facturación](https://ai.google.dev/gemini-api/docs/billing), se activa en AI Studio → Proyectos → «Set up billing»: cuenta de facturación de Cloud con forma de pago y, con Prepay, compra mínima de 5 US$ de crédito. El nivel 1 tiene un tope de 250 US$ al mes y se puede poner un tope de gasto por proyecto (experimental). La única dependencia del programa es Pillow.
- **Cómo se abre:** doble clic en `imagenes.bat`. La primera vez instala lo necesario en `.venv` (llama a `instalar.bat`) y después abre `http://127.0.0.1:8765` en el navegador. La ventana negra tiene que quedarse abierta mientras se usa. Si ya estaba abierta la misma versión, solo abre el navegador. Si hay una versión anterior abierta, le pide que se cierre y ocupa su sitio; las versiones anteriores a la 0.2.1 no saben cerrarse solas y su ventana hay que cerrarla a mano. La clave se pega en la página Ajustes y se guarda en `.env`.
- **Si algo falla al arrancar:** doble clic en `diagnostico.bat`. Comprueba que el programa carga y que la clave funciona (gratis) y lo apunta en `diagnostico.txt`, que el chat puede leer desde el ordenador enlazado. No detecta si el proyecto está en el nivel gratuito: eso solo se ve al generar.
- Instrucciones para el creador en `LEEME.md` dentro de la carpeta.

## Flujo de trabajo (decidido por el creador el 21/10/2026)

1. **Añadir el episodio:** el creador descarga `claude/escenas-epNN.csv` del proyecto y lo mete en una carpeta con el nombre del episodio (`episodios\ep02\`), o lo sube con el botón «Añadir episodio», que crea la carpeta. La web detecta las carpetas sola.
2. **Prompts y coste:** la web enseña, escena por escena, el prompt completo, los bloques que lleva, las imágenes que adjunta y avisos (por ejemplo, que aún no hay referencia de Fernando), con el coste total. El creador pulsa «Aprobar y generar» y confirma el coste.
3. **Una imagen por escena.** No hay variantes. Si una no vale, se **corrige** (edición sobre esa imagen, en la misma conversación de Gemini) o se **regenera** desde cero, con una indicación extra opcional. Ninguna versión se borra: quedan en un historial y se puede volver a una anterior.
4. **Aprobación obligatoria de todas las imágenes**, aunque solo haya una. Corregir o regenerar una imagen aprobada deja la nueva versión pendiente de aprobar.
5. **Exportar:** solo se puede cuando todas las escenas que se generan están aprobadas.

Antes de tocar un episodio de verdad, el creador va a enseñar al chat cómo quiere los prompts y las imágenes (ver «Cómo se aplica el entrenamiento»).

## Contrato de entrada: CSV de escenas

Lo crea el chat de Guiones junto a cada guion: `claude/escenas-epNN.csv` (ejemplo real: `claude/escenas-ep01.csv`, v3, con 205 filas). Tiene dos columnas opcionales: `entorno` (desde el 22/10/2026) y `elementos` (desde la v0.5.0). Un CSV con 7 u 8 columnas sigue valiendo:

```
id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos
```

- `modo`: `escena`, `primer_plano`, `objeto`, `fondo`, `entorno` y `elemento` se generan; `solo_texto` y `repetir:<id>` no se generan (al exportar, `solo_texto` se convierte en una placa del color `fondo_hex` y `repetir:<id>` en una copia de la imagen aprobada de ese id).
- Bloques del prompt: GUS si `escena_en` contiene la palabra «Gus»; FERNANDO si contiene «Fernando»; HUMANS si contiene «silhouette». Vale el plural («silhouettes») y no confunde palabras parecidas («gust»). STYLE y BACKGROUND siempre. Las palabras están en `bloques-prompt.toml`.
- En `objeto`, `fondo` y `entorno` (sus plantillas dicen «no characters») no se buscan Gus ni las siluetas: «the desk of Gus's station bedroom» o «Gus's phone» ya no meten a Gus (desde la v0.5.0; en el CSV v3 pasaba en 9 filas). Fernando sí se busca, porque puede ser el objeto.
- `en_edicion` nunca va al prompt: sale en la lista de montaje.
- **Entornos:**
  - Una fila de modo `entorno` (id `E02-L01`…, sección `entornos`, `escena_en` con el lugar vacío y sus 2–3 objetos, `en_edicion` con el nombre en español) es un lugar que se repite en el episodio.
  - Las filas `escena`, `objeto` y `fondo` que pasan allí llevan su id en la columna `entorno`, o `salon` para el salón de Gus (elemento fijo). En `primer_plano` la columna se ignora, con un aviso.
  - Si `entorno` apunta a una fila que no es de modo `entorno`, el CSV da error. Si apunta a algo que no existe, se avisa y se genera sin entorno.
  - Los entornos se generan primero. Las escenas que pasan en uno esperan a que se apruebe y se encargan solas al aprobarlo. Se generan con su imagen adjunta y el bloque ENTORNO. No se exportan ni salen en la lista de montaje.
- **Elementos del episodio** (desde la v0.5.0):
  - Una fila de modo `elemento` (id `E01-O01`…, sección `elementos`, `fondo_hex` `#F4EBCF`, `escena_en` con el elemento solo, de frente y entero, `en_edicion` con el nombre en español) es un objeto, una ropa o disfraz de Gus o un personaje secundario que se repite.
  - Las filas que se generan (también `primer_plano`) citan los suyos en la columna `elementos`, separados por `|` (también valen «,» o «;»). En entornos, elementos, `solo_texto` y `repetir` la columna se ignora, con un aviso.
  - Si un id citado no está en el CSV o no es de modo `elemento`, el CSV da error. Si un elemento no lo cita ninguna escena, avisa.
  - El tipo sale de su descripción: **ropa de Gus** si dice «Gus», **personaje** si dice «silhouette» y **objeto** en el resto.
  - Se generan primero, en **1:1**, con la plantilla `elemento`: con Gus, adjuntando su imagen maestra y la hoja de vistas; sin Gus, con la maestra solo por el estilo.
  - Una escena espera a que estén aprobados su entorno y **todos** sus elementos, y se encarga sola cuando lo están. Se genera con la imagen aprobada de cada elemento y su frase: ELEMENTO DEL VÍDEO (objetos y siluetas, con el nombre en inglés sacado de la descripción: «The small plane») o ROPA DE GUS (con su imagen maestra adjunta, como siempre).
  - No se exportan ni salen en la lista de montaje.
- **Límite de imágenes por petición** (modelo 2.1): hasta 4 de personajes (la imagen maestra, la hoja de vistas, las ropas de Gus y las siluetas del episodio), 10 de objetos y lugares, y 14 en total. Si una escena pasa de 4 personajes, el programa quita la hoja de vistas y lo avisa; si aún pasa, avisa. En el ep. 1 v3 ninguna escena pasa: el máximo es 6 imágenes (E01-011, E01-182…), y con 4 de personajes, E01-023.
- **Guion plano a plano** (opcional, desde la v0.5.1): `guion-epNN.csv` en la carpeta del episodio (`plano,id,tipo,imagen,audio,seg`; formato en la Guía de guiones). Lo crea el chat de Guiones (el del ep. 1, `claude/guion-ep01.csv`, con 306 planos, lo sacó este chat del documento del guion v3 el 23/10/2026). Se sube con «Añadir episodio» (si el nombre empieza por `guion`, va al episodio que ya existe) y no se confunde con el CSV de escenas. Si sus ilustraciones no cuadran con el CSV de escenas, avisa. Nunca va al prompt.
- **Escena que es corrección de otra:** si `escena_en` nombra otro id (en el ep. 1, E01-061 dice «same shot as E01-060»), se genera como edición de la imagen **aprobada** de ese id. Se encarga sola cuando el creador aprueba esa escena, porque ya aprobó generar el episodio.
- Al leer el CSV, el programa avisa de ids repetidos, modos desconocidos, colores mal escritos y `repetir:` que apuntan a un id que no existe. Acepta CSV guardados por Excel en español (con «;»).
- `episodios\biblioteca\biblioteca.csv` (sin el salón ni Fernando sano desde el 22/10/2026, porque ya son referencias) usa el mismo formato con dos modos que solo valen ahí: `hoja_expresiones` y `hoja_fernando` (prompts fijos de la Guía visual).
- Si cambia el formato, se cambia a la vez aquí y en la Guía de guiones.

## Qué hace (v0.5.0): páginas de la web

| Página | Qué hace |
|---|---|
| **Episodios** | Lista los episodios con su estado (sin empezar, generando, revisión x/y, listo, exportado) y el botón «Añadir episodio» |
| Episodio · **1 Prompts y coste** | Prompts de todas las escenas, bloques, imágenes adjuntas, avisos y coste. «Aprobar y generar» con confirmación |
| Episodio · **2 Revisión** | Rejilla con el estado de cada escena y filtros (por aprobar, todas, aprobadas, con error). Si el episodio tiene guion, «Todo el guion» enseña los 306 planos en orden: las ilustraciones con su imagen y las fotos, motion y artículos con un hueco que dice qué son; cada plano lleva la frase que suena, y al abrir una imagen se ve su frase con la de antes y la de después. Al abrir una: Aprobar (tecla A, salta a la siguiente pendiente), Corregir (con las correcciones habituales de la Guía), Regenerar (con indicación extra), historial de versiones, «Usar como referencia de estilo», «Usar como referencia de Fernando», «Quitar el fondo» y los datos de la imagen (prompt, instrucción, referencias, modelo) |
| Episodio · 2 Revisión · **Storyboard** (desde la v0.6.0) | Pedido por el creador el 26/10/2026, con una captura de otra herramienta como referencia (en nuestro estilo). Una escena cada vez, en orden: primero los elementos del episodio y después la historia; **sin los entornos**, que el creador aprueba en la cuadrícula. La imagen en grande (o, si aún no existe, qué le falta: «se hace cuando apruebes el elemento E01-O03», con botón para ir a él), su frase del guion debajo y la descripción. Botones: Aprobar (salta a la siguiente por revisar), Editar, Regenerar, Editar el prompt, Subir imagen y Abrir en grande. Teclas ← → y A. Abajo, una tira con todas las escenas (verde = aprobada, ámbar = en la redo list) |
| Episodio · 2 Revisión · **Redo list** (desde la v0.6.0) | Las escenas que se han editado, regenerado, regenerado con el prompt cambiado o sustituido por una subida, desde el storyboard o desde cualquier visor, y que aún no están aprobadas (la primera imagen de una escena no cuenta). Cada una con su frase, qué se le hizo y Aprobar, Editar, Regenerar y Editar el prompt. Al aprobarla sale de la lista. Se guarda en `estado.json` (`redo` en la escena) |
| Episodio · **3 Exportar** | Bloqueado hasta que todo esté aprobado. Luego copia las imágenes y abre la carpeta |
| **Laboratorio** | Pruebas sueltas fuera de los episodios **con las reglas del canal** (para el entrenamiento): tipo de imagen, color de la paleta, descripción, indicación extra y resolución; enseña el prompt en directo antes de generar. Desde la v0.5.0, **«Probar una fila de un episodio»**: carga una fila del CSV y adjunta su entorno y sus elementos como en el episodio (la imagen aprobada o, si no, la última prueba de esa fila en el Laboratorio). La prueba de un entorno o un elemento tiene **«Aprobar para el episodio»**: pasa a ser su imagen aprobada en el episodio sin volver a generarla, y las escenas que la esperan se encargan solas si ya se aprobó generar el episodio. Las escenas no pasan (se generan en el episodio, a su resolución) |
| **Estudio** | Crear o editar imágenes **sin las reglas del canal**, como en Higgsfield (ver «Estudio») |
| **Estilo** | Los bloques de prompt en uso y su fecha, las imágenes de referencia que se adjuntan, los **elementos fijos** (con «Crear en el Estudio», que deja el prompt preparado con la imagen maestra adjunta) y un comprobador contra `03-guia-visual.md`. Se actualiza sola (mira cada 3 segundos si han cambiado las referencias o los bloques) |
| **Ajustes** | Clave de la API con «Comprobar la clave» (gratis) y «Generar una imagen de prueba» (1K); modelo, resolución, imágenes a la vez, razonamiento y si se adjunta la hoja de vistas |

Comportamiento:

- **Precios en euros (desde la 0.4.5):**
  - Google publica los precios en dólares. El programa los guarda así (`coste_estimado_usd` en cada `.json`) y la web los enseña en la moneda de Ajustes: euros por defecto, o dólares.
  - Para los euros usa el cambio de referencia diario del Banco Central Europeo (`https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml`, gratis y sin clave). Lo consulta al arrancar y una vez al día, en segundo plano, y lo guarda en `cambio.json`. Si no hay conexión, usa el último guardado.
  - Valor de partida: 1 € = 1,1205 US$ (BCE, 22/10/2026).
  - Es una estimación: lo que cobra Google puede variar un poco según su propio cambio.
- **Generación en segundo plano:** se puede seguir revisando y aprobando mientras genera. Barra de progreso con tiempo restante y botón «Parar» (termina lo que está en marcha). Si se corta, al volver a pulsar «Generar» solo hace lo que falta.
- **Errores:** reintenta con esperas crecientes ante 429, fallos del servidor y cortes de red. Para enseguida, con un mensaje claro, si el proyecto está en el nivel gratuito (429 con «limit: 0» o «Free Tier»), si la clave no vale (401/403), si el modelo no existe (404) o tras 5 fallos seguidos. Cada escena fallida tiene «Reintentar». Los fallos quedan en `episodios\epNN\errores.log` (los del Laboratorio, en `pruebas\errores.log`).
- **Imagen maestra como solo estilo:** en escenas sin Gus (siluetas, objetos, fondos, entornos), si no hay escenas en `refs\estilo`, se adjunta la imagen maestra solo por el estilo, con el bloque SOLO ESTILO para que no dibuje a Gus.
- **Hoja de estados de Fernando** (biblioteca y Laboratorio): adjunta la referencia de Fernando y usa el prompt de cuatro estados. Antes adjuntaba la imagen maestra de Gus y pedía tres.
- **Errores:** los del Estudio van a `estudio\errores.log`. Hasta la 0.4.1 iban a `episodios\estudio\`, que aparecía como un episodio falso en la lista. Al arrancar, la 0.4.2 los mueve y borra esa carpeta.
- **Aviso de prompt pegado:** si la descripción de una escena (o del Laboratorio) trae texto de los bloques, avisa: «escribe solo lo que pasa en la escena». Pasa, por ejemplo, al pegar un prompt entero copiado de otra imagen. Lo motivó una prueba del 21/10/2026 a las 22:22, en la que se pegó el prompt completo de la primera imagen y se envió duplicado, con la sombra antigua incluida.
- **Aviso de prompt cambiado:** si el CSV o los bloques cambian después de generar una imagen, la escena lo marca («prompt cambiado») para regenerarla si se quiere.
- **Referencias adjuntas:** con Gus, la imagen maestra y la hoja de vistas (las dos actuales tienen marca de agua de Higgsfield; la hoja se puede desactivar en Ajustes). Con Fernando, `refs\fernando.png` cuando exista. Sin Gus (objetos, fondos, escenas solo con siluetas), hasta 2 imágenes de `refs\estilo`; si no hay ninguna, la imagen maestra.
- **Elementos fijos:** se definen en `bloques-prompt.toml` (`[[elemento]]`: id, nombre, tipo `objeto` o `entorno`, palabras, frase y prompt para crearlo). Hoy son `mochila` («backpack»), `salon` («living room») y `movil` («phone», «smartphone»).
  - La imagen vive en `refs\elementos\<id>.png` o `.jpg`. Se guarda desde el Estudio con «Guardar como referencia → <elemento>», y la anterior pasa a `refs\anteriores\`.
  - Cuando existe, se adjunta en las escenas que usan sus palabras. Los objetos se adjuntan en escenas, primeros planos y objetos, y añaden su frase. Los entornos se adjuntan en escenas y fondos, por la palabra o por la columna `entorno`, y añaden el bloque ENTORNO.
  - Si aún no hay imagen, la escena sale con un aviso y sin la frase.
- **Cambiar una referencia:** sustituir el archivo en `refs\` con el mismo nombre (`gus-master`, `gus-turnaround`, `fernando`), en JPG o en PNG, o usar «Guardar como referencia» en el Estudio. Se lee en cada petición, así que la siguiente imagen ya usa la nueva, sin reiniciar, y la página Estilo la enseña sola.
- **Formato real de las imágenes:** el programa mira los primeros bytes de cada imagen para saber si es PNG, JPEG o WEBP, sin fiarse de la extensión. Las referencias que el creador puso el 21/10/2026 son PNG con nombre `.jpg` y se envían como PNG.
- **Salida de cada imagen:** `episodios\ep01\imagenes\E01-006_v1.jpg` y su `.json` con prompt, bloques, referencias, modelo, formato, fecha, coste estimado, ID de la interacción y texto del modelo. Nombres: `_v2` = regenerada, `_v1_c1` = corrección. `estado.json` guarda qué versión está en uso y cuál está aprobada.
- **Exportación:** `episodios\ep01\exportadas\` (sin los entornos) con una imagen por plano con su id (`E01-006.jpg`), copias de los `repetir:`, placas de color de `solo_texto` (PNG), copias sin fondo si se hicieron (`E01-006_sinfondo.png`) y `lista-montaje.csv` (para Excel, separado por «;») con orden, id, sección, modo, segundos, archivo y lo que se rotula en edición.
- **Seguridad:** la web solo acepta órdenes de sí misma (cabecera propia `X-21DaysIn` y dirección local); otra página abierta en el navegador no puede lanzar generaciones ni cambiar la clave. En Windows el puerto es exclusivo, para que no puedan quedar dos copias del programa a la vez.

**Lo gastado (v0.5.3):** arriba a la derecha de todas las páginas, «Gastado: X € · hoy Y €». Se actualiza solo cada pocos segundos y, al pulsarlo, se desglosa por episodio, Laboratorio, Estudio y mes, con la media por imagen. Se calcula con los tokens que devuelve Google en cada imagen (`uso` del `.json`) y la tarifa por millón de tokens de `precios.py`, consultada el 26/10/2026: entrada 1,50 US$, texto y razonamiento 7,50 US$, imagen 30 US$. No cuenta las peticiones fallidas ni dos veces las imágenes que pasan del Laboratorio a un episodio. La factura de verdad está en AI Studio, en dólares y con retraso. **Coste real por imagen:** unos 0,056 US$ a 1K (≈ 1,7 veces el precio de la imagen sola, por las referencias y el razonamiento). Por eso, cuando ya hay 3 o más imágenes de un tamaño, el coste del episodio se calcula con esa media real. **Previsión corregida del episodio 1 a 2K:** unos 14–15 US$, no 10.

**Comprobación con la factura (26/10/2026):** 262 imágenes guardadas (196 del episodio 1 a 2K, 58 del Laboratorio y 8 del Estudio; ninguna repetida) suman 16,67 US$ de tarifa. El programa lo pasaba a 14,89 € con el cambio del BCE, pero Google había descontado 16,98 € del saldo prepago (20 € − 3,02 €). Con saldo en euros, Google descuenta casi la misma cifra que la tarifa en dólares, más un 2 % que el programa no ve. **Desde la v0.5.4**, en Ajustes → «Ajustar lo gastado con tu saldo de Google» el creador escribe lo gastado según AI Studio. El programa guarda la proporción en `ajuste-gasto.json` (fuera de git) y la usa en todos los precios, también en la previsión de cada episodio. Se reajusta cuando se separen. A 2K, cada imagen del episodio sale a unos 0,068 US$ de tarifa, unos 0,07 € en la factura.

Coste previsto antes de la v0.5.3 (solo imágenes de salida, a 2K): episodio 1 v3, 201 imágenes ≈ 10,13 US$ (unos 9,04 € a 1,1205 US$/€); las que se aprueben desde el Laboratorio a 1K cuestan 0,034 US$ en vez de 0,050; biblioteca, 10 piezas ≈ 0,50 US$ (0,45 €). Cada corrección o regeneración, 0,05 US$ (0,045 €). La entrada (referencias) y el razonamiento suman algo más: en la primera imagen real, 2.568 tokens de entrada (2.240 de las dos referencias) y 1.566 de salida. Las peticiones rechazadas (por ejemplo, los 429 del nivel gratuito) no se cobran.

## Estudio (desde la v0.3.0)

Pedido por el creador el 21/10/2026: «crear imágenes como si fuese en Higgsfield», para hacer él imágenes sueltas o subir una imagen y editarla (por ejemplo, para el subrayado).

- **Dos modos:** «Crear» (prompt y, si se quiere, imágenes de referencia) y «Editar una imagen» (la primera imagen adjunta es la que se edita; delante del prompt va `Edit the first attached image.`).
- **El prompt se envía tal cual**, sin los bloques de la Guía visual. Opciones: «Mantener todo lo demás igual» (añade `Keep everything else exactly the same.` al editar) y «Añadir el estilo del canal» (añade el bloque STYLE). La web enseña el texto exacto que se enviará y el coste antes de generar.
- **Imágenes adjuntas:** hasta 14. Se suben con el botón, arrastrándolas o pegándolas con Ctrl+V (hasta 25 MB; GIF, BMP o TIFF se pasan a PNG), o se eligen del programa (imagen maestra, hoja de vistas, Fernando, referencias de estilo) y de las subidas recientes. Se pueden quitar y cambiar de orden.
- **Formato:** los 10 de la API (de 1:1 a 21:9) y, al editar, «Igual que la imagen» (no se envía `aspect_ratio`). Resolución 1K, 2K o 4K.
- **En cada resultado:** «Seguir editando» (el siguiente cambio se hace sobre esa imagen, en la misma conversación de Gemini; si ya no existe, adjuntando la imagen), «Usar como entrada», «Descargar» y «Guardar como referencia» del programa (imagen maestra, hoja de vistas, Fernando o estilo). Al guardar una referencia, la anterior no se borra: se mueve a `refs\anteriores\` con la fecha en el nombre.
- **Dónde se guarda:** `estudio\S-20261021-213000_v1.jpg` y su `.json` (prompt, texto enviado, adjuntos, formato, modelo, ID de la interacción, segundos); lo que se sube, en `estudio\entradas\`.
- **Ojo con el texto real:** en recortes de artículos o capturas, Gemini puede cambiar letras al redibujar. Para subrayar texto que tiene que quedar exacto, es más fiable hacerlo en el editor de vídeo.

## Cómo se aplica el entrenamiento

- Los bloques de prompt no están en el código: viven en `bloques-prompt.toml` (en la carpeta del programa), que es una **copia exacta** de la sección «Prompt base para imágenes» de la Guía visual. También incluye las plantillas por modo, qué fondo usa cada modo, las palabras que activan cada bloque, la plantilla de la indicación extra, las correcciones habituales y la paleta del Laboratorio.
- Cuando el creador diga cómo quiere las imágenes: el chat propone el cambio, el creador lo aprueba, el chat actualiza la Guía visual y escribe el nuevo `bloques-prompt.toml` en el ordenador del creador. El programa lo vuelve a leer al momento, sin reiniciar. La página Estilo enseña la fecha de la Guía que se está usando.
- Primer cambio aplicado (21/10/2026): **sin sombra bajo los pies**. En STYLE, «No shadows at all, not even under the feet.» sustituye a «A few grey scribbles under the feet as a shadow.». La fecha de los bloques es «21/10/2026 (sin sombra)».
- Segundo cambio aplicado (21/10/2026), tras la primera imagen real: **escala de Gus y objetos del fondo a color**. En el plano general Gus ocupa más o menos el 40 % de la altura, nunca más de la mitad, y está a escala con lo que le rodea: unos 80 cm, y a una persona adulta le llega a la mitad o un poco menos. Los objetos del fondo llevan su propio color plano. Cambian la plantilla `escena`, el bloque GUS y el bloque BACKGROUND, y hay un bloque nuevo, GUS en escena. Fecha de los bloques: «21/10/2026 (escala de Gus y objetos de color)». Pendiente de probar en el Laboratorio.
- Tercer cambio (22/10/2026): **elementos fijos y entornos**. Bloque ENTORNO, plantilla `entorno`, frases de la mochila (roja) y del móvil, y prompts para crear la mochila, el salón (sofá mostaza), el móvil, Fernando y su hoja de estados. Fecha de los bloques: «22/10/2026 (elementos fijos y entornos)».
- Cuarto cambio (22/10/2026): **escala real con plano más cerrado**. Lo eligió el creador tras la prueba de Gus sonriendo en el salón, en la que Gus ocupaba la mitad de la altura pero medía como la puerta.
  - Gus ocupa más o menos la mitad de la altura a su tamaño real, y para eso se acerca la cámara.
  - Cambian la plantilla `escena` («medium-wide shot that shows the characters and the place around them»), el bloque GUS en escena y el bloque ENTORNO («never change the size of the furniture compared with the characters»).
  - Fecha de los bloques: «22/10/2026 (escala real con plano más cerrado)». Pendiente de probar con la misma prueba del salón.
- Nota: las pruebas del 22/10/2026 entre las 00:48 y las 00:50 (Gus sonriendo y las tres escenas del ep. 1) se hicieron todavía con los bloques «salón con sofá naranja». La escala real y la frase de la imagen maestra no llegaron bien al ordenador hasta las 00:55 (ver «Dónde vive el código»), así que siguen sin probar.
- Quinto cambio (22/10/2026): **la imagen maestra manda**. Al sonreír, los ojos y la forma de Gus cambiaban algo. El bloque GUS dice ahora que la imagen maestra es la referencia principal de su cara y su cuerpo, y que la hoja de vistas solo enseña otros ángulos. Fecha de los bloques: «22/10/2026 (la imagen maestra manda)».
- Sexto cambio (22/10/2026): **revisión de los prompts**, aprobada por el creador.
  - SOLO ESTILO: cuando no sale Gus y su imagen va solo por el estilo, se le dice que no lo dibuje.
  - Primer plano «close-up, centered», con GUS en primer plano («from the chest up») solo si sale Gus.
  - Objeto: «the object or objects».
  - FERNANDO con su referencia y unos 35 cm.
  - HUMANS: adultos de 1,7 m.
  - BACKGROUND sin «lots of empty space»; con un entorno adjunto, BACKGROUND con entorno, que solo da el color.
  - El salón también se activa con «at home».
  - BACKGROUND sin objetos aprobado.
  - Fecha de los bloques: «22/10/2026 (revisión de los prompts)».
- Séptimo cambio (22/10/2026): **sin Gus de más y Fernando a escala**. En las pruebas, Gus aparecía en las escenas sin él, porque la plantilla pedía usar su imagen adjunta como «exact reference for character».
  - Las escenas sin Gus usan ahora la plantilla `escena_solo_estilo`, que dice «There is no capybara in this image.».
  - Con Gus y Fernando juntos se añade el bloque GUS y FERNANDO: Fernando mide menos de la mitad que Gus.
  - Fecha de los bloques: «22/10/2026 (sin Gus de más y Fernando a escala)».
  - Si Gus sigue apareciendo, el siguiente paso es usar en esas escenas referencias de estilo sin Gus (`refs\estilo`).
- Octavo cambio (22/10/2026): **objetos en su sitio**, a petición del creador. El modo `objeto` dibuja los objetos en el sitio donde están, con BACKGROUND (2–3 formas que sitúan) en vez de color plano. Además puede llevar entorno. El color plano sin nada queda para los primeros planos, también los de objetos vistos de cerca. Fecha de los bloques: «22/10/2026 (objetos en su sitio)».
- Noveno cambio (22/10/2026): **elementos de cada vídeo**, con la v3 del guion del ep. 1, aprobado por el creador.
  - Plantillas `elemento` y `elemento_solo_estilo` (1:1, sobre crema, con BACKGROUND sin objetos), partiendo del prompt de la mochila.
  - Frases ELEMENTO DEL VÍDEO (`elemento_video`, con `{nombre}`) y ROPA DE GUS (`ropa_gus`).
  - En objeto, fondo y entorno no se añaden GUS ni HUMANS.
  - Fecha de los bloques: «22/10/2026 (elementos de cada vídeo)».
- Décimo cambio (22/10/2026): **Fernando frondoso a su tamaño**, a petición del creador. En la hoja de estados de Fernando, el estado 4 pasa de «huge and bushy» a «bushy, with twice as many fronds, in the same pot and at the same size, about 35 cm tall», porque con «huge» Gemini lo dibujaba más grande que Gus. El CSV del ep. 1 ya escribe «bushy, with twice as many fronds». Fecha de los bloques: «22/10/2026 (Fernando frondoso a su tamaño)».
- Undécimo cambio (22/10/2026, 19:09): **Gus más pequeño en el plano general**, a petición del creador. En la prueba de E01-004, sin muebles alrededor, Gus ocupaba casi toda la altura: «frame the shot closer instead of making him bigger» hacía que Gemini acercara la cámara hasta llenar la pantalla. El bloque GUS en escena dice ahora que es un plano medio-general, que Gus entero ocupa más o menos el 40 % de la altura y nunca más de la mitad, con aire por encima de la cabeza y por debajo de los pies (a las 19:09 era «la mitad y nunca más del 60 %»; el creador lo pidió un poco más pequeño a las 19:11). Los primeros planos no cambian. Fecha de los bloques: «22/10/2026 (Gus más pequeño en el plano general)».
- 22/10/2026, 19:30: se quitaron del visor del Laboratorio los botones «Copiar al formulario», «Usar como referencia de estilo», «Usar como referencia de Fernando» y «Quitar el fondo», que el creador no usa (en los episodios siguen dentro de «Más opciones»). A las 19:32 el visor del Laboratorio y el del Estudio pasaron a medir lo que mide la imagen, sin bandas oscuras arriba y abajo; los datos de la derecha bajan con su propia barra.
- **Bloques que solo van en un modo:** un bloque llamado `<personaje>_<modo>` en `bloques-prompt.toml` (por ejemplo `gus_escena`) solo se añade en ese modo y cuando sale ese personaje, justo detrás de su bloque. Así el encuadre del plano general no afecta a los primeros planos. En la Guía visual y en la web se llama «GUS en escena».
- Para probar un cambio sin gastar en un episodio entero, se usa el Laboratorio (a 1K, 0,03 US$ por prueba).
- Comprobación: página Estilo → «Comprobar con la Guía visual», o `imagenes.py comprobar-guia 03-guia-visual.md`.

## API de Gemini (comprobada el 21 de octubre de 2026)

Fuentes: [Generación de imágenes](https://ai.google.dev/gemini-api/docs/image-generation), [Interactions API](https://ai.google.dev/gemini-api/docs/interactions), [Precios](https://ai.google.dev/gemini-api/docs/pricing), [Facturación](https://ai.google.dev/gemini-api/docs/billing). Todo lo que depende de la forma de la API está en `programa\gemini.py` y en los ajustes.

- **Conexión directa, sin el SDK de Google.** En el ordenador del creador, el Control inteligente de aplicaciones de Windows bloquea `pydantic_core`, un componente compilado que necesita el SDK `google-genai`. Por eso el programa habla con la API por HTTPS con la biblioteca estándar de Python y envía lo mismo que el SDK 2.32.0 y que los ejemplos REST de la documentación: `POST https://generativelanguage.googleapis.com/v1beta/interactions`, cabecera `x-goog-api-key`, cuerpo JSON `{model, input, response_format}` (más `generation_config` y `previous_interaction_id` cuando hacen falta). Interactions API: disponible de forma general desde junio de 2026. Funciona con llamadas reales desde el 21/10/2026.
- **Comprobación gratuita de la clave y el modelo:** `GET /v1beta/models/<modelo>`. Responde bien también en el nivel gratuito.
- **Modelo:** `gemini-nano-banana-2.1` (recomendado por Google para proyectos nuevos). Alternativas: `gemini-3-pro-image` (escenas complejas, hasta 3 referencias de estilo) y `gemini-3.1-flash-lite-image` (más barato, solo 1K, no pensado para varias referencias ni ediciones de varios turnos). `gemini-3.1-flash-image` es la generación anterior y `gemini-2.5-flash-image` está obsoleto.
- **`response_format`:** `{"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "16:9", "image_size": "2K"}`. `"type": "image"` es obligatorio; el tamaño va con K mayúscula y por defecto es 1K. El 21/10/2026 la API rechazó `image/png` (400) en el ordenador del creador; JPEG es el formato de los ejemplos oficiales. Si se rechaza el formato pedido, el programa repite sin `mime_type`. Formatos de imagen admitidos: 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9 y 21:9.
- **Imágenes de entrada:** `{"type": "image", "data": <base64>, "mime_type": …}` dentro de la lista `input`, junto al bloque `{"type": "text", "text": …}`. El `mime_type` sale del contenido del archivo (PNG, JPEG o WEBP), no de la extensión. En las correcciones de la misma conversación, `input` es solo el texto de la instrucción.
- **Resultado:** la imagen en base64 está en un bloque `{"type": "image", "data", "mime_type"}` dentro de los pasos `model_output` de `steps` (el programa toma la última; también acepta `outputs`, de la versión beta).
- **Correcciones:** `previous_interaction_id`. Las interacciones se guardan en el servidor 55 días en el nivel de pago (1 día en el gratuito); si ya no existe, el programa edita adjuntando la imagen.
- **Referencias:** hasta 14 imágenes por petición; en el 2.1, hasta 10 de objetos y hasta 4 de personajes.
- **Batch API:** todavía **no está disponible en la Interactions API** (solo con `generate_content`). Cuesta la mitad. Pendiente para una versión futura.
- **Precios (nivel de pago estándar; en el gratuito la cuota de imágenes es 0):** `gemini-nano-banana-2.1` a 0,0336 US$ (1K), 0,0504 US$ (2K) y 0,113 US$ (4K) por imagen; entrada 1,50 US$ por millón de tokens; texto y razonamiento 7,50 US$ por millón. En Batch, la mitad.
- Todas las imágenes llevan SynthID (invisible). La clave va en `.env` (variable `GEMINI_API_KEY`), nunca en el código; `.env` está en `.gitignore`.

## Estructura de carpetas

```
programa-imagenes\
  imagenes.bat           doble clic: instala si hace falta y abre la web
  instalar.bat           reinstala o actualiza lo necesario
  diagnostico.bat        comprueba el programa y la clave (gratis) → diagnostico.txt
  imagenes.py            arranca la web (y la orden comprobar-guia)
  bloques-prompt.toml    bloques de la Guía visual
  config.toml            ajustes (se cambian desde la web)
  .env                   clave (no se comparte)
  LEEME.md               instrucciones para el creador
  refs\                  gus-master, gus-turnaround, fernando (cuando exista), en JPG o PNG;
                         estilo\ (referencias de estilo), elementos\ (mochila, salón, móvil),
                         anteriores\ (referencias sustituidas)
  episodios\
    ep01\                escenas-ep01.csv, imagenes\, estado.json, exportadas\, errores.log
    biblioteca\          biblioteca.csv (+ lo mismo que un episodio)
  pruebas\               imágenes del Laboratorio
  estudio\               imágenes del Estudio; entradas\ = imágenes subidas
  programa\              código: galeria.py (web), estudio.py, generar.py, trabajos.py, episodios.py, prompts.py, gemini.py, exportar.py…
  tests\                 pruebas sin gastar: .venv\Scripts\python -m unittest discover -s tests
```

## Pendiente

- [ ] **El creador:** subir a los archivos del proyecto la imagen maestra y la hoja de vistas que hay ahora en `refs\`. Las hizo en el Estudio el 21/10/2026: sin sombra y sin marca de agua.
- [x] Fernando (`refs\fernando.jpg`), su hoja de estados, la mochila y el móvil (`refs\elementos\`), hechos en el Estudio el 22/10/2026.
- [ ] **El creador:** el salón. Lo quiere como en la prueba `pruebas\P-20261021-222741_v1.jpg`, que está copiada en `estudio\entradas\`. Hay que quitarle a Gus en el Estudio («Editar una imagen») y guardarlo como «Salón de Gus».
- [x] Salón guardado como elemento fijo (22/10/2026, `refs\elementos\salon.jpg`). La ventana salió azul oscuro al quitar a Gus: el creador puede aclararla en el Estudio.
- [ ] Probar la «escala real con plano más cerrado» con la misma prueba del salón (Gus sonriendo). La prueba del 22/10/2026 a las 00:43, con el 40 %, dio una sonrisa correcta y el salón bien copiado, pero Gus medía como la puerta.
- [x] 22/10/2026, tres escenas reales del ep. 1 en el Laboratorio (E01-049 lámpara y Fernando, E01-063 Midwinter, E01-031 té hirviendo), con los bloques anteriores. Al creador le parecen perfectas. Fernando sale igual que su referencia, la luz es un triángulo plano, las siluetas no tienen cara y la banda no tiene letras. Detalles:
  - En Midwinter, Gus mide casi como la silueta adulta (debería llegarle a la mitad).
  - En el té salieron pinos y una cabaña de madera, que no existen en Concordia. En un episodio real lo evita el entorno «exterior de la estación», o nombrar el sitio en `escena_en`.
- [x] Revisión de los prompts probada el 22/10/2026 entre las 15:08 y las 15:10, todas con el tipo «Escena». Midwinter, generadores, Fernando solo y Gus en el sofá salieron bien. Fallos, corregidos en la 0.4.3: Gus aparecía en escenas sin él y Fernando salía muy grande junto a Gus.
- [x] 0.4.3 comprobada el 22/10/2026 entre las 15:19 y las 15:20: escenas sin Gus correctas, objetos bien, mochila bien y Fernando solo bien. Fernando abrazado por Gus aún sale algo grande.
- [ ] Probar el modo primer plano (Fernando se probó como objeto).
- [x] 22/10/2026: CSV v3 del ep. 1 corregido por este chat a petición del creador (ojeras de los días 12–15, estados de Fernando con sus palabras fijas, la bata en E01-010, la mochila en la pista y «telephone» para el fijo de casa) y copiado a `episodios\ep01\`.
- [x] 22/10/2026, 19:04: CSV del ep. 1 actualizado por el creador (Fernando ya no es «huge», plano cerrado en E01-184 y horizonte sin montañas en los exteriores) copiado otra vez a `episodios\ep01\`. Se le volvieron a poner tres correcciones que se habían perdido: las ojeras de E01-114 y E01-115, y «wilting with one new green frond» en E01-127.
- [ ] Ep. 1 v3, antes del lote: en el Laboratorio, con «Probar una fila de un episodio», generar a 1K los elementos y entornos que necesitan las tres escenas de prueba (E01-O02, E01-O03, E01-O09, E01-L02, E01-L03 y E01-L06; E01-O01 para la chocolatina), aprobarlos para el episodio y probar E01-047, E01-011 y E01-145. Aprobar ahí los colores propuestos (parka `#E3B23C`, bañador `#3FB8AF`, chocolatina `#E8B923`, avioneta blanca y roja) y pasarlos a la paleta de la Guía visual.
- [ ] Estados de Fernando por separado (mustio, casi muerto y frondoso), con el estado elegido por las palabras de la escena. Propuesto el 22/10/2026, falta que el creador lo confirme.
- [ ] Sesiones de entrenamiento de prompts con el creador (Laboratorio) antes del primer episodio real.
- [ ] Aprobar el texto del bloque «BACKGROUND sin objetos» (la Guía lo nombra para `primer_plano` y `objeto` pero no da el texto). Propuesta que usa el programa: `The background is one flat solid color ({bg_hex}) with no objects or shapes, and lots of empty space.` Al aprobarlo, se añade a la Guía visual y se quita de `propuestas` en `bloques-prompt.toml`.
- [ ] Generar la biblioteca, aprobar los estados de Fernando y guardar el sano con «Usar como referencia de Fernando». Los fondos y recortables de `biblioteca.csv` son propuestas.
- [ ] Elegir 1–2 imágenes como referencia de estilo para objetos y fondos.
- [ ] Vigilar si la marca de agua de las referencias se cuela en las imágenes.
- [ ] Mejoras propuestas el 21/10/2026, sin decidir (el coste real ya está hecho en la v0.5.3; queda el tope de gasto): tanda de muestra antes del lote, tope de gasto, recortar la marca de agua de la hoja de vistas, fondo con el color exacto de la paleta, aprobadas como referencia automática y archivo de montaje para el editor (editor [POR DEFINIR]).
- [ ] Batch API cuando la Interactions API la admita.

- [ ] Copiar a `episodios\ep01\` los CSV del 28/10/2026 (con E01-190 y E01-191), cuando el creador lo diga. La versión del proyecto ha vuelto a perder tres correcciones del 22/10: hay que ponerlas al copiar y avisar al chat de Guiones.
  - E01-114 y E01-115: «with dark bags under his eyes».
  - E01-127: «Fernando, wilting with one new green frond, under the small desk lamp…».
- [ ] Sección de Miniaturas, pedida el 27/10/2026. Sin empezar: hay que preguntar al creador qué quiere.

## Historial de versiones

| Fecha | Versión | Cambio |
|---|---|---|
| 21/10/2026 | — | Ficha creada; programa por construir |
| 21/10/2026 | 0.1.0 | Primera versión en `Documentos\21 Days In\programa-imagenes`: órdenes en la terminal, 3 variantes por escena, galería para elegir y corregir, exportación, biblioteca y quitar fondos. API comprobada; aún sin llamada real |
| 21/10/2026 | 0.2.0 | Todo en la web (se abre con `imagenes.bat`). Una carpeta por episodio; prompts y coste con aprobación; una imagen por escena; aprobación obligatoria de cada imagen; corregir y regenerar con historial; exportar solo con todo aprobado; Laboratorio, Estilo y Ajustes (clave incluida). Bloques de prompt en `bloques-prompt.toml`. Al primer arranque ordena los CSV que dejó la 0.1. Desaparecen las órdenes de terminal y `abrir-galeria.bat` |
| 21/10/2026 | 0.2.1 | Conexión directa con la API, sin el SDK de Google (Windows bloqueaba `pydantic_core`); la única dependencia es Pillow. «Comprobar la clave» gratis en Ajustes y `diagnostico.bat`. La web solo acepta órdenes propias; puerto exclusivo en Windows; una versión nueva cierra sola la anterior si está abierta (desde la 0.2.1) |
| 21/10/2026 | 0.2.2 | Las imágenes se piden en JPEG (la API rechazó PNG). Si el proyecto está en el nivel gratuito (cuota 0), para enseguida y lo explica, en vez de reintentar durante minutos. «Comprobar la clave» recuerda que hace falta la facturación. Primera imagen real generada con esta versión |
| 21/10/2026 | 0.2.3 | Sin sombra bajo los pies: cambia el bloque STYLE (Guía visual del 21/10/2026). Las referencias de `refs\` valen en JPG o PNG con el mismo nombre, y la página Estilo ya no enseña una versión antigua guardada en el navegador |
| 21/10/2026 | 0.3.0 | Nueva página **Estudio**: crear o editar imágenes con libertad (subir, arrastrar o pegar imágenes, seguir editando un resultado, descargarlo o guardarlo como referencia; la referencia anterior pasa a `refs\anteriores\`). La página Estilo se actualiza sola cuando cambian las referencias o los bloques, y las miniaturas se rehacen al cambiar la imagen. El tipo de imagen se lee del contenido (PNG con nombre `.jpg` incluido) |
| 21/10/2026 | 0.3.1 | Bloques que solo van en un modo (`gus_escena`). Nuevos bloques de la Guía visual: Gus a escala (unos 80 cm) y sin llenar la pantalla en el plano general, y objetos del fondo rellenos de color |
| 22/10/2026 | 0.4.0 | **Elementos fijos** del canal (mochila, salón y móvil, en `refs\elementos\`) que se adjuntan solos cuando la escena los nombra, con «Crear en el Estudio» desde la página Estilo. **Entornos** de cada episodio: filas de modo `entorno` y columna opcional `entorno` en el CSV; se generan primero y sus escenas se encargan solas al aprobarlos. Al cambiar de página se cierran las ventanas abiertas |
| 22/10/2026 | 0.4.1 | Aviso cuando la descripción trae texto del prompt (por ejemplo, un prompt entero pegado). Prompt del salón según la prueba del Laboratorio que eligió el creador (sofá naranja, puerta, ventana y alfombra, sin planta) |
| 22/10/2026 | 0.4.2 | Revisión de los prompts: SOLO ESTILO, primer plano y objetos más flexibles, FERNANDO con su referencia, HUMANS con su tamaño, fondo solo con el color cuando hay entorno, «at home» para el salón y BACKGROUND sin objetos aprobado. Hoja de estados de Fernando con su referencia. Los errores del Estudio ya no crean un episodio falso. Biblioteca sin lo que ya existe |
| 22/10/2026 | 0.4.3 | Plantilla de escena para cuando no sale Gus (no lo dibuja aunque se adjunte su imagen por el estilo) y bloque GUS y FERNANDO (Fernando a escala junto a Gus) |
| 22/10/2026 | 0.4.4 | Los objetos salen en su sitio, con fondo, y pueden llevar entorno. Los primeros planos siguen sobre color plano |
| 22/10/2026 | 0.4.5 | Precios en euros con el cambio diario del BCE (moneda elegible en Ajustes). La página del episodio lee la cola antes que las imágenes, para no enseñar un momento «sin imagen» con la imagen ya hecha |
| 22/10/2026 | 0.5.0 | **Elementos de cada episodio** (guion v3 del ep. 1): columna opcional `elementos` (ids separados por `\|`) y modo `elemento` (objetos, ropas de Gus y personajes secundarios). Se generan primero en 1:1; cada escena espera a su entorno y a todos sus elementos, y se genera con sus imágenes aprobadas y su frase (con la imagen maestra si es ropa de Gus). Error si se cita un elemento que no existe; aviso si una escena pasa del límite de imágenes del modelo (quita la hoja de vistas si hace falta). No se exportan. En objeto, fondo y entorno ya no se mete a Gus por un «Gus's…». Laboratorio: «Probar una fila de un episodio» y «Aprobar para el episodio». Las pruebas automáticas llevan sus propios CSV de ejemplo (`tests\fixtures\`). Copiada al ordenador del creador el 22/10/2026 a las 18:21 y comprobada, junto con el CSV v3 corregido en `episodios\ep01\` |
| 23/10/2026 | 0.5.1 | **Guion plano a plano** en la revisión: con `guion-epNN.csv`, «Todo el guion» enseña la historia entera en orden (ilustraciones con su imagen; fotos, motion y artículos con un hueco), cada imagen lleva la frase que suena y el visor la enseña con la de antes y la de después. La lista de montaje lleva también la frase. En el Laboratorio y el Estudio el visor mide lo que mide la imagen y el prompt sale plegado |
| 24/10/2026 | 0.5.2 | El cambio del BCE se consulta de verdad una vez al día: el programa apunta el día de la consulta (el BCE no publica en fin de semana, y hasta ahora se volvía a consultar en cada refresco de la página, con una línea en la ventana negra cada vez). Sin conexión, lo vuelve a intentar al cabo de una hora. Los cortes del navegador (recargar o cerrar la pestaña mientras responde, WinError 10053) ya no escriben un error en la ventana negra |
| 26/10/2026 | 0.5.3 | Lo gastado en Gemini, en tiempo real, arriba a la derecha («Gastado · hoy»), con desglose por episodio, Laboratorio, Estudio y mes al pulsarlo. Se calcula con los tokens de cada imagen. El coste previsto de un episodio usa la media real por imagen cuando ya hay 3 o más del mismo tamaño |
| 26/10/2026 | 0.5.4 | Ajuste de lo gastado con el saldo de Google (en Ajustes): con la cifra de AI Studio el programa calcula la proporción y la aplica a todos los precios. Antes salía un 12 % por debajo (14,89 € frente a 16,98 €). La cabecera se refresca con un solo temporizador |
| 26/10/2026 | 0.5.5 | En el visor de Revisión, tercera pestaña «Editar el prompt»: el prompt completo de la versión que estás viendo, editable. Se genera una versión nueva con ese texto exacto y las mismas imágenes adjuntas; en una escena que sale de otra se edita la instrucción. Solo para esa versión: el CSV no cambia. Queda marcada como «Prompt editado» (`prompt_editado` en el .json) y no salta el aviso de «el prompt ha cambiado» |
| 26/10/2026 | 0.5.6 | En el visor de Revisión, «Subir una imagen para sustituirla» (o arrastrarla encima). Se guarda como versión nueva (`tipo: subida`), en uso y pendiente de aprobar; la anterior se queda en el historial. No pasa por Gemini ni cuenta como gasto. Avisa si la forma no es la de la escena. Si luego se corrige, se edita adjuntando la imagen |
| 26/10/2026 | 0.6.0 | **Storyboard** y **redo list** dentro de Revisión (ver «Qué hace»). La cuadrícula sigue igual, con dos botones nuevos para llegar a ellos. Lo que se edita, regenera o sustituye después de la primera imagen pasa a la redo list hasta que se aprueba |
| 27/10/2026 | 0.6.1 | **Modo oscuro**, pedido por el creador: carbón cálido con tinta crema y los mismos salvia, ámbar y naranja; los botones verdes llevan texto oscuro. Botón redondo en la cabecera: Automático (como el sistema) → Oscuro → Claro, recordado en el navegador. El modo claro no cambia. Todos los colores de la página pasan a variables del tema |
