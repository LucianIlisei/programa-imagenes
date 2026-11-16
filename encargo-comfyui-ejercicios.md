# Encargo: canales de ejercicios con ComfyUI (Imágenes-Lucian 0.10)

> Preparado el 16/11/2026 en un chat de claude.ai que ha estado probando todo esto en el PC del creador (ComfyUI, Free Exercise DB y el juez local). Aquí está lo decidido, lo que ya funciona (con datos), lo que no y lo que hay que construir. Léelo entero antes de tocar código y, como dice `CLAUDE.md`, **propón dónde encaja cada pieza antes de escribir**.

---

## 0. Resumen en 6 líneas

- La web sigue igual para 21 Days In (Gemini). Se añade un **motor ComfyUI local y gratis** para **canales de ejercicios** (el primero, el estilo de Blue Gains: personaje azul).
- Entrada: **CSV de escenas** que escribe un chat de claude.ai a partir del guion, con columnas nuevas (vista, ejercicio, fase, zona roja). Lo de dentro de cada escena **no** lo decide la web.
- Cada escena: **referencia del personaje** según la vista + **foto del ejercicio** de Free Exercise DB (para la pose) + **músculo en rojo plano**.
- El rojo se pinta en **dos pasadas**: primero la pose sin rojo; luego una edición que solo pinta la zona.
- **Juez de calidad local**: comprobaciones de píxeles (solo Pillow) + juez visual **Qwen3-VL 4B dentro de ComfyUI**. Bucle generar → evaluar → elegir → reescribir el prompt.
- Todo gratis: no hay ninguna llamada de pago en este motor.

---

## 1. Decisiones del creador

| Tema | Decisión |
|---|---|
| Canal antiguo (21 Days In, Gemini) | **Se queda tal cual.** Lo nuevo es un motor y un tipo de canal más. |
| Generador | **ComfyUI local** con la configuración probada (ver §3). Nada de Gemini en estos canales. |
| Guion → escenas | **Lo convierte un chat de claude.ai** y entrega el CSV (y los checks). La web no escribe escenas. |
| Juez | **Modelo local gratis**: Qwen3-VL 4B (ya descargado) ejecutado por ComfyUI. |
| Varios canales | Mismo estilo, **otro personaje de referencia** (en principio, otro color). Misma base de ejercicios, misma investigación de músculos. |
| Semillas por escena | **Pendiente de que el creador lo confirme.** El encargo del juez decía 6; se le ha propuesto 4 por tiempo (ver §9). Que sea un ajuste. |

---

## 2. Restricciones de este proyecto (recordatorio de `CLAUDE.md`)

- **Solo Pillow.** El Control inteligente de aplicaciones de Windows bloquea dependencias compiladas: **nada de numpy, OpenCV, scipy, requests…** La conexión con ComfyUI se hace con `urllib` (como `gemini.py` con Gemini). El código de prueba del juez de píxeles (ver §6.2) usa numpy/OpenCV: **hay que portarlo a Pillow + Python puro** (trabajar a resolución reducida, p. ej. 336×192, para que las componentes conexas en Python puro vayan rápidas).
- No gastar dinero con Gemini. ComfyUI es gratis, pero **no lances generaciones largas sin avisar**: ocupan la tarjeta del creador.
- No borrar ni sobrescribir datos del creador. Las versiones de imágenes nunca se borran.
- Pruebas: `.venv\Scripts\python -m unittest discover -s tests -q` (hoy 116; `test_sdk.PruebaAPI.test_sin_conexion` ya fallaba antes). Añade pruebas de todo lo nuevo con un **ComfyUI falso** (como `ClienteFalso`).
- Al terminar cada entrega: subir `VERSION` (esto es sección nueva → **0.10.0**), `LEEME.md`, ficha `docs-proyecto/06-programa-de-imagenes.md` (cabecera, estado, «Qué hace», «Pendiente», historial) y un commit. Recuérdale que suba la 06 al proyecto de claude.ai.

---

## 3. ComfyUI en este PC (comprobado el 16/11/2026)

- **Comfy Desktop**, ComfyUI **0.44.2**, API en **http://127.0.0.1:8188** (no en el 8000). Manager v4 en `/v2/manager/...`.
- GPU: RTX 5060 Laptop **8 GB**; 32 GB de RAM.
- Carpetas:
  - entradas: `C:\Users\lucia\AppData\Local\Comfy-Desktop\ComfyUI-Shared\input`
  - salidas: `C:\Users\lucia\AppData\Local\Comfy-Desktop\ComfyUI-Shared\output`
  - modelos: `C:\Users\lucia\AppData\Local\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI\models`
