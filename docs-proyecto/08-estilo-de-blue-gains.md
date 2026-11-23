# Estilo de Blue Gains — cómo es un vídeo del canal

> Lo mantiene el Programa de imágenes (Claude Code). Sacado el 23/11/2026 del vídeo «Want Huge Forearms? Do This!» (3:49), mirando sus 84 planos fotograma a fotograma y su transcripción. Para el chat de Guiones de Blue Gains y para preparar los CSV de escenas.

## Las cifras

| | |
|---|---|
| Duración | 3:49 |
| Planos | 84 (uno cada **2,7 s** de media) |
| Planos más largos | las demostraciones de un ejercicio (8–11 s) |
| Planos más cortos | rótulos y reacciones (1 s) |
| Gráficos sobre crema (sin personaje) | ~25 de 84 |
| Patrocinio | ~25 s, a mitad del vídeo, enlazado con el contenido |

## La estructura del guion (la plantilla)

1. **Gancho (0:00–0:35).** Situaciones de la vida diaria en las que se ve el músculo (escribir en el portátil, dar la mano, el volante, cargar la compra). El dolor («si los tuyos parecen palos de escoba, todo el mundo lo nota»). El error de siempre («dos series tristes al final del día de brazo, una vez por semana»). «No es genética: nadie te contó cómo crece de verdad». **La promesa con número y tiempo:** «dame 3 minutos: las 3 zonas, un ejercicio para cada una y el truco». **Bucle abierto:** «la zona 3 es la que casi nadie entrena».
2. **El truco (0:35–1:00).** El principio que lo cambia todo, explicado con algo cotidiano. La **objeción del espectador en su boca** («ya te oigo, bro: es que mis X son genéticamente pequeños») y la respuesta en una frase.
3. **Zona 1, zona 2, zona 3 (1:00–3:13).** Cada zona sigue el mismo molde:
   - el nombre de la zona y del músculo, y **qué hace que se vea** («ancho de frente», «grueso de lado»);
   - cuándo trabaja más;
   - **el ejercicio** («The move: …») y **2–3 consignas numeradas** («1 – palmas hacia dentro», «2 – codos pegados»);
   - el porqué de la consigna clave («el estiramiento de abajo es donde crece»);
   - series y repeticiones, y **una señal de que funciona** («las dos últimas tienen que costar», «si tiemblan los dedos en el segundo 20, funciona»);
   - **el marcador de avance:** «una menos, quedan dos» / «dos menos».
4. **Patrocinio, a mitad (tras la zona 1).** Entra con un puente desde el contenido («tres sesiones a la semana solo sirven si apareces y superas la última vez») y sale al contenido sin pausa.
5. **Tu semana (3:13–3:49).** El plan concreto (días, minutos, los 3 ejercicios), la progresión (+1 repetición o algo de peso por semana) y **una línea de seguridad** («¿dolor fuerte en el codo? Para»). **El cierre en contraste** («dos series tristes construyeron palos de escoba; tres zonas tres veces por semana construyen antebrazos que se notan»). Pregunta para comentarios, recordatorio del patrocinio y la despedida fija: **«Train smart, and I'll see you in the next one.»**

**La voz:** inglés, segunda persona, frases cortas, tono de colega («bro»), sin tecnicismos sin explicar (cada músculo se nombra y se traduce a lo que se ve). Números concretos siempre (3 zonas, 3 minutos, 10 minutos, 3 × 10–15).

## Lo que se ve (el lenguaje visual)

- **El personaje:** Blue (azul, musculoso, sin cara: solo los ojos blancos, sin boca ni nariz), pantalón corto gris y descalzo. **El músculo del que se habla va pintado de rojo** con estrías (el antebrazo en todo el vídeo).
- **Fondos:**
  - **un gimnasio fijo** (beige cálido, rack de mancuernas, jaula, banco, suelo de madera con esterilla oscura, reloj, planta, toalla), **siempre desde el mismo ángulo**: parece un fondo montado en edición con el personaje encima;
  - **escenas de la vida diaria** dibujadas enteras (escritorio con portátil, coche, recibidor con bolsas de la compra);
  - **crema liso** para los gráficos.
- **Planos:** cuerpo entero de frente, de lado y de espaldas; **medio cuerpo** hablando a cámara o señalándose el músculo; **primeros planos** de manos y antebrazos con el material; un plano **en primera persona** (mirándose las manos); **diagramas de anatomía** (brazo sin piel con el músculo en rojo).
- **Personajes secundarios:** maniquíes grises sin cara (los demás del gimnasio, la gente que mira).
- **Gráficos de edición:**
  - **rótulos naranjas** pequeños con texto blanco («ZONE 1», «HAMMER CURL», «1 – PALMS IN», «NO PALM», «SHAKING?»);
  - **textos grandes naranjas** sobre crema («THE TRICK», «ZONE 1 ✓», «30 S», «3 ZONES»);
  - **lupas circulares naranjas** con un primer plano dentro;
  - **tarjetas**: calendario de la semana (L M X J V S D), cronómetro («10 MIN»), barras que suben (W1–W4, «+1 REP»), las 3 miniaturas de los ejercicios con ✓, el móvil y el QR del patrocinio.
- **Colores:** crema (fondo), azul (Blue), **naranja** (todo lo gráfico), rojo (músculo), gris (maniquíes), verde (✓).

## Qué hace el programa y qué se hace en edición

| | Programa (ComfyUI) | Edición |
|---|---|---|
| Blue de cuerpo entero, de medio cuerpo o en primer plano, sobre crema | ✅ (`modo` `personaje` o `ejercicio`; «close-up» para los primeros planos) | |
| El fondo del gimnasio | | ✅ (parece siempre el mismo, montado detrás) |
| Escenas de la vida diaria con fondo (coche, escritorio) | ⚠️ hoy el estilo obliga a fondo crema: habría que permitir fondos en esas escenas | |
| El músculo en rojo | ⚠️ desactivado desde el 19/11/2026 (`pintar_musculo = false`) | ¿o en edición? |
| Rótulos, textos, lupas, tarjetas, QR | | ✅ |
| Diagramas de anatomía | ⚠️ no hay modo para ellos | ✅ o aparte |
