# Programa de imágenes — 21 Days In

Aplicación web local (Python + API de Gemini) que genera, revisa y exporta las ilustraciones de los vídeos del creador. Desde la 0.7 se llama **Imágenes-Lucian** y no se centra solo en el canal de YouTube **21 Days In** (Gus, una capibara que no sabe decir que no, pasa 21 días en un lugar extremo, con Fernando, su helecho): **cada episodio lleva su estilo** (refs y bloques) en su carpeta, con su canal y su título. Las reglas de los bloques siguen siendo las de Gus, Fernando y las siluetas; para otros canales, el creador dirá cómo son sus prompts. La usa un solo creador, en Windows 11, desde el navegador. Versión actual: **0.16.8** (`programa/__init__.py`). Desde la 0.10 hace también **canales de ejercicios** (el primero, Blue Gains), gratis en local con ComfyUI. Desde la 0.11, cada ejercicio tiene un solo nombre (`catalogo-ejercicios.csv`): al añadir un episodio, lo que ya está en el banco de imágenes del canal se pone sin generar, y lo demás se genera con la ilustración de Simply Fitness del ejercicio.

## Cómo trabajar con el creador

- **Responde siempre en español**, claro y corto, sin jerga. Los textos de la web, también en español. Los **prompts para Gemini van en inglés**.
- Antes de un cambio grande, cuenta en 2–3 frases qué vas a hacer. Al acabar, di qué cambió, qué tiene que hacer él (F5 o reiniciar) y cómo lo has probado.
- Si te pega algo de la ventana negra o un error, **primero explica qué es**, y arréglalo solo si te lo pide.
- No muevas el ratón ni controles su ordenador sin preguntar.

## Reglas que no se rompen

1. **La clave de la API:** nunca leas, enseñes, copies ni subas `.env`. Tampoco `plantilla-clave.txt` con datos reales.
2. **ComfyUI (canales de ejercicios) es gratis, pero ocupa la tarjeta del creador:** no lances tandas largas sin avisar. **No gastes dinero:** no hagas llamadas reales a Gemini (generar, corregir, mandar un lote, Laboratorio, Estudio o «Generar una imagen de prueba») salvo que el creador lo pida en ese momento. Para probar, usa las pruebas automáticas (cliente falso) o `herramientas/demo_sin_gastar.py`. «Comprobar la clave» es gratis.
3. **Sus datos son trabajo real:** `episodios/*/imagenes`, `estado.json`, `exportadas/`, `episodios/*/refs`, `episodios/*/bloques-prompt.toml`, `episodios/*/laboratorio`, `episodios/*/episodio.json`, `episodios/*/lotes-google.json`, `episodios/.papelera/` (los episodios borrados desde la web), `refs/`, `pruebas/`, `estudio/`, `config.toml`, `ajuste-gasto.json`, `cambio.json` y, desde la 0.10, `episodios/*/juez/` (informes y veredictos del creador), `episodios/*/estilo-ejercicios.toml`, `estilos/`, `musculos.toml`, `juez-reglas.toml`, `ejercicios/` (Free Exercise DB guardada) y, desde la 0.10.2, `biblioteca-poses/` (las poses aprobadas de cada canal; desde la 0.10.3, también `biblioteca-poses/<canal>/manos/`, las manos de referencia) y, desde la 0.10.5, `coleccion/` (las colecciones de imágenes del canal: originales, `juez.jsonl`, `revision.json`, `ficha.csv` y `ordenadas/`) y, desde la 0.10.11, `referencias/` (ilustraciones de fuera, fuera de git) y, desde la 0.11, `catalogo-ejercicios.csv` (revisado a ojo: no lo rehagas sin preguntar; `referencias/simplyfitness/posiciones/` sí se rehace solo). No los borres, no los sobrescribas y no los «limpies» sin preguntar. Las versiones de las imágenes nunca se borran.
4. **Prompts:** el texto de `bloques-prompt.toml` (el de la raíz) es una copia exacta de la sección «Prompt base para imágenes» de `docs-proyecto/03-guia-visual.md`. Desde la 0.7 cada episodio usa su copia (`episodios/<ep>/bloques-prompt.toml`), que salió de esa: el ep. 1 y la biblioteca siguen con la del 22/10, sin plano de escala. Los episodios nuevos copian la de la raíz con la opción «21 Days In, con los últimos bloques de la Guía visual» (`ESTILO_BASE`). Antes de cambiar un prompt: enseña la propuesta y espera a que la apruebe. Al aplicarla:
   - cambia a la vez `bloques-prompt.toml`, `docs-proyecto/03-guia-visual.md` y `tests/fixtures/03-guia-visual-prompt-base.md`, que tiene que coincidir con la Guía;
   - pregúntale a qué episodios se aplica y cambia también su `bloques-prompt.toml`;
   - pon una fecha nueva en `fecha_guia`;
   - y dale de 3 a 5 pruebas para el Laboratorio, cada una con su tipo de imagen y su color de la paleta.
5. **Windows del creador:** el Control inteligente de aplicaciones bloquea `pydantic_core`, así que **nada de SDK de Google** (`google-genai`) ni de dependencias compiladas nuevas. Hoy la única dependencia es **Pillow**. La web va con `ThreadingHTTPServer` de la biblioteca estándar y la conexión con Gemini es HTTPS a mano (`programa/gemini.py`). Python 3.12 o posterior (él tiene el 3.15). Las rutas son de Windows: usa `pathlib`.
6. Antes de dar algo por terminado, **pasa las pruebas** (ver abajo) y añade pruebas para lo nuevo.

## Arrancar y probar