- Modelos instalados (de `Comfy-Org` en Hugging Face):
  - `diffusion_models/flux-2-klein-4b.safetensors` (7,75 GB, destilado, 4 pasos, Apache 2.0)
  - `text_encoders/qwen_3_4b.safetensors` (8,04 GB)
  - `vae/flux2-vae.safetensors`
  - `text_encoders/qwen3vl_4b_fp8_scaled.safetensors` (5,24 GB) → **juez visual**
- No hay nodos personalizados: todo lo de abajo usa nodos nativos.

### 3.1 Endpoints que se usan

| Para qué | Llamada |
|---|---|
| Encolar un flujo | `POST /prompt` `{"prompt": <flujo API>, "client_id": "imagenes-lucian"}` → `{"prompt_id": ...}` (o `node_errors`) |
| Resultado | `GET /history/<prompt_id>` → `outputs["13"].images[] = {filename, subfolder, type}`; `status.status_str` |
| Descargar la imagen | `GET /view?filename=...&subfolder=...&type=output` |
| Subir una referencia | `POST /upload/image` multipart: `image`, `subfolder`, `type=input`, `overwrite=false` |
| Cola / parar | `GET /queue`; `POST /queue {"clear": true}`; `POST /interrupt` |
| Liberar VRAM | `POST /free {"unload_models": true, "free_memory": true}` |
| Comprobar que está vivo | `GET /system_stats` |

- `LoadImage` lee de `input/` (admite subcarpeta: `"personaje/ref_frontal.png"`). Para leer una imagen de **salida** se anota: `"escenas/escena_12_00001_.png [output]"` (probado).
- Cada PNG guardado lleva el flujo en el chunk tEXt `prompt` (JSON por nodos): prompt en `CLIPTextEncode.inputs.text`, semilla en `RandomNoise.inputs.noise_seed`.

### 3.2 Flujo de generación (formato API, probado)

FLUX.2 klein 4B, euler, **4 pasos, cfg 1.0**, **1344×768 (16:9)**. Las referencias entran con `VAEEncode → ReferenceLatent` **en el positivo y en el negativo** (el negativo es `ConditioningZeroOut` del positivo). Se encadenan: la 1.ª referencia es «image 1», la 2.ª «image 2», etc.

```json
{
 "1":  {"class_type":"UNETLoader","inputs":{"unet_name":"flux-2-klein-4b.safetensors","weight_dtype":"default"}},
 "2":  {"class_type":"CLIPLoader","inputs":{"clip_name":"qwen_3_4b.safetensors","type":"flux2"}},
 "3":  {"class_type":"VAELoader","inputs":{"vae_name":"flux2-vae.safetensors"}},
 "4":  {"class_type":"CLIPTextEncode","inputs":{"text":"<PROMPT>","clip":["2",0]}},
 "5":  {"class_type":"ConditioningZeroOut","inputs":{"conditioning":["4",0]}},
 "20": {"class_type":"LoadImage","inputs":{"image":"personaje/ref_frontal.png"}},
 "21": {"class_type":"ImageScaleToTotalPixels","inputs":{"image":["20",0],"upscale_method":"lanczos","megapixels":1.0,"resolution_steps":1}},
 "22": {"class_type":"VAEEncode","inputs":{"pixels":["21",0],"vae":["3",0]}},
 "23": {"class_type":"ReferenceLatent","inputs":{"conditioning":["4",0],"latent":["22",0]}},
 "24": {"class_type":"ReferenceLatent","inputs":{"conditioning":["5",0],"latent":["22",0]}},
 "30": {"class_type":"LoadImage","inputs":{"image":"ejercicios/Side_Lateral_Raise_1.jpg"}},
 "31": {"class_type":"ImageScaleToTotalPixels","inputs":{"image":["30",0],"upscale_method":"lanczos","megapixels":1.0,"resolution_steps":1}},
 "32": {"class_type":"VAEEncode","inputs":{"pixels":["31",0],"vae":["3",0]}},
 "33": {"class_type":"ReferenceLatent","inputs":{"conditioning":["23",0],"latent":["32",0]}},
 "34": {"class_type":"ReferenceLatent","inputs":{"conditioning":["24",0],"latent":["32",0]}},
 "6":  {"class_type":"CFGGuider","inputs":{"model":["1",0],"positive":["33",0],"negative":["34",0],"cfg":1.0}},
 "7":  {"class_type":"RandomNoise","inputs":{"noise_seed":11}},
 "8":  {"class_type":"KSamplerSelect","inputs":{"sampler_name":"euler"}},
 "9":  {"class_type":"Flux2Scheduler","inputs":{"steps":4,"width":1344,"height":768}},
 "10": {"class_type":"EmptyFlux2LatentImage","inputs":{"width":1344,"height":768,"batch_size":1}},
 "11": {"class_type":"SamplerCustomAdvanced","inputs":{"noise":["7",0],"guider":["6",0],"sampler":["8",0],"sigmas":["9",0],"latent_image":["10",0]}},
 "12": {"class_type":"VAEDecode","inputs":{"samples":["11",0],"vae":["3",0]}},
 "13": {"class_type":"SaveImage","inputs":{"images":["12",0],"filename_prefix":"escenas/escena_07"}}
}
```

Sin foto de ejercicio, se quitan los nodos 30–34 y el guider usa `23`/`24`. Referencia en JS ya funcionando: `C:\Users\lucia\AppData\Local\Comfy-Desktop\ComfyUI-Shared\flujos_claude\generar_escenas.js` (`buildWF`, `promptEscena`, `generarEscenas`).

### 3.3 Tiempos medidos

- Una imagen con 1 referencia: **13–15 s** (la primera tras arrancar, ~22 s, carga el modelo). Con 2 referencias: ~18–22 s.
- `batch_size` > 1 **no** acelera (4 en una pasada: 52,6 s = 13,2 s/imagen). Mejor encolar imágenes sueltas: cada una con su semilla y su prompt.
- Juez visual: **~4 s por imagen** (la primera, ~6,5 s).
- FLUX y Qwen3-VL **no caben a la vez** en 8 GB: ComfyUI descarga uno para cargar el otro. **Juzga por tandas** (genera todas las semillas de una o varias escenas y luego juzga todas), no alternando imagen a imagen.

---

## 4. Personaje, estilo y referencias

- Estilo (del vídeo de referencia de Blue Gains): ilustración vectorial plana, **contorno negro grueso**, colores planos, sombreado celular simple, **fondo crema liso** (≈ `#F3E7D1`), personaje humanoide **azul, sin cara, muy musculoso**, dos **ojos blancos brillantes en rendija**, sin boca ni nariz, **sin camiseta**, **pantalón corto gris oscuro con cordón**, **descalzo**. El músculo que trabaja va **en rojo plano**.
- Hoja del personaje ya preparada (en `input\personaje\` de ComfyUI): `ref_frontal.png` (la que dio el creador, recortada), `ref_lateral.png`, `ref_espalda.png`, `ref_tres_cuartos.png` (generadas con FLUX a partir de la frontal y revisadas).
- **Regla:** en cada escena se adjunta **la referencia de la vista que se pide** (no las cuatro). Probado: añadir una segunda referencia del personaje no mejoró nada.
- **Otro canal = mismo estilo, otro personaje**: copiar el estilo del canal y cambiar las 4 referencias y la descripción (color). Encaja con lo que ya hace la web (`copiar_estilo`, `refs/` por episodio). Haz que la descripción del personaje sea un bloque del estilo (no código).

---

## 5. Pose desde Free Exercise DB

- Base: **Free Exercise DB** (yuhonas), **dominio público (Unlicense)**, 873 ejercicios. Cada uno: `id, name, force, level, mechanic, equipment, primaryMuscles, secondaryMuscles, instructions, category, images` (2 fotos: `0.jpg` = inicio, `1.jpg` = final).
  - Lista: `https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json`
  - Fotos: `https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/<images[i]>`
  - Descárgala una vez y guárdala en caché (y cada foto que se use). Súbela a ComfyUI como `input/ejercicios/<id>_<fase>.jpg`.
- **Funciona**: con el personaje como «image 1» y la foto como «image 2», el personaje copia la pose y **no** copia el gimnasio, la pared ni la ropa. Probado con `Side_Lateral_Raise` (frontal) y `Barbell_Full_Squat` (tres cuartos). **Recortar la foto no cambia nada**: se usa entera.
- **La vista sale del ángulo de la foto**: elige la referencia del personaje que coincide con la cámara de la foto (la sentadilla de la base está en tres cuartos → `ref_tres_cuartos`). Quien escribe el CSV lo indica en `vista`.
- Ojo: algunas fotos de la base no muestran la técnica que cuenta el vídeo (la `1.jpg` de la elevación lateral sube los brazos **por encima** de los hombros, justo «el error 2» del vídeo). Para eso, la columna `escena_en` describe la pose correcta y manda sobre la foto.
- Plantilla de prompt que funcionó (los valores entre `{}` salen del CSV y del estilo):

```
{VISTA}. Draw the character from image 1 performing exactly the same pose as the person in image 2: {escena_en}. Keep the character from image 1 exactly: {PERSONAJE}. Draw only the equipment the person in image 2 is holding or using, in the same flat style (dumbbells as black hexagonal dumbbells); do not add any other equipment or furniture. Keep the flat 2D vector art style of image 1: thick clean black outlines, flat colors, simple cel shading, plain solid light cream background. Do not copy the gym, the walls, the clothes, the shoes or the photographic style of image 2. {ZONA_ROJA o nada en la 1.ª pasada} {COMPOSICION}. No text.
```

  con `{PERSONAJE}` = `blue faceless very muscular humanoid, glowing white slit eyes, no mouth, no nose, shirtless with a bare blue muscular chest (no shirt, no tank top), dark gray drawstring shorts, barefoot (no shoes)` y `{VISTA}` = `Front view, full body` / `Side profile view, full body` / `Back view, full body` / `Three-quarter front view, full body`.
  - Sin «shirtless … no tank top» copió una vez la camiseta de la foto; sin «only the equipment…» se inventó un banco.

---

## 6. El rojo del músculo y el juez

### 6.1 Qué falla y la solución propuesta (dos pasadas, **sin probar aún**)

- En hombros/espalda el rojo en una pasada a veces sale bien y a veces no (ver los 6 casos de §6.4).
- En **piernas falla**: los shorts tapan el cuádriceps. En la sentadilla, el 1.er intento pintó una franja fina y el 2.º (pidiendo «incluida la parte de debajo de los shorts») **pintó el borde de los shorts de rojo**. Lo mismo pasará con glúteos e isquiotibiales.
- Solución a probar: **dos pasadas**.
  1. Pose sin nada rojo (el prompt no nombra ningún músculo).
  2. Edición: la imagen de la pasada 1 como **única referencia** (o + la hoja del personaje), mismo tamaño, con un prompt tipo `Recolor only <ZONA por forma y posición> with flat solid red (#E53935-like). Keep everything else exactly identical: same pose, same outlines, same colors, same background.`
  - Mide si mejora la tasa de aciertos frente a una pasada (es lo que pide el encargo del juez). Si en piernas sigue fallando, la alternativa es **shorts más cortos en las escenas de piernas** (decisión del creador).
- Las zonas se describen **por forma y posición, no por nombre anatómico** (el modelo 4B no sabe qué es el trapecio). Propuesta: `musculos.toml` editable, por músculo y vista. Ejemplo:

```toml
[deltoides_lateral]
nombre = "deltoides lateral (medio)"
fuentes = ["Coratella et al. 2020, PMC7503819", "Campos et al. 2020, doi 10.2478/hukin-2020-0033"]
frontal = "a rounded cap on the outer side of each shoulder, from the top of the shoulder down to about one third of the upper arm; it does not wrap around the arm and does not touch the chest"
espalda = "a rounded cap on the outer side of each shoulder, seen from behind"
manchas = { frontal = 2, espalda = 2, lateral = 1, tres_cuartos = 2 }
rojo_max = 0.06

[trapecio_superior]
nombre = "trapecio superior"
espalda = "a diamond shape from the base of the skull down to the middle of the back between the shoulder blades, reaching the top of both shoulders"
manchas = { espalda = 1 }
rojo_max = 0.10

[cuadriceps]
nombre = "cuádriceps"
fuentes = ["Hammond et al. 2016, J Fitness Research 5(3):57-67 (VMO, mayor EMG en la sentadilla)"]
frontal = "the front of both thighs, between the bottom edge of the shorts and the kneecaps"
manchas = { frontal = 2, tres_cuartos = 2, lateral = 1 }
rojo_max = 0.10
nota = "los shorts tapan casi todo: usar dos pasadas"
```

  - **Qué músculo se pinta** lo decide quien escribe el CSV (el chat de claude.ai investiga con estudios EMG y lo pone en `zona_roja`). La base de ejercicios solo da grupos generales (`shoulders`, `quadriceps`…): sirve de apoyo, no basta.

### 6.2 Juez de píxeles (prototipo hecho; hay que portarlo a Pillow)

Prototipo con numpy/OpenCV en `…\ComfyUI-Shared\flujos_claude\juez\pixeles.py` (+ `checks_muestra.json`, `veredicto_humano_muestra.json`). **Úsalo como especificación, no como código**: hay que reescribirlo con Pillow. Lo que hace y los valores calibrados:

- **Fondo**: mediana de una franja de 6 px del borde (≈ RGB 243, 231, 209). `dist` = distancia RGB de cada píxel al fondo.
- **Azul** (HSV de OpenCV, H 0–179): H 92–115, S > 90, V > 80 (la referencia da H ≈ 100–105). En Pillow, `convert("HSV")` usa H 0–255: multiplica por 255/180.
- **Rojo**: H ≤ 8 o ≥ 170, S > 120, V > 100, con apertura 5×5 para quitar ruido.
- **Personaje** = píxeles no-fondo (`dist > 45`) unidos al azul. Antes, **quita las partes finas (< 9 px) con una apertura**, para que la línea de suelo no se pegue a los pies; luego vuelve a añadir lo que esté a ≤ 6 px del núcleo (contorno, shorts, mancuernas). Sin esto, los shorts salían como «trazo suelto».
- Comprobaciones (cada una `{id, ok, valor, motivo, critico}`):
  - `personaje_presente` (azul > 2 % de la imagen) — crítica.
  - `manchas_rojas`: componentes rojas con área ≥ 0,04 % de la imagen vs `manchas_rojas_esperadas` — crítica.
  - `proporcion_roja`: rojo / personaje vs `rojo_max` (por defecto 12 %) y `rojo_min` (0,4 % si se espera rojo) — crítica.
  - `rojo_fuera_personaje`: mancha roja que no toca el azul dilatado 41 px — crítica.
  - `posicion`: **mediana** de x del personaje (no el centro de la caja: un brazo extendido lo desplaza) → `left` < 0,40 < `center` < 0,60 < `right`.
  - `encuadre`: si se pide `waist_up` y se ven los pies → fallo (no crítica; «from the waist up» se ignora siempre: recortar después).
  - `personaje_cortado` (toca el borde).
  - `fondo_limpio`: no-fondo con `dist > 70` fuera del personaje; las componentes 6× más anchas que altas = «línea de suelo».

### 6.3 Juez visual: Qwen3-VL 4B en ComfyUI (probado)

Flujo (sale de la plantilla oficial `llm_qwen3vl_text_gen`; **el `type` del CLIPLoader es `ideogram4`**, como en la plantilla):

```json
{
 "1": {"class_type":"CLIPLoader","inputs":{"clip_name":"qwen3vl_4b_fp8_scaled.safetensors","type":"ideogram4"}},
 "2": {"class_type":"LoadImage","inputs":{"image":"escenas/escena_12_00001_.png [output]"}},
 "3": {"class_type":"TextGenerateV2","inputs":{"clip":["1",0],"prompt":"<PREGUNTAS>","max_length":400,"sampling_mode":"off","images.image1":["2",0],"thinking":false,"use_default_template":true,"mtp":"auto"}},
 "4": {"class_type":"PreviewAny","inputs":{"source":["3",0]}}
}
```

La respuesta está en `history[id].outputs["4"].text[0]`. Con `sampling_mode: "off"` es determinista. Preguntas que funcionaron (preguntas cerradas, salida JSON; **nunca «¿está bien?»**):

```
You are a strict quality inspector for flat 2D illustrations of a blue, faceless, muscular cartoon character (glowing white slit eyes, dark gray shorts). Look ONLY at the attached image and answer with a single JSON object, no other text:
{
 "view": "front" | "back" | "three_quarter" | "side",
 "raised_arms": number of arms lifted away from the body above waist height (0, 1 or 2),
 "raised_arm_image_side": "left" | "right" | "both" | "none"   (side of the IMAGE, as the viewer sees it),
 "palm_of_raised_hand": "facing_floor" | "facing_up" | "facing_forward" | "facing_viewer" | "fist" | "thumb_up" | "unclear",
 "other_hand": short description of what the other hand does,
 "red_areas": list of every body area painted red, as precise as possible (e.g. "outer cap of the right shoulder", "whole upper back", "upper arm like a sleeve"),
 "red_patches": number of separate red patches,
 "extra_elements": list of anything that is not the character on the plain cream background (ground line, shadow, text, arrows, objects), or []
}
```

- Las preguntas deben salir de los `checks` de cada escena (añade solo las que apliquen). Para comparar `red_areas` con `zona_roja`, haz una **segunda pregunta cerrada** con la zona esperada: «¿El rojo cubre exactamente esta zona? `{"match": true|false, "extra": [...], "missing": [...]}`».
- Limitación vista: confundió **tres cuartos con frente** (escena 11) → `vista` cuenta como aviso, no como fallo crítico.
- Nota de 0 a 100: pesan más pose y rojo que encuadre y fondo (como pide el encargo).

### 6.4 Caso de prueba: las 6 imágenes y el veredicto del creador

Están en `…\ComfyUI-Shared\output\escenas\escena_{11,12,13}_0000{1,2}_.png` (`_00001` = seed 11, `_00002` = seed 22; compruébalo con los metadatos). Cópialas a `tests/fixtures/juez/` para las pruebas.

| Imagen | Creador | Juez visual (resultado real) | Píxeles (prototipo) |
|---|---|---|---|
| 11 s11 | **buena** | 1 brazo, pulgar arriba, sin rojo, sombra bajo los pies | todo ✅ |
| 11 s22 | regular (pulgar pegado al pecho, línea de suelo) | línea de suelo | ❌ fondo: línea de suelo |
| 12 s11 | mala (lados invertidos, palma arriba, rojo como manga) | brazo en el lado **derecho** de la imagen (debía ser el izquierdo: el prompt pedía el brazo derecho del personaje, vista frontal), palma **facing_up** | críticas ✅ (esto solo lo ve el juez) |
| 12 s22 | mala (rojo en los dos hombros y bíceps) | 2 manchas: hombro + «upper arm like a sleeve» | ❌ 2 manchas; rojo 9 % > 5 % |
| 13 s11 | mala (dos brazos levantados, rojo en el centro de la espalda) | `raised_arms: 2` | ❌ rojo 17 % > 10 % |
| 13 s22 | mala (rojo en toda la espalda) | «whole upper back» | ❌ rojo 25 % > 10 % |

**Criterio de aceptación:** con estas 6, el sistema saca el mismo veredicto que el creador. Los `checks` de estas tres escenas están en `checks_muestra.json` — **corrige la 12**: el brazo levantado debe estar en el lado **izquierdo de la imagen** (`"lado_brazo_levantado_en_imagen": "left"`).

---

## 7. Lo que hay que construir (propuesta: confírmala con el creador)

1. **`programa/comfy.py`** — cliente HTTP con `urllib`: encolar, esperar el historial, descargar, subir referencias, parar, liberar VRAM, comprobar que está vivo. Construye los flujos de §3.2 y §6.3. Devuelve un `Resultado` como el de `gemini.py` (`datos`, `mime`, `interaction_id` = `prompt_id`, `segundos`…) para reutilizar `guardar()`, las versiones, el `.json` y la aprobación. Ajustes nuevos en `config.toml`: `comfy_url`, `semillas_por_escena`, `rondas_max`, `juez = true/false`.
2. **Motor por canal/episodio**: `episodio.json` (o el estilo) dice `motor = "gemini" | "comfyui"`. Con ComfyUI: coste 0 en «Lo gastado», sin «Por lotes» (no aplica), sin plano de escala ni entornos.
3. **Estilo de canal de ejercicios**: bloques en su `bloques-prompt.toml` (PERSONAJE, ESTILO, plantillas por modo, reglas de vista, zona roja, composición) y `refs/` con las 4 vistas. Nuevo canal = copiar estilo y cambiar refs + bloque PERSONAJE.
4. **`programa/ejercicios.py`** — Free Exercise DB: caché local de la lista y de las fotos, buscar por id, subir a ComfyUI.
5. **`musculos.toml`** (por canal o común) — zonas por forma y posición, manchas esperadas y `rojo_max` por vista (§6.1).
6. **Dos pasadas** — opción por canal y por escena; guarda las dos imágenes (la de la pasada 1 como versión intermedia, nunca se borra) y deja constancia en el `.json`.
7. **`programa/juez/`** — `pixeles.py` (Pillow), `visual.py` (Qwen3-VL), `reglas-prompt.md` (editable; ver §8), `bucle.py`:
   - N semillas por escena (ajuste) → píxeles → descartar las que fallen algo crítico → juez visual al resto → nota → elegir la mejor que pase todo lo crítico.
   - Si ninguna pasa: reescribir el prompt con las reglas de §8 y los motivos de fallo, y repetir (máx. 2–3 rondas). Después, marcar la escena para revisión manual (Redo list).
   - La reescritura puede hacerla Qwen3-VL en modo texto (mismo nodo sin imagen) o con reglas fijas: propón y compara.
8. **Web**:
   - Revisión: la elegida + las descartadas de la tanda, cada una con su nota.
   - **Informe por tanda** (página o diálogo): miniatura, escena, semilla, nota, cada check ✅/❌ con su motivo, prompt usado; la elegida marcada. Más un JSON/CSV con lo mismo.
   - Botones **buena / regular / mala** del creador → `juez-veredictos.json` del episodio, y el **% de acuerdo juez-creador** para ajustar umbrales y preguntas.
9. **Pruebas**: ComfyUI falso; pruebas del juez de píxeles con las 6 imágenes; parseo de respuestas del juez visual (incluida respuesta con texto alrededor del JSON o JSON roto).

**Orden** (el del encargo del juez): 1) metadatos PNG + juez de píxeles con Pillow, probado con las 6 → 2) juez visual → 3) **enseñar al creador el informe de las 6** → 4) motor ComfyUI + ejercicios + dos pasadas → 5) bucle de reintento. No conectes la generación automática hasta que el creador vea el informe.