- Abrir el programa: doble clic en `imagenes.bat` (instala `.venv` la primera vez y abre http://127.0.0.1:8765). La ventana negra tiene que quedarse abierta.
- **Cambios en `galeria.html`:** basta con F5 en el navegador, porque la página se lee en cada petición.
- **Cambios en Python:** hay que cerrar la ventana negra y abrir otra vez `imagenes.bat`. Una versión nueva cierra sola la anterior.
- Pruebas (sin gastar; hoy son 289, las de reutilizar imágenes en `tests/test_reutilizar.py`, las del fondo y el rojo en `tests/test_fondo.py`, las de Qwen-Image-Edit en `tests/test_qwen.py`, las del flujo simple y de arreglar una zona en `tests/test_flujo_simple.py`, las de los canales de ejercicios en `tests/test_ejercicios.py`, `tests/test_pintar.py` y `tests/test_manos.py`, las del catálogo y el banco de imágenes en `tests/test_catalogo.py`, las del juez de píxeles en `tests/test_juez.py` (con las 6 imágenes de `tests/fixtures/juez/`), las de los lotes en `tests/test_lotes.py`, las del plano de escala en `tests/test_plano_escala.py`, las de borrar en `tests/test_borrar_episodio.py` y las de rapidez en `tests/test_rapidez.py`; `entorno()` de `test_programa.py` usa por defecto bloques sin plano de escala, como el ep. 1): `.venv\Scripts\python -m unittest discover -s tests -q`. `test_sdk.PruebaAPI.test_sin_conexion` falla en este ordenador desde antes de la 0.7 (la conexión tarda en fallar): no es de tus cambios.
- JavaScript: si hay Node, saca los `<script>` de `galeria.html` a un archivo y pásale `node --check`.
- Probar la web a mano sin gastar: `.venv\Scripts\python herramientas\demo_sin_gastar.py`. Trabaja sobre una copia de los datos en `%TEMP%`, usa el puerto 8799 y un Gemini falso, que también finge los lotes (terminan en unos 40 s). Con `--no-abrir` no abre el navegador del creador; en `.claude/launch.json` está como «demo-sin-gastar», para el navegador integrado. Para que el navegador lea el HTML nuevo, recarga de verdad (cambiar solo el `#` no recarga).
- Si algo falla al arrancar: `diagnostico.bat`, que escribe `diagnostico.txt`.

## Mapa del código

```
imagenes.py            arranque (web) y orden «comprobar-guia»
bloques-prompt.toml    bloques, plantillas por modo, palabras que activan cada bloque, elementos fijos,
                       correcciones habituales y paleta del Laboratorio (copia de la Guía visual de
                       21 Days In; cada episodio tiene la suya)
programa/
  galeria.py           servidor web: clase App (toda la lógica de las páginas) y rutas
                       (GET en do_GET: /api/ep/<n>, /api/ep/<n>/lab y /api/ep/<n>/estilo; POST en los
                       diccionarios rutas_post y acciones_ep, este último para /api/ep/<nombre>/<acción>,
                       también lab-prompt, lab-generar, copiar-estilo, datos…).
                       App.cfg_de(ep) = los ajustes con el estilo y el Laboratorio del episodio
                       (Config.para_episodio). Grupos de imágenes de un episodio: «refs:ep01»,
                       «estilo:ep01», «elementos:ep01» y «lab:ep01» (carpeta_de).
                       Seguridad: solo peticiones locales con la cabecera X-21DaysIn
  plantillas/galeria.html   TODA la interfaz: una sola página en JS sin librerías (ver «Interfaz»)
  generar.py           monta los prompts (montar; preparar_escena da la Peticion de una escena), genera,
                       corrige y sube escenas; plan() da el estado de cada fila para la web;
                       Laboratorio (contexto_lab, generar_prueba)
  por_lotes.py         «Por lotes, a mitad de precio»: Batch API con generateContent (no Interactions),
                       Files API para las referencias, lotes-google.json por episodio; enviar, comprobar,
                       recoger, cancelar y rescatar. App.vigilar_lotes lo mira cada 5 min
  prompts.py           lee bloques-prompt.toml (Bloques) y construye el texto del prompt
  escenas.py           lee el CSV de escenas (leer_escenas → Fila) y sus avisos
  guion.py             lee guion-epNN.csv (plano a plano, solo para leer la historia al revisar)
  episodios.py         carpeta de un episodio, estado.json (actual, aprobada, redo), esperas;
                       _con_planos_de_escala añade las filas E01-L03-E (modo plano_escala, no van en el CSV);
                       mover_a_papelera (borrar un episodio: App.borrar_episodio);
                       episodio.json (canal, título), copiar_estilo y migrar_estilo_por_episodio
                       (una sola vez, con la marca episodios/.estilo-por-episodio)
  trabajos.py          cola y hilos de generación en segundo plano (Gestor)
  gemini.py            HTTPS a la Interactions API, reintentos y errores (ErrorFatal, ErrorPeticion);
                       también la Files API y la Batch API (subir_archivo, crear_lote, leer_lote…)
  estudio.py           página Estudio (sin reglas del canal); leer_subida() valida imágenes subidas
  exportar.py          exportación para el montaje y lista-montaje.csv
  gasto.py, precios.py, moneda.py   lo gastado (tokens × tarifa), precios y euros (BCE + ajuste con saldo)
  pintar.py            pinta el músculo de rojo con los puntos del cuerpo (DWPose en ComfyUI) y mide los brazos (0.10.1)
  manos.py             pasada de manos (0.10.3): recorte de cada mano, la mano de la biblioteca alineada con el
                       antebrazo tal como está dibujado (eje_antebrazo, 0.10.4), collage (mancuerna y mano viejas
                       tapadas), y volver a pegar solo lo que cambia (pegar: igualar_tonos, registrar,
                       engrosar_lineas)
  canal_ejercicios.py  canales de ejercicios (0.10, ComfyUI, gratis): estilo-ejercicios.toml del episodio,
                       musculos.toml y juez-reglas.toml (raíz); prompts (pose; el rojo lo pinta pintar.py
                       con los puntos, o el modo antiguo «recolor only <zona>»), bucle generar → juez → elegir
                       → reescribir → mirar las manos de cerca (mirar_manos, 0.10.5: si ya están bien, no se
                       rehacen) → pasada de manos (generar_escena_ejercicio; semillas por tanda; mano de la
                       biblioteca por ejercicio, mano_de_biblioteca); «image 2» de la colección si no hay pose en
                       la biblioteca (referencia_de_coleccion, 0.10.6: «exacta», «suelta» o «parecida»); el material según
                       el ejercicio (aspecto_material, 0.10.7); sin pintar con pintar_musculo = false; candidatas una a una
                       con una_a_una = true (0.10.10, la primera con 100 o solo avisos de fondo se queda); ilustraciones
                       de fuera en referencias/<canal>/ (referencia_externa, 0.10.11); la fase de la colección por
                       el nombre original (posicion_del_nombre); miembros de más (visual.pregunta_miembros); una imagen concreta
                       de la colección por escena ("referencia" en los checks, referencia_elegida, 0.10.8);
                       corregir, usar una candidata, informe del juez (juez/<id>.json, informe.csv) y
                       veredictos del creador; plan_ejercicios() da las filas a la web como plan()
  comfy.py             cliente de ComfyUI con urllib (encolar, esperar, ver, subir) y los flujos: imagen
                       (FLUX.2 klein 4B + ReferenceLatent), puntos del cuerpo y las manos (DWPose), mano
                       (pasada de manos, 0.10.3) y juez (Qwen3-VL 4B con TextGenerateV2). CERROJO:
                       una escena entera cada vez
  (comfy.py, 0.13)      flujo_qwen y MODELOS_QWEN: Qwen-Image-Edit-2511 (plantilla oficial, acelerador de 8 pasos);
                       flujo_de(p) elige por p["motor"]; el estilo lo pide con modelo = "qwen" (estilos/blue-gains-qwen)
  reutilizar.py        0.15.0: el banco de aprobadas (biblioteca-poses/<canal>/aprobadas/: al aprobar, la imagen tal cual;
                       aprobada_igual) y el gesto de la colección para las escenas sin ejercicio (de_la_coleccion:
                       tal_cual, exacta o parecida, por la acción principal del texto; indice_coleccion de juez.jsonl)
  ejercicios.py        Free Exercise DB (dominio público): lista y fotos, guardadas en ejercicios/ (raíz)
  catalogo.py          catálogo de ejercicios (0.11): catalogo-ejercicios.csv (cargar, entrada, carpetas_de) y las
                       ilustraciones de Simply Fitness (separar en figuras, sin_rojo, posicion_sf → guardadas en
                       referencias/simplyfitness/posiciones/). En canal_ejercicios: el banco de imágenes al añadir un
                       episodio (imagenes_del_banco, poner_del_banco: versión de tipo «banco»; App.nuevo_episodio y la
                       acción «banco») y Simply Fitness como «image 2» (referencia_simplyfitness, modo «simplyfitness»).
                       0.12: el flujo simple (flujo = "simple" en el estilo: prompts_simples, referencia_de_coleccion
                       con solo_mismo, _ilustracion_vale; 4 de golpe, una ronda, sin manos) y arreglar_zona (un recuadro,
                       pegar_zona; acción «zona» de la web, refs/zonas/ del episodio)
  juez/                metadatos.py lee el flujo guardado en un PNG de ComfyUI (prompt, semilla, referencias);
                       pixeles.py, el juez de píxeles (solo Pillow, a 336 px de ancho): personaje, manchas y
                       proporción de rojo, posición, encuadre, línea de suelo → buena/regular/mala; calibrar()
                       saca el color del personaje de su referencia; visual.py, las preguntas cerradas al juez
                       visual (con el recuento de personajes y mancuernas, 0.10.5), leer su JSON y compararlo
                       con los checks; pregunta_mano/evaluar_mano, la mano recortada (dedos y pesas)
  config.py, archivos.py, fondo.py  ajustes, utilidades de archivos, quitar fondo.
                       archivos.foto()/con_foto: dentro de una petición de lectura, cada archivo se mira una
                       vez (usa existe(), leer_json() y versiones_de(), no ruta.exists(), en lo que pinta la web)
catalogo-ejercicios.csv  el nombre único de cada ejercicio (0.11): material, estático, carpetas de la colección y su
                       ilustración de Simply Fitness (vista, figuras y orden)
musculos.toml          zonas rojas por músculo y vista (forma y posición, en inglés), manchas, rojo_max y fuentes
juez-reglas.toml       frases para reescribir el prompt según el fallo (crecen con cada fallo nuevo)
estilos/<canal>/       estilo de cada canal de ejercicios (estilo-ejercicios.toml + refs/personaje-<vista>.png);
                       un episodio nuevo lo copia con «estilo:<canal>»
tests/                 test_programa.py (cliente falso ClienteFalso, entorno() con carpeta temporal);
                       test_ejercicios.py (ComfyFalso; las respuestas reales de Qwen3-VL a las 6 de fixtures/juez);
                       fixtures/ con CSV de ejemplo y la sección de prompts de la Guía
herramientas/demo_sin_gastar.py   web con Gemini falso
herramientas/comprobar_qwen.py   comprueba sin generar que un ComfyUI puede usar Qwen-Image-Edit, el juez y FLUX
herramientas/gpu_alquilada/bajar_modelos.py   se ejecuta EN la gráfica alquilada: baja los modelos (Qwen, juez, FLUX)
gpu-alquilada.bat      copia ese script por SSH, lo lanza y abre el túnel (http://127.0.0.1:8189); guía: GRAFICA-ALQUILADA.md
herramientas/catalogo_ejercicios.py   el catálogo para el chat de Guiones → docs-proyecto/07-catalogo-de-ejercicios.csv
herramientas/clasificar_coleccion.py, renombrar_coleccion.py   colección de imágenes del canal (coleccion/<nombre>/):
                       el juez visual clasifica cada imagen y se hacen copias con el nombre del ejercicio
docs-proyecto/         copias de los documentos del proyecto de claude.ai (ver más abajo)
```

## Interfaz (`programa/plantillas/galeria.html`)

- Menú lateral (`#lateral`, se contrae con `#plegar`; en el móvil es una barra arriba): Episodios, Imágenes y, abajo, lo gastado, Ajustes y el tema.
- Una página con rutas por `#`:
  - `#/` episodios (cifras, buscador, filtros y tabla; `pintarInicio()` repinta por partes con `ponerEn`);
  - `#/ep/<nombre>/<paso>`, con los pasos `prompts`, `revision`, `storyboard`, `redo` y `exportar`, y las herramientas del episodio `lab` (`vistaLab`) y `estilo` (`vistaEstilo`); la cabecera es `cabeceraEp(d)`;
  - `#/imagenes` (el Estudio; `#/estudio` también vale) y `#/ajustes`. `#/lab` y `#/estilo` llevan a `#/`.
- `pintar()` elige la vista. `poner(html)` solo cambia el DOM si el HTML es distinto, porque las vistas se repintan con un sondeo (`programar()`, cada 2–15 s). Por eso, lo que el creador escribe va en diálogos (`<dialog>`) o en elementos que no se repintan (`ponerEn(sel, html)` repinta solo una parte).
- `api(ruta, cuerpo)` hace las peticiones. `accion(nombre, datos, mensaje)` llama a las acciones de un episodio y refresca.
- **Tiene que responder al momento:** `vistaEpisodio` y `vistaInicio` pintan lo último que saben (`CACHE_EP`, `GLOBAL`) y se ponen al día detrás con `recargarEp()`, que no repinta si ya has cambiado de página. `aprobarYa(f)` aplica el cambio antes de que conteste el servidor; `cargarEp` descarta las respuestas viejas (`EP.cambios`, `EP.enVuelo`). No pongas esperas al servidor delante de lo que el creador ve.
- Visor de imágenes: `#visor`, con `abrirVisor(id)` y `actualizarVisor()`. Diálogo común de Editar, Regenerar y Editar el prompt: `#d-accion`, con `abrirAccion()`.
- **Colores, siempre con las variables del tema** (`--fondo`, `--papel`, `--tinta`, `--suave`, `--linea`, `--salvia-osc`, `--ambar`, `--hueco`, `--campo`, `--sobre-tinta`, `--sobre-salvia`…), nunca con hex sueltos:
  - El modo oscuro redefine esas variables en `@media (prefers-color-scheme: dark)` y en `:root[data-tema="oscuro"]`.
  - El botón `#tema` cambia entre Automático, Oscuro y Claro, y se guarda en `localStorage`.
  - Comprueba siempre los dos modos.
- Estilo de la web: crema cálido y verde salvia, bordes suaves, nada recargado. Tiene que funcionar también en el móvil.

## Datos y formatos

- **CSV de escenas** (`episodios/epNN/escenas-epNN.csv`): `id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos`. El contrato completo está en `docs-proyecto/02-guia-de-guiones.md` y `docs-proyecto/06-programa-de-imagenes.md`.
  - Modos que se generan: `escena`, `primer_plano`, `objeto`, `fondo`, `entorno` (ids `E01-L01`) y `elemento` (ids `E01-O01`; la O es una letra). Con bloques que traen PLANO DE ESCALA, el programa añade tras cada entorno con Gus una fila `E01-L01-E` (modo `plano_escala`), de la que esperan sus escenas con Gus. Un CSV no puede traer ese modo.
  - No se generan `solo_texto` ni `repetir:<id>`.
  - «same shot as E01-008, but…» se genera como edición de esa imagen aprobada.
  - Si cambia el formato del CSV, se cambia a la vez en la 02 y en la 06.
- **Guion** (`guion-epNN.csv`, opcional): `plano,id,tipo,imagen,audio,seg`. Nunca va al prompt.
- **Imágenes:** `episodios/epNN/imagenes/E01-006_v1.jpg`, más su `.json`. `_v2` es una regenerada y `_v1_c1` una corrección.
  - `tipo` en el `.json`: `nueva`, `derivada`, `correccion`, `subida` o `prueba`.
  - Otros campos: `prompt`, `prompt_editado`, `instruccion`, `referencias`, `uso` (tokens), `coste_estimado_usd`, `interaction_id` y `origen` (`laboratorio:…`, `subida:…`).
- **`estado.json`**, por escena: `actual` (la versión en uso), `aprobada` y `redo` (está en la Redo list hasta que se aprueba).
- Referencias de cada episodio en `episodios/<ep>/refs/`: `gus-master`, `gus-turnaround`, `fernando`, `estilo/`, `elementos/` (mochila, salón, móvil) y `anteriores/`. Las de `refs/` (raíz) eran las comunes de 21 Days In, para copiarlas a un episodio nuevo con los últimos bloques: **el creador las quitó el 20/11/2026** (están en la papelera de Windows y en git); para un episodio nuevo de 21 Days In, copiar las de `episodios/ep02/refs/`.
- `episodios/<ep>/episodio.json`: `canal` y `titulo`. Sin `bloques-prompt.toml` en su carpeta, un episodio está «sin estilo» y no se genera.
- `episodios/<ep>/lotes-google.json`: los lotes enviados (estado, nombre en Google, ids, imágenes guardadas y fallos). Una escena de un lote pendiente sale en la web con `trabajo.estado = "lote"`. Las imágenes por lotes llevan `por_lotes: true` y cuestan la mitad (`precios.DESCUENTO_LOTES`). El modo por lotes no se ha probado aún con Google de verdad.
- API de Gemini: modelo `gemini-nano-banana-2.1`.
  - Admite 14 imágenes por petición: hasta 4 de personajes y 10 de objetos.
  - Imágenes en JPEG.
  - Correcciones con `previous_interaction_id`.
  - Detalles y precios en la ficha 06.

## Versiones y documentación

En cada cambio que llegue al creador:

1. Sube `VERSION` en `programa/__init__.py`: el último número para arreglos y cosas pequeñas, el del medio para secciones nuevas.
2. Pon al día `LEEME.md` (instrucciones para el creador).
3. Pon al día `docs-proyecto/06-programa-de-imagenes.md`: cabecera, estado, la tabla «Qué hace» si cambia una página, «Pendiente» y una fila en «Historial de versiones».

## Los documentos del proyecto (`docs-proyecto/`)

El canal se organiza en un proyecto de claude.ai con varios chats (Guiones, Voz, Programa de imágenes…), que se reparten estos documentos. Aquí hay una **copia del 29/10/2026**:

| Archivo | Para qué | Quién manda |
|---|---|---|
| `01-biblia-del-canal.md` | Qué es el canal, el tono, Gus y Fernando | El proyecto (solo leer) |
| `02-guia-de-guiones.md` | Cómo se escriben los guiones y **el contrato del CSV de escenas** | El chat de Guiones (solo leer) |
| `03-guia-visual.md` | Estilo, paleta, personajes, **prompts** y miniaturas | Se cambia aquí solo con un cambio de prompts aprobado |
| `04-registro-de-videos.md` | Estado de cada episodio | El proyecto (solo leer) |
| `06-programa-de-imagenes.md` | **Ficha técnica de este programa** | **Este programa: tenla siempre al día** |
| `07-catalogo-de-ejercicios.md` y `.csv` | Para el chat de Guiones de Blue Gains: qué nombre poner en `ejercicio` y qué vistas y fases ya están en el banco | Este programa (el `.csv` se rehace con `herramientas/catalogo_ejercicios.py`) |
| `08-estilo-de-blue-gains.md` | Cómo es un vídeo de Blue Gains: estructura del guion, planos, gráficos y qué hace el programa y qué la edición (sacado del vídeo de antebrazos, 23/11/2026) | Este programa |
| `escenas-ep01.csv`, `guion-ep01.csv` | Los del ep. 1 del 28/10/2026, tal como están en el proyecto | El chat de Guiones |

- Claude Code no puede escribir en el proyecto de claude.ai. Cuando cambies la `06` (o la `03`), recuérdale al creador que la suba al proyecto y sustituya `claude/06-programa-de-imagenes.md` (o `claude/03-guia-visual.md`).
- Si el creador te trae una versión nueva de un documento o de un CSV, sustituye la copia de aquí.

## Pendiente de los canales de ejercicios (19/11/2026)

Pregunta antes de hacer cualquiera de estas cosas:

- **Otros materiales** (barra, kettlebell, polea): no tienen mano de referencia, así que no hay pasada de manos. Hace falta una mano de biblioteca por material (y por vista si hace falta): se generan con FLUX, se elige la mejor y se mide con `medir_mano_biblioteca`.
- **Manos vacías mal dibujadas** (ejercicios sin material): no se corrigen. Se podría con una mano «vacía» de referencia. Antes, mira si fallan de verdad.
- **De frente, la mancuerna sigue la dirección del antebrazo:** en la elevación lateral queda en diagonal. Quizá convenga girarla hacia la horizontal en la muñeca; no se ha decidido.
- **De frente, el juez suele rechazar la palma** (BG04-001: 12 de 12). Desde la 0.10.4 la pasada de manos se hace igual y el juez vuelve a mirar la imagen arreglada; desde la 0.10.5 hay una mano con la palma abajo para la elevación lateral (`dumbbell_Side_Lateral_Raise_1_frontal.png`), sin probar aún en una escena entera.
- **Referencias de la colección** como «image 2» (0.10.6): probadas con bg05. FLUX copia la vista y la fase de la imagen aunque el texto pida otra, y con máquinas calca la imagen. La fase de los nombres la apuntó el juez y a veces está mal.
- **Lo aprendido con bg05** (19/11/2026): de espaldas, FLUX pone la barra del jalón por detrás de la nuca (mejor de lado); con una imagen del canal muy clara copia su vista y su fase (elegir la imagen de la fase buena con «referencia» en los checks); «on both ends» en la frase de la barra la ponía atravesada de lado; el juez no ve la perspectiva del material ni la fase.
- **`referencias/simplyfitness/`** (21/11/2026): 142 ilustraciones de simplyfitness.com, solo como referencia (lo pidió el creador; sus condiciones prohíben reproducirlas). Cada una trae inicio y final juntos; desde la 0.11 el programa recorta la que toca (catálogo: `sf_figuras`, `sf_orden`). Cinco no se parten bien y están fuera del catálogo (fondos en banco, pullover, burpees, crunch oblicuo, frog pump en Smith).
- **Al aprobar** una escena de ejercicio, su pose va a la biblioteca y **manda sobre todo lo demás** en los episodios siguientes: que el creador apruebe solo las que estén bien de verdad. Con una referencia de fuera que lleva zapatillas, salen pies sin dedos o grises: pedir «bare feet with clearly drawn toes» y elegir a ojo. La imagen de crunch de la colección (`BG 07_crunch_vtaper`) tiene un brazo de más detrás de la cabeza: no usarla.
- **bg08** (21/11/2026): primera prueba del flujo nuevo (0.11), 20 escenas: 6 del banco y 14 con Simply Fitness. Terminadas las 20; pendiente de que el creador apruebe o corrija (dudosas: 001, 003, 016, 017 y 020; en 009 y 018 se usó la candidata de antes de la pasada de manos). El banco no mira el texto de la escena: la flexión de la biblioteca (`Pushups_1_lateral`) está arriba aunque el texto pida abajo.
- **El creador ya no quiere el músculo pintado** (19/11/2026): `pintar_musculo = false` en `estilos/blue-gains` y bg05. Y desde el 21/11/2026 quiere **una a una** en todos: `una_a_una = true` en `estilos/blue-gains`. Las pruebas quitan esas dos líneas al copiar el estilo (`entorno_ej`).
- `test_programa.PruebaSeguridadYArranque.test_solo_ordenes_de_la_propia_web` falla a veces con todas las pruebas juntas (`WinError 10053`, Windows corta la conexión); sola pasa. Desde el 23/11/2026 le pasa también a `test_lotes.PruebaPorLotes.test_si_google_no_entiende_la_forma_no_se_crea_el_lote` (sola, y con `tests.test_lotes`, pasa).
- **Pasada de manos (0.10.15):** solo las manos que el juez ve mal, nunca con la cabeza o un tobillo en el recorte, y el juez vuelve a mirar el resultado. En bg07 está desactivada (`pasada_manos = false`).
- **Qwen en el portátil no cabe** (21/11/2026): ComfyUI se cerró por memoria en la primera imagen de qw02. Se probará en una gráfica alquilada (`GRAFICA-ALQUILADA.md`); el creador no tiene aún clave SSH (`ssh-keygen` lo hace él). Estilos: `blue-gains-qwen` (8 pasos, 2 candidatas), `blue-gains-qwen-calidad` (`acelerador = false`, 40 pasos) y, desde la 0.13.5, `blue-gains-qwen-rapido` (4 pasos con el acelerador de 4 pasos `MODELOS_QWEN["lora_4"]`, 1 candidata; sin probar aún: el creador quiere dos episodios en 2 horas, ver `GRAFICA-ALQUILADA.md`). Con Qwen, la memoria se vacía solo con tarjeta de menos de 40 GB y menos de 64 GB de RAM (`memoria_justa`). En la plantilla de RunPod, ComfyUI está por dentro en el 18188 (el 8188 es un proxy con contraseña) y `COMFYUI_PASSWORD` necesita 12 caracteres o más.
- **Qwen-Image-Edit-2511** (0.13, 21/11/2026): descargado (31 GB en `C:\Users\lucia\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models`). **Primera prueba, qw02 en la A40 alquilada (21/11/2026, 0.13.3):** 30–45 s por imagen; dibujo más limpio que FLUX (manos y mancuernas bien), pero la pose sigue fallando: gemelo sentado con los rodillos en los pies, elevación frontal dibujada como curl, puente a una pierna tumbado y con una sola pierna (el juez le dio 100), hip thrust bien pero abajo. **qw03** (30 escenas de bg08 y bg09 con Qwen) y **bg10** (réplica plano a plano, 162 planos, del vídeo de bíceps de Red Captain, «Biceps: los 4 errores del curl»; guion en `csv-de-prueba/bg10-guion-biceps.md`, el script que hizo el CSV no se guardó) se pararon el 21/11/2026 al apagar la gráfica: bg10 tiene 53 de 162; falta rehacer 002, 025 y 030 (llevan imágenes del banco de la versión anterior) y los primeros planos y curls que salieron de cuerpo entero o como press. **El estilo de bg10, qw02 y qw03 dice `modelo = "qwen"`: en el portátil no cabe**, así que para corregir en local hay que cambiarlo a FLUX. «Parar» no quita los «Regenerar» sueltos de la cola. Luego, un vídeo entero en una gráfica alquilada. No lances tandas con Qwen sin que lo pida.
- **Mancuerna de muestra** (0.13.6, 23/11/2026): `refs/mancuerna.png` (la eligió el creador); se adjunta como última imagen en las escenas con mancuernas (`mancuerna_de`) si el estilo trae `mancuerna = "refs/mancuerna.png"` en `[referencias]`. Dejaba las mancuernas limpias y sin letras, pero **el creador la quitó el mismo día** (con 4 pasos salían figuras fantasma y personajes repetidos en las escenas con varias figuras, y pidió volver a lo de antes): la línea ya no está en ningún estilo; el código y el archivo siguen, sin efecto. bg10 vuelve a 8 pasos. Medido en la L40S: 7,3 s por imagen con 4 pasos y 12,5 s con 8 (el creador vio las mancuernas «rayadas» con 4 pasos y letras inventadas con los dos).
- **Referencia de perfil sin nariz** (23/11/2026): la `refs/personaje-lateral.png` de Blue Gains tenía nariz, labios y barbilla, y Qwen los copiaba en los planos de perfil (el creador: «le pone nariz y boca bastantes veces»). Se cambió, con su permiso, por una hecha con Qwen con la cabeza lisa (la opción 1 de 4) en los cuatro estilos y en bg11; la vieja está al lado como `personaje-lateral-con-nariz.png`.
- **El músculo, sin pintar otra vez** (23/11/2026, el creador: «no pintes los músculos, olvida eso»): `pintar_musculo = false` en los cuatro estilos de Blue Gains y en bg11 (el código del rojo en la misma pasada sigue, sin efecto). bg11 se generó con el rojo solo en 011 y 012, rehechos sin él.
- **Repaso de mancuernas y primeros planos** (0.15.1, 23/11/2026, el creador: «arreglar bugs de mancuernas», «no nariz no boca»): con `repaso_mancuernas = true` en `[generacion]` (los tres estilos de Qwen y bg11, no el de FLUX), una escena con mancuernas se retoca con Qwen al final (`REPASO_MANCUERNAS`: solo las mancuernas, como la de muestra, y la cara lisa); la imagen de antes queda en `candidatas/` y el `.json` lo apunta en `repaso`. En un primer plano, la referencia va recortada de la cabeza a la cintura (`ref_de_cerca`, `personaje-<vista>-cerca.png` junto a la referencia). `NO_COPIAR_CUERPO` prohíbe también la ropa y va en el flujo simple con Simply Fitness. El gimnasio de muestra (`refs/fondo-gimnasio.png`, de BG11-016 sin el personaje) está en `[referencias] fondo` de los estilos de Qwen y bg11.
- **Estilo nuevo de Blue Gains: crema y objetos sueltos** (0.16.0, 24/11/2026, el creador, con el vídeo de gemelos youtube.com/watch?v=7rqxdK8qiws: «sin fondo, que no ocupe toda la pantalla»; la edición va aparte). En los cuatro estilos de Blue Gains: `fondo = "crema"` (el fondo del estilo es crema: `FONDO_CREMA_OBJETOS`, sin sala, solo los objetos que nombra la escena, sueltos como pegatinas, y una sombra ovalada bajo los pies; sin la imagen del gimnasio), `posicion = "left"` (la del estilo si el CSV no dice) y `composicion` (su tamaño: 4/5 del alto, 1/4 del ancho; no en los primeros planos). Las imágenes del gimnasio siguen en `refs/` (la línea `[referencias] fondo` está comentada). Un sitio escrito en la columna `fondo` sigue mandando. bg11 no cambia. La ficha 08 lo explica para el chat de Guiones. En el vídeo el músculo va en rojo en los primeros planos: sigue sin pintarse hasta que el creador diga. **0.16.1** (el creador: «solo el personaje sobre el fondo crema; la edición pone el fondo; que no recorte»): `FONDO_CREMA_OBJETOS` pide crema liso sin sombra, solo Blue y lo que toca; `posicion = "center"` y `composicion` con margen alrededor. Se programó el recorte automático al exportar (`recortar = true` en el estilo: `<id>_sinfondo.png` con `fondo.quitar_fondo(huecos=True)`, que quita también el crema encerrado entre el brazo y el cuerpo), pero el creador no lo quiere: `recortar = false` en los cuatro estilos. **0.16.2:** planos de una parte del cuerpo (como en el vídeo): un primer plano que nombra la parte («close-up … of his calves…») se dibuja entero y se recorta a esa franja de la figura (`franja_de`, `_PARTES`, `recortar_cerca(franja=…)`); los brazos, a medio cuerpo. Los estilos de Qwen, con lo que funcionó en bg11: `semillas = 1`, `ilustraciones = false`, `usar_coleccion = false`. **0.16.3** (el creador): `coleccion_igual = true` (aunque la colección no guíe el dibujo, una imagen suya igual se pone tal cual al preparar el episodio; 702 válidas, 686 sobre crema) y `afinar_mancuernas = 0.5` (la pasada de afinado, 20 pasos al 50 % sin acelerador, solo con mancuernas, con `MANOS_AFINADO`; `nivel_afinado`); `afinar_pesas = 0` (con barra, no). **0.16.4** (el creador: «sí, en rojo»): `pintar_musculo = true` y `rojo_solo_cerca = true` en los estilos de Qwen: el músculo en rojo solo en los primeros planos (`clave_roja`); si el CSV no trae `zona_roja`, del texto (`musculo_de_texto`); si `musculos.toml` no tiene zona para esa vista, la de otra. Los antebrazos no tienen zona en `musculos.toml` (sin rojo). **0.16.5:** `detras_del_primer_plano` (el «of» del paréntesis «the rest of his body» hacía mirar la frase entera) y el músculo por su nombre antes que por el sitio. **bg12** (24/11/2026): «You're Doing Bicep Curls Wrong» con Symmetry, 4 min; guion del creador en `csv-de-prueba/bg12-guion-curl-symmetry.md`, CSV hecho con `csv-de-prueba/hacer_bg12.py` (28 ilustraciones de Blue; tarjetas, gráficos, rayos X y la app, en edición). 010 y 011 salieron de la biblioteca (banco Scott). Pendiente de generar con la gráfica (~36 min). **0.16.6** (24/11/2026, al empezar bg12): con Qwen, la acción va siempre al principio del texto (en medio, salían 4 mancuernas y la pose por defecto); todo a 8 pasos (`afinar_mancuernas = 0`, el creador); **cuerpo entero siempre** (el creador: «no los hagas de mitad de cintura»): `dibuja_entero` / `recorta_despues` solo recorta el plano de una parte del cuerpo; **primero la colección** (el creador: «siempre busca en la colección si hay algo que haga el ejercicio; si no, se genera»): `coleccion_cualquiera = true` en los estilos de Qwen y bg12 (`imagenes_del_banco(suelta=True)`: cualquier imagen del ejercicio, primero el mismo momento del movimiento) y `poner_del_banco(ids=…)` vale aunque la escena ya tenga imagen. Qwen no dibuja un curl a mitad o arriba solo con el texto (brazos abajo o press); con una imagen de la colección como guía, sí. `biblioteca-poses/blue-gains/Dumbbell_Bicep_Curl_1_frontal` era un press: apartada como `…-press-descartada.png` (con permiso). Antes del 0.16.6, `musculo_de_texto`/`franja_de` miraban mal. **0.16.7:** una imagen de la colección con rojo puesta en un plano sin rojo se pinta de azul (`rojo_a_azul`). La colección tiene solo 7 curls con mancuerna (casi todos de un brazo): en bg12, tal cual los que no se repiten y, para no repetir, las demás (002, 023–027) con Qwen y una imagen de la colección sin rojo como guía (`checks-bg12.json` con «referencia» y `referencia_modo = exacta`; guías en `referencias/blue-gains/guias-sin-rojo/`). **0.16.8:** la cabeza entera en el primer plano de la cara (`FRANJA_CABEZA`), el crema en la primera frase con Qwen y el bíceps de `musculos.toml` solo el bíceps (lo pidió el creador). La parte de Symmetry de bg12: planos 029–038 de la colección con el móvil en pantalla verde (la edición mete la app); el creador quiere que vaya rápido y dinámico. **El creador tiene prisa: menos explicaciones y menos pruebas en la gráfica.**
- **El gimnasio, lo primero; las mancuernas, separadas; el banco Scott** (0.15.12, 24/11/2026): con la imagen del gimnasio, el prompt empieza por «In the gym of image N:» (con referencias sobre crema salía el fondo crema: 006, 013, 030, 042). Con dos mancuernas, `DOS_MANCUERNAS` (que no se junten en una larga) y, de perfil, `DOS_DE_PERFIL` (la de la mano lejana, tapada). El banco Scott: el creador dio una ilustración (`referencias/blue-gains/Preacher_Curl_1.png`, de Strength Level, solo como referencia); se pasó a Blue con Qwen (eligió la opción 2) y está en la biblioteca de poses como `Preacher_Curl_1_tres_cuartos.png`, con la fase de abajo (`Preacher_Curl_0_tres_cuartos.png`) sacada de ella. Con esas, 030, 032 y 033 salen bien. Así se puede hacer con cualquier ejercicio que Qwen no sepa dibujar. 0.15.13: la fase de abajo, rehecha con agarre supino (el creador: «que la coja de forma supina»; la prona quedó como `…-prono-descartada.png`), y con la sala de muestra y una pose de «image 2» sobre crema, una frase dice que de esa imagen solo vale la pose (032 salía en crema). Para animar con Kling 3.0: `csv-de-prueba/bg11-kling.md` (planos, segundos y prompts).
- **8 pasos y pasada de afinado en las de pesas** (0.15.11, 24/11/2026, el creador: «8 pasos en todas, y en las de las pesas, una pasada media»). Probado en la L40S: a 40 pasos sin acelerador los planos enteros perdían la composición (020, 022, 030, 033: gigante, otra pose, otro gimnasio), y a 8 pasos con los textos detallados salen bien colocados. `afinar_pesas = 0.5` y `pasos_afinado = 20` en `[generacion]` (los estilos de Qwen y bg11; `pasos_manos = 0`): tras dibujar, con pesas (`necesita_afinado`), una pasada sobre la misma imagen (`comfy.flujo_qwen` con `inicio` y `denoise`: LoadImage + VAEEncode en vez de la imagen vacía), sin acelerador; la de antes queda en `candidatas/` (`<id>_tN_antes_de_afinar.png`). OJO: en ComfyUI, `steps` con `denoise` 0,5 hace todos esos pasos (40 pasos al 50 % tardaban 160-220 s); 20 al 50 % es la segunda mitad de una pasada de 40. **El mismo día el creador la quitó** («quita las pasadas, que salgan cada 20 segundos»): `afinar_pesas = 0` en los estilos de Qwen y bg11 (el código sigue; 0.5 para volver a usarla). En bg11 además `usar_coleccion = false` (con los textos detallados, el gesto de la colección cogía guías equivocadas) y 25 textos reescritos con todo detalle.
- **Sin la ilustración del ejercicio** (0.15.10, 24/11/2026, el creador: «sin referencia de ejercicio; como mucho, imágenes anteriores o aprobadas»): `ilustraciones = false` en `[generacion]` (de momento solo bg11, en prueba): ni Simply Fitness ni ilustraciones de fuera como «image 2»; la pose sale del texto o de una imagen de su personaje (biblioteca, colección, aprobadas). A 40 pasos, con la ilustración, Qwen copiaba su tamaño (personaje gigante), su pelo, el pie blanco y hasta la escena entera (030: la barra por encima de la cabeza y la máquina delante); 014, con tres figuras, se descompuso. 40 pasos sí arreglan las manos.
- **Manos y primeros planos** (0.15.7, 23/11/2026, probado en la L40S): con 8 pasos las manos que sujetan una barra salían como bultos sin pulgar; con 40 pasos sin acelerador, bien (el creador: «la de 40 pasos es la única que está bien»; la pasada de manos sobre la mano recortada no le gustó). `pasos_manos = 40` en `[generacion]` de los estilos de Qwen y bg11: las escenas con pesas (`lleva_pesas`, `pasos_de`; desde la 0.15.8, solo pesas: un móvil o el codo, no) van así, unos 4 min por imagen en vez de 15-25 s (26 de las 45 de bg11). Los primeros planos con Qwen se dibujan enteros en el gimnasio de siempre a 1,5× y se recortan de la cintura para arriba (`recorta_despues`, `texto_entero`, `recortar_cerca`); pedirlos de cerca salía de cuerpo entero o en otro gimnasio. El gimnasio de muestra, sin banco ni barra (`refs/fondo-gimnasio-sin-banco.png`; el de antes sigue). En Simply Fitness, el pelo azul marino en trozos también se pinta de azul. Las frases de la cara en positivo no se notaron (probado con 009, 014, 026 y 034): la descripción del personaje sigue igual. Un sitio escrito llena la imagen si sus paredes tienen color (bg11-001: «light blue tiled walls»).
- **El feedback del creador sobre bg11** (0.15.5, 23/11/2026, 20 planos mal): con Qwen se añaden frases según la escena (`frases_qwen`): `CARA_SIN_GESTOS` si el texto trae una emoción («disappointed», «puzzled», «laughing»… sacaban boca y cejas), `FIGURAS_GRISES` si hay figuras grises (salían a medias o con camiseta) y `AGARRE` si sujeta algo (manos sin agarrar). La mancuerna, «about as big as his fist». El sitio escrito «fills the whole picture» (el baño salía como una franja). Los primeros planos llevan la sala recortada (`ref_fondo_cerca`, `fondo-gimnasio-cerca.png`). Simply Fitness va en azul con el pantalón gris (`sf_en_azul`, en `referencias/simplyfitness/azul/`; salían abdominales blancos y pantalón azul marino). La colección no guía una escena con material que su imagen no tiene (032: una silla para un banco Scott). **Falta, con la gráfica:** el gimnasio de muestra sin el banco ni la barra (salían dos bancos y una barra cruzando el cuerpo) y probar los 20 planos.
- **bg11 entero con Qwen** (0.15.3, 23/11/2026, L40S): 45 planos en 27 min. El repaso de mancuernas está **apagado** (`repaso_mancuernas = false` en los estilos de Qwen y bg11): las mancuernas ya salían bien sin él (la de muestra y 8 pasos), tardaba 26 s más por plano y estropeaba el estante del fondo; si se enciende, `mezclar_repaso` solo pega lo que cambia cerca del personaje (`cerca_del_personaje`). Pendiente: los primeros planos salen de medio cuerpo o enteros y en otro gimnasio (van sin la imagen de la sala; idea: darles la sala recortada); con Simply Fitness a veces copia la camiseta (022); «wincing», «laughing» y parecidos dibujan boca (041: el dolor, con el cuerpo).
- **Lo aprendido con el gimnasio de muestra** (0.15.2, 23/11/2026, pruebas en la L40S): con la imagen de la sala, Qwen copia su encuadre (la sala sale idéntica) pero deja al personaje de pie y quieto y no hace primeros planos. Por eso: los primeros planos van sin la imagen de la sala (solo el texto del gimnasio), y con ella la acción va al principio del prompt. El repaso de mancuernas llenaba las paredes de puntitos: `mezclar_repaso` pega solo lo que cambia de verdad. Nombrar «nose», «hair» o «clothes» para quitarlos los dibuja: frases en positivo (`NO_COPIAR_CUERPO`, el final de `REPASO_MANCUERNAS`). El curl en banco Scott sale bien en la fase de inicio (bg11-033, fase 0); en la final parece un press. Los primeros planos con Qwen salen de medio cuerpo como mucho (con la acción delante); un plano solo del brazo o de las manos no sale.
- **Reutilizar imágenes** (0.15.0, 23/11/2026): el banco de aprobadas y el gesto de la colección (ver `programa/reutilizar.py`). Desde la 0.15.4, «Quitar aprobación» saca la imagen del banco (`quitar_aprobada`, a `aprobadas/quitadas/`, sin borrarla). Umbrales: igual ≥ 0,75, parecida ≥ 0,5. Con bg11: 5 de 39 escenas de personaje encuentran gesto; con bg10, 41 de 162. Sin aprobadas todavía con fondo de gimnasio.
- **Fondo y músculo en rojo** (0.14.0, 23/11/2026, el creador: «el fondo en el programa, y al final el músculo que también se pinte»): columna `fondo` del CSV (vacía = el del estilo; `crema`; o un sitio en inglés), `fondo = "…"` en el estilo (Blue Gains: el gimnasio del canal) y `[referencias] fondo` para una imagen de muestra (aún no hay: se podría generar una y elegirla, o usar la del montaje si el creador la tiene). El rojo va en la misma pasada (`dos_pasadas = false`). Las pruebas quitan `dos_pasadas` y `fondo =` al copiar el estilo. **Sin probar en la gráfica:** bg11 (bíceps 3 min, `csv-de-prueba/escenas-bg11.csv`) es la prueba.
- **Sin juez visual** (22/11/2026, lo pidió el creador): `juez_visual = false` en `estilos/blue-gains`, `blue-gains-qwen`, `blue-gains-qwen-calidad` y bg10. Comprobado con todos los episodios: la nota no separa las buenas de las malas (aprobadas 94 de media, sin aprobar 90; en bg10, las que vi bien 80 y las malas 89, con 100 en 5 de 6 malas; suspendía planos buenos con una segunda figura), las 6 escenas que mandó repetir no salieron aprobadas, y se llevaba 14 s de cada 45 por plano. Queda el juez de píxeles. Las pruebas quitan la línea al copiar el estilo (`entorno_ej`).
- **Flujo simple** (0.12, `flujo = "simple"` en `estilos/blue-gains` y bg08): lo pidió el creador para quitar lo que empeoraba (rondas, una a una, pasada de manos, frases añadidas, foto y ejercicios parecidos). Las pruebas antiguas quitan la línea `flujo` al copiar el estilo (`entorno_ej`). Primera prueba: bg09 (21/11/2026): bien remo, prensa y crunch; el pelo de la ilustración (ya en la descripción del personaje: «smooth bald head (no hair)»); mal el gemelo sentado y el puente a una pierna solo con texto.
- **Siempre el mismo hombre** (0.11.3): `sexo = "hombre"` en el estilo (Blue Gains y bg08; bg06 y bg07 no), `SOLO_LA_POSE` y `NO_COPIAR_CUERPO` en el prompt cuando «image 2» es otra persona, y el juez suspende un cuerpo de mujer (`cuerpo`). En el catálogo, `sf_persona` y `frase`.
- **Mano sin pesa** (0.11.2): si el juez no ve ninguna pesa en una mano, es una mano libre y la pasada no la toca.
- **Una sola pesa a dos manos** (0.11.1): sin pasada de manos (`una_pesa_a_dos_manos`, por el ejercicio o por el texto). Si sale otro ejercicio así, añádelo a `UNA_PESA_A_DOS_MANOS`.
- **Pasada de manos con las manos juntas** (BG05-002, press de hombro): queda una mancha gris de las pesas viejas entre las dos mancuernas nuevas.
- **Pesas de más que el juez no ve** (BG05-001: tres hexágonos por mancuerna y contó 2): desempatar las candidatas con la misma nota mirando las manos de cerca con una pregunta más concreta y por píxeles. Pregunta antes.
- **Si las manos siguen saliendo mal:** inpainting con máscara en la pasada de manos (nodos que ya trae ComfyUI). Un LoRA entrenado con la colección, solo con permiso para instalar.
- El recuento dentro de la pregunta del juez dio una falsa alarma en 58 (BG01-007: contó 4 mancuernas, seguramente las pesas).
- El cálculo de minutos con rojo (`minutos_por_escena`, `con_rojo`) da 0 en el modo «puntos».
- El juez no comprueba que de espaldas no se vean ojos ni cara.
- La pose de gemelos no sale de puntillas.
- Posibles modelos mejores (sin descargar nada sin permiso): FLUX.2 klein 4B Base y Qwen-Image-Edit-2511 (los dos Apache 2.0; el segundo, pesado para 8 GB). **No sirven para uso comercial:** FLUX.2 klein 9B, FLUX.2 dev y Qwen-Image 2.1.
- Los archivos de prueba en ComfyUI (`input\claude_manos`, `input\pruebas_claude`, `output\pruebas_claude`) se pueden borrar, pero **solo si el creador dice que sí**.

## Pendiente (29/10/2026)

- **CSV del ep. 1:** los de `episodios/ep01/` son del 22 y el 23/10. Los nuevos, del 28/10, están en `docs-proyecto/`: traen E01-190 y E01-191 y las frases de «una frase, un momento».
  - Antes de copiarlos, pregúntale al creador.
  - Al copiarlos, vuelve a poner tres correcciones del 22/10 que la versión del proyecto ha perdido (otra vez):
    - «with dark bags under his eyes» al final de E01-114 y E01-115;
    - E01-127 debe decir «Fernando, wilting with one new green frond, under the small desk lamp on the desk of Gus's station bedroom».
  - Avísale de que se lo diga al chat de Guiones.
  - Tras copiarlos, algunas escenas aprobadas saldrán con «prompt cambiado» (E01-032–036, 071, 096…). Es normal.
  - E01-190 y E01-191 ya se hicieron en el Estudio: hay que subirlas con «Subir imagen» y aprobarlas antes de volver a exportar.
- **Sección de Miniaturas** (pedida el 27/10/2026, sin empezar): una página para crear las miniaturas de los vídeos. Las reglas están en `docs-proyecto/03-guia-visual.md`, apartado «Miniaturas: estilo y composición»:
  - Gus grande a la derecha con cara exagerada.
  - Fondo plano y saturado con un objeto que sugiere el lugar.
  - Hueco a la izquierda para un máximo de cuatro palabras, que se rotulan en edición.
  - Composición fija y prompt base.
  - Ojo: las fotos de la ESA no valen para la miniatura.
  - Pregúntale qué quiere exactamente antes de construirla.
- **Plano de escala** (0.9.0, 30/10/2026): es para el siguiente episodio; el ep. 1 no se rehace. Probado con 15 imágenes, con filas del CSV antiguo. Falta probar, en el Laboratorio del siguiente episodio, las filas nuevas del chat de Guiones y el modo `objeto` con el ENTORNO nuevo. Los entornos fijos (el salón) no llevan plano.
- **Gran cambio de la web** (pedido el 29/10/2026, con capturas de otra web como referencia): la 0.7.0 es la primera parte. El creador irá mandando más puntos. Importar estilos de otros canales: lo decidirá él.
- El resto, en la ficha 06, apartado «Pendiente».
- Git desde el 29/10/2026 (Git está en `C:\Program Files\Git\cmd\git.exe`, quizá fuera del PATH), con el repositorio privado `LucianIlisei/programa-imagenes` en GitHub (rama `main`). Haz un commit por cambio que llegue al creador; súbelo (`git push`) solo si te lo pide. `.gitignore` deja fuera `.env`, `.venv`, imágenes, Laboratorios, pruebas, estudio y archivos de estado.