---

## 8. Reglas para escribir y reescribir prompts (semilla de `reglas-prompt.md`)

Del encargo del juez (fallos reales):
1. Describir la **zona roja por forma y posición**, no por nombre anatómico.
2. **No nombrar músculos que no van en rojo** (con «feeling the trapezius» se coló el trapecio en rojo).
3. **Lados desde la imagen**, no desde el personaje: «the raised arm is on the right side of the image».
4. **Decir siempre qué hace el otro brazo**: «only one arm is raised; the other hangs relaxed at his side».
5. Palma: «palm facing the floor, thumb pointing forward».
6. No fiarse de «from the waist up»: generar cuerpo entero y recortar después.

Aprendidas en las pruebas del 16/11:
7. **La vista va lo primero** del prompt («Side profile view, …»); si no, copia la pose frontal de la referencia.
8. Con foto de ejercicio: «Draw the character from image 1 performing exactly the same pose as the person in image 2», y «Do not copy the gym, the walls, the clothes, the shoes or the photographic style of image 2».
9. «shirtless … (no shirt, no tank top)» y «barefoot (no shoes)»: si no, copia la ropa de la foto.
10. «Draw only the equipment the person in image 2 is holding or using … do not add any other equipment or furniture»: si no, inventa bancos.
11. Mancuernas: «black hexagonal dumbbells».
12. **No pedir línea de suelo ni sombra** («plain solid light cream background, no ground line, no shadow»): la línea de suelo cuenta como artefacto.
13. Dejar hueco para los textos del montaje con la composición («Character on the left third, empty space on the right»).

---

## 9. CSV de escenas para canales de ejercicios

Mismo contrato que el actual (`id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos`) + columnas **opcionales** nuevas:

| Columna | Qué es |
|---|---|
| `vista` | `frontal` · `lateral` · `espalda` · `tres_cuartos` (elige la referencia del personaje y la frase de vista) |
| `ejercicio` | id de Free Exercise DB (`Side_Lateral_Raise`); vacío = pose solo por texto |
| `fase` | `0` (inicio) o `1` (final) de la foto |
| `zona_roja` | clave de `musculos.toml` (`deltoides_lateral`) o vacío si no hay rojo |
| `posicion` | `left` · `center` · `right` (composición y check de posición) |

Modos nuevos propuestos: `personaje` (el personaje, pose por texto) y `ejercicio` (pose desde la foto). `escena_en` sigue siendo lo único que entra al prompt del CSV (más lo que salga de `vista`, `ejercicio` y `zona_roja`). El chat entrega además `checks-epNN.json` (formato del encargo del juez: `vista`, `brazos_levantados`, `lado_brazo_levantado_en_imagen`, `palma`, `otro_brazo`, `zona_roja`, `manchas_rojas_esperadas`, `rojo_max`, `posicion_personaje`, `encuadre`); si falta, la web lo genera con Qwen3-VL (texto) y lo guarda para que el creador lo corrija.

Ejemplo (vídeo «You're Doing Lateral Raises Wrong»):

```csv
id,seccion,modo,fondo_hex,seg,escena_en,en_edicion,entorno,elementos,vista,ejercicio,fase,zona_roja,posicion
E01-001,gancho,ejercicio,#F3E7D1,4,"a dumbbell lateral raise with perfect form: both arms straight out to the sides exactly parallel to the floor, slight bend in the elbows, palms facing the floor, shoulders relaxed and down",Elevación lateral correcta,,,frontal,Side_Lateral_Raise,1,deltoides_lateral,center
E01-002,error-1,ejercicio,#F3E7D1,3,"half squat with knees bent and hips back, torso leaning forward, a dumbbell in each hand hanging beside the knees, about to swing the weights up",Rebote con las piernas,,,frontal,Side_Lateral_Raise,0,cuadriceps,right
E01-003,error-2,ejercicio,#F3E7D1,3,"both arms lifted well above shoulder height, hands above head level, a dumbbell in each hand",Demasiado alto,,,frontal,Side_Lateral_Raise,1,,right
E01-004,error-4,personaje,#F3E7D1,4,"back view; only one arm is raised out to the side; the raised arm is on the right side of the image, hand open; the other arm hangs relaxed at his side",Trapecio trabajando,,,espalda,,,trapecio_superior,center
E01-005,cierre,personaje,#F3E7D1,3,"standing relaxed, waving with one raised hand; the other arm hangs relaxed at his side",Train smart,,,frontal,,,,left
```

Si cambia el formato, cámbialo a la vez en la ficha 06 (y en la 02 del canal que corresponda).

---

## 10. Archivos de referencia en el PC

| Archivo | Qué es |
|---|---|
| `…\ComfyUI-Shared\flujos_claude\generar_escenas.js` | Generación por escenas (JS en la página de ComfyUI): flujo, prompt, subida de fotos de ejercicios |
| `…\ComfyUI-Shared\flujos_claude\juez\pixeles.py` | Prototipo del juez de píxeles (numpy/OpenCV → **portar a Pillow**) |
| `…\ComfyUI-Shared\flujos_claude\juez\checks_muestra.json` | Checks de las escenas 11–13 (corregir el lado de la 12) |
| `…\ComfyUI-Shared\flujos_claude\juez\veredicto_humano_muestra.json` | Veredicto del creador de las 6 |
| `…\ComfyUI-Shared\flujos_claude\escenas_lateral_raises.txt/.json` | 22 prompts del vídeo de elevaciones laterales (versión anterior, sin foto de ejercicio) |
| `…\ComfyUI-Shared\flujos_claude\flux2_klein_*_api.json` | Flujos API de prueba |
| `…\ComfyUI-Shared\input\personaje\ref_*.png` | Las 4 vistas del personaje |
| `…\ComfyUI-Shared\input\ejercicios\` | Fotos ya subidas (`Side_Lateral_Raise_0/1`, `Barbell_Full_Squat_0/1`) |
| `…\ComfyUI-Shared\output\pruebas_claude\` | Pruebas: `pose_A_*`, `pose_B_*` (pose desde foto), `prueba_sentadilla*` (fallo del rojo en piernas) |

(`…` = `C:\Users\lucia\AppData\Local\Comfy-Desktop`)

---

## 11. Abierto (pregúntaselo al creador cuando toque)

- **Semillas por escena**: 4 (≈ 55 min por vídeo de 40 escenas, juez incluido) o 6 (≈ 1 h 20 min).
- **Dos pasadas** sin probar: si en piernas no funciona, ¿shorts más cortos en las escenas de piernas?
- Resolución final: 1344×768 sale bien; si el montaje necesita 1920×1080, añadir un reescalado al final (sin modelos nuevos: `ImageScale` lanczos) o un upscaler (habría que descargarlo: preguntar).
- La página de Miniaturas sigue pendiente (no es parte de esto).
