# Encargo: ampliar el guion «Why GTA 6 Won't Let You Kill Lucia» a 10–15 minutos, sin relleno

Este documento es para otro chat. Contiene todo lo necesario para hacer el trabajo sin haber visto la conversación anterior.

## Quién lo pide y cómo trabajar

- El creador tiene un canal de GTA 6 **en inglés**: **Vice Visitor** (@ViceVisitor, unos 100 suscriptores; lema «Just visiting Vice City. Staying for GTA 6.»).
- **Contéstale siempre en español**, claro y corto. El guion y la voz van **en inglés**.
- Hoy es noviembre de 2026. GTA 6 salió el 19/11/2026 (PS5 y Xbox; en PC todavía no).
- La regla de sus ideas: **que no exista en inglés**. Si existe en español, no importa.
- Usar clips de otros vídeos y streams está aceptado por él: dice que su vídeo es propio y cumple las normas de YouTube. Tu trabajo es decir **de dónde sacar cada clip, con minuto de inicio y fin**, para que su herramienta de IA los recorte.

## La tarea

Ampliar el guion actual (unos 6 minutos y 900 palabras) a **10–15 minutos: entre 1.500 y 2.250 palabras** a unas 150 palabras por minuto.

- **Sin relleno.** Cada bloque nuevo tiene que aportar un dato, una prueba o un giro nuevo, con fuente. Nada de repetir lo ya dicho con otras palabras, ni introducciones largas, ni «antes de empezar…».
- **Gancho sensacionalista** en los primeros 30 segundos: sorprendente pero verdadero.
- **Retención:**
  - un bucle abierto que se cierre al final (ya existe: «hay una sola forma de que Lucía muera… y no eres tú quien aprieta el gatillo»);
  - pequeños ganchos cada 60–90 s («guárdate esto, porque vuelve a salir»);
  - las pruebas, de menos a más;
  - cambios de ritmo;
  - nada de pedir la suscripción antes del final.
- **Honestidad:** no afirmes nada que no salga de una fuente. Si un dato tiene una sola fuente, dilo como «a player tried / one test showed», no como regla del juego. Si las fuentes no coinciden (por ejemplo, en los finales), no des detalles concretos.

## Lo que hay que entregar (los mismos 4 archivos, actualizados)

1. `guion-en.md`: guion en inglés por bloques con minutaje (`## 0:00 — Hook`…). Bajo cada bloque, una línea `[VISUAL]` con los ID de los clips que van ahí. Las líneas `[VISUAL]` no se leen.
2. `guion-es.md`: traducción al español para que él lo lea, con los mismos bloques y `[VISUAL]`. Debe incluir:
   - el título, el texto de la miniatura y su descripción;
   - al final, una tabla «De dónde sale cada dato» con dato, fuente y si es seguro o no.
3. `clips.md`: lista de clips con ID (C01…), enlace, minuto de inicio, minuto de fin y qué se ve. Mantén los ID que ya existen y añade los nuevos a partir de C24.
4. `voz-elevenlabs.txt`: **solo la narración en inglés**, sin títulos, sin `[VISUAL]`, sin markdown. Párrafos separados por una línea en blanco. Las pausas, con «...».

Están en: `C:\Users\lucia\Documents\21 Days In\programa-imagenes\vice-visitor\matar-a-lucia\`. Si no puedes escribir ahí, entrégaselos en el chat.

## Herramientas que funcionaron (si las tienes)

- **vidIQ**:
  - `vidiq_video_transcript` da la transcripción con marcas de tiempo (5 créditos): es lo mejor para sacar minutos exactos.
  - `vidiq_get_videos_by_ids` da los datos de un vídeo.
  - Quedan unos 20 créditos (de 150 al mes); se renuevan el 22/12.
- **Navegador:**
  - Buscar en YouTube y leer los resultados con JavaScript desde `window.ytInitialData` (los `videoRenderer`: título, canal, visitas, fecha, duración).
  - En la página de un vídeo, `window.ytInitialPlayerResponse.videoDetails` trae el título, la descripción y los capítulos.
  - Ojo: YouTube enseña los títulos traducidos al español. Un título «en español» puede ser inglés en el original.
- **Para comprobar si algo ya existe en inglés:** busca **sin filtro de fecha**. Con el filtro «esta semana» se escapan vídeos grandes.
- Los minutos sacados de transcripciones pueden variar ±10 s: avísalo.

## Datos comprobados (con su fuente)

| Dato | Fuente | ¿Seguro? |
|---|---|---|
| A Lucía no se le puede disparar: el gatillo no responde, ni desde la cadera ni apuntando a la pierna | Makiman131 (1:20–1:37) y Game8 | Sí |
| Si intentas atropellarla, se sube al coche en marcha | Makiman131 (3:32–3:48) | Sí, se ve |
| Con un vehículo de una plaza: primer golpe = pierdes un corazón; segundo = muere | Makiman131 (4:04–4:19) | Sí, se ve |
| Si muere, morís los dos («Wasted»): pierdes el dinero que llevas, las armas que no son tuyas y las bolsas de botín | Makiman131 (4:19) y Game8 | Sí |
| Game8 dice que la relación NO baja al morir, porque la partida se reinicia | Game8 | Choca con lo que se ve en Makiman131: no lo des como regla |
| Justo después de matarla, la llamada y la opción de quedar están bloqueadas | Makiman131 (4:36–4:51) | Una sola fuente |
| El C4 no se le pega; lo detona al lado y ella sale y se abrazan | Makiman131 (5:41–6:27) | Una sola fuente |
| Salto con rampa y accidente: ella sobrevive y defiende a Jason | Makiman131 (7:16–7:52) | Una sola fuente |
| Atropello y barranco: sobrevive | Makiman131 (8:07–8:40) | Una sola fuente |
| Salto en moto con paracaídas: mueren los dos y reaparecen juntos | Makiman131 (8:40–8:56) | Una sola fuente |
| La moja con la manguera («el chorro»): no pasa nada | Makiman131 (9:12–9:27) | Una sola fuente. No está en el guion actual |
| Atropello a propósito: en pantalla «crimen denunciado» y el corazón se rompe | Makiman131 (9:27–9:43) | Una sola fuente |
| Truco: «separémonos», ella se va y él la atropella; relación rota; llamada rechazada («supéralo») | Makiman131 (9:43–10:17) | Una sola fuente |
| Camión que explota con ella dentro: muere y reaparece enseguida («como Deadpool») | Makiman131 (10:47–11:18) | Una sola fuente. No está en el guion actual |
| Conclusión del jugador: los accidentes os reaparecen juntos; si la matas a propósito tarda en volver y te deja solo | Makiman131 (11:18) | Es su impresión |
| Hay un corazón con nivel de 4 en la pestaña «Jason y Lucía» del menú de pausa: «Hot Together», «Partners in Crime»… «Running on Empty» | LARPonomics (0:23–0:48), que cita a PC Gamer | Sí |
| Suben corazones: contestar mensajes, golpes juntos, el collar de 475 $, pintar una habitación, cortarse el pelo con Jason («Lucia will appreciate this»), abrirle la puerta del coche («gentleman») | LARPonomics (0:31–1:54) | Sí |
| Cuando baja, no sale un «−corazón»: solo un aviso de que la relación ha bajado y de que paséis tiempo juntos | LARPonomics (1:54–2:05) | Sí |
| Rob Nelson (Rockstar North) a IGN, 7/10/2026: basta con contestar «I'll see you later» u «Okay, good night»; si no contestas, «may impact your relationship a bit» | IGN, citado por LARPonomics (1:02–1:21) | Sí |
| Antes de salir el juego se dijo que podrían romper (MikeShowSha, agosto; Insider Gaming, 8/9/2026). Al salir, las guías no encontraban cómo | LARPonomics (2:05–2:41) | Sí |
| En la misión «Protective Custody», a algunos les salen los botones «Stay together / Split up». En lo grabado, solo a partidas con el corazón roto o la peor relación; con el corazón lleno, no. La regla exacta no se sabe | LARPonomics (3:55–6:54) | Sí, pero sin regla confirmada |
| Si rompen, siguen siendo compañeros de crimen y la historia continúa: suben juntos a la Picassi Tower como ex | LARPonomics (4:37–5:59) | Sí |
| Nueva puntería en cámara lenta: rojo = mortal, amarillo = miembros (incapacitar o desarmar) | vAnother Level (8:18–8:52), con metraje del tráiler oficial «An Extended Look» | Sí |
| Rob Nelson (Famitsu): quisieron dar la opción de no matar a policías ni civiles; disparar a las ruedas vuelca el coche sin matar a nadie | vAnother Level (9:25–9:43) | Sí |
| El juego te juzga: amenazar o incapacitar cuenta distinto que matar | vAnother Level (9:43–10:00) | Según las previews |
| Final «No Surrender»: Jason y Lucía mueren | vAnother Level (4:44–5:39) | Las guías no coinciden en los finales: di solo «don't make it out» |
| Un conductor de Scooter Bros atropella a Lucía por accidente | Fusion Gaming (0:00–0:39) | Sí, se ve |

## Clips que ya existen (C01–C23)

**Makiman131**, «¿QUE PASA si MATO a LUCIA en GTA 6?»: https://www.youtube.com/watch?v=_LVZd6fjCRs

| ID | Minutos | Qué se ve |
|---|---|---|
| C01 | 1:20–1:37 | No le puede disparar |
| C02 | 1:37–1:54 | Se sube antes de que la atropelle |
| C03 | 3:32–3:48 | Se sube con el coche en marcha |
| C04 | 4:04–4:19 | Vehículo de una plaza: pierde un corazón y luego muere |
| C05 | 4:19–4:36 | Mueren los dos |
| C06 | 4:36–4:51 | Llamada bloqueada |
| C07 | 5:41–6:27 | El C4 no se le pega; explosión y abrazo |
| C08 | 7:16–7:52 | Rampa y accidente; ella le defiende |
| C09 | 8:07–8:40 | Barranco; sobrevive |
| C10 | 8:40–8:56 | Moto y paracaídas; reaparecen juntos |
| C11 | 9:27–9:43 | «Crimen denunciado» y corazón roto |
| C12 | 9:43–10:17 | «Separémonos», atropello y llamada rechazada |
| C13 | 10:47–11:18 | Camión que explota |

**LARPonomics**: https://www.youtube.com/watch?v=Tn1L3y2e0Ao

| ID | Minutos | Qué se ve |
|---|---|---|
| C14 | 0:23–0:48 | Pestaña del corazón |
| C15 | 1:30–2:05 | Corazones que suben y aviso de que la relación baja |
| C16 | 3:55–4:37 | Botones «Stay together / Split up» |

**Otros:**
- C17 · Shirrako, ruptura («Broken Heart Bond Level», 3:25): https://www.youtube.com/watch?v=NAxCw458Wro
- C18 · Ben-Gun, todas las rupturas: https://www.youtube.com/watch?v=bc3LvngwWmw
  - 0:00 relación al máximo
  - 3:05 Lucía rompe con Jason
  - 5:14 Jason rompe con Lucía
  - 7:10 la conversación después
- C19 · vAnother Level, puntería roja y amarilla, 8:18–8:52: https://www.youtube.com/watch?v=hf9zWpch_y4 (mejor sacarla del tráiler oficial de Rockstar)
- C20 · vAnother Level, final «No Surrender», 4:44–5:39: https://www.youtube.com/watch?v=YEq9QzMd8V8 (el metraje es de Sirloin y MELOO)
- C21 · Fusion Gaming, Scooter Bros atropella a Lucía, 0:00–0:39: https://www.youtube.com/watch?v=eZeBrVyZ6qs
- C22 · GamingTV, golpes de Lucía en el agua (3:45): https://www.youtube.com/watch?v=VenBkZSTaKo
- C23 · Crash Army, caídas de Lucía (3:27): https://www.youtube.com/watch?v=gn3xRymfo1U

Vídeos revisados en los que **no** intentan matarla: Kevduit, «Ruining Jason and Lucia's life immediately in GTA 6» (https://www.youtube.com/watch?v=jy7Ds138BVQ). Al buscar, en inglés no salió ningún vídeo de matar a Lucía. En español, además del de Makiman131, está el de saselandia (https://www.youtube.com/watch?v=jsVjFS_WNq4), pero su transcripción no sirve (es un directo).

## Ideas para ampliar SIN relleno (hay que comprobar cada una antes de usarla)

1. **Más pruebas que ya están grabadas** (Makiman131): la manguera (9:12–9:27), el truco de «separémonos» explicado paso a paso (C12) y el camión que explota (C13). Muestran que el juego distingue entre accidente y hacerlo a propósito.
2. **Accidente frente a intención, como hilo del vídeo:** por qué el juego castiga el atropello a propósito y no el barranco. No se sabe la regla interna: plantéalo como lo que se ve, no como un hecho.
3. **El sistema de corazones a fondo:** qué sube, qué baja y el aviso sin «−corazón». Las citas de Rob Nelson a IGN.
4. **La historia de la ruptura:** que se prometió y no aparecía, y el botón en «Protective Custody». El diálogo de LARPonomics (3:13–5:40) sirve para citar frases cortas.
5. **El sistema de armas y «la opción de no matar»** (Rob Nelson en Famitsu, el rojo y el amarillo): sirve de contraste con Lucía.
6. **Buscar clips nuevos en inglés:** streamers (Kai Cenat, xQc, IShowSpeed, Jynxzi, CaseOh…) atropellando o golpeando a Lucía sin querer, o el momento en que descubren que no pueden dispararle. Búscalos, y pon el minuto solo si lo sacas de la transcripción o de los capítulos.
7. **El perfil criminal («ángel o demonio»):** lo menciona Tio Leonida (https://www.youtube.com/watch?v=m1BqY5z8he8, capítulo 5:39). Comprueba si matar o atropellar a Lucía lo cambia.
8. **Comparar con GTA V**, solo si encuentras una fuente fiable de qué pasaba al atacar a otro protagonista. Si no, no lo uses.

## El guion actual (base que hay que ampliar)

Título: **Why GTA 6 Won't Let You Kill Lucia**. Texto de la miniatura: **IT WON'T FIRE** (Jason apuntando, la mira tachada con una X roja, Lucía con media sonrisa).

```
[0:00 Hook — C21, C01, C09, C07]
In GTA 6, you can rob a jewelry store, flip a police car, and set half of Vice City on fire.
But there is one person the game will not let you kill.
Point a gun at Lucia. Pull the trigger.
Nothing.
So players tried a car. Then a cliff. Then explosives.
And when Lucia finally died... the game didn't forget.
Stay to the end, because there is exactly one way Lucia can die in GTA 6. And you're not the one who pulls the trigger.

[0:30 The rule — C19]
Every GTA has had one rule: anyone can die. Pedestrians. Cops. Your own friends.
GTA 6 even goes further. The new aiming marks a body red for lethal shots and yellow for the arms and legs. Rob Nelson from Rockstar North said they wanted to give you the choice not to kill cops and civilians.
With Lucia, you don't get a choice at all.

[0:55 Test 1: the gun — C01]
Jason draws his pistol, aims straight at her... and the trigger is dead.
From the hip? Nothing. Aim at her leg? Nothing.
The same gun works on literally everyone else in Leonida. Not on her.
So, the obvious next move. If you can't shoot her... run her over.

[1:20 Test 2: the car — C02, C03, C04, C05]
And this is where it gets weird.
Tell Lucia to get out and run. Jump in the car. Floor it.
She's already climbing back in. While it's moving.
It's like someone at Rockstar sat in a meeting and said: "Somebody is going to try this."
So the player switched to a vehicle with one seat. No passenger door. Nowhere to hide.
First hit: she survives, and a heart disappears from the screen.
Second hit: she's gone.
And it's not just Lucia who dies. It's both of you. Wasted.
The cash in your pocket, any guns you didn't own, your stash bags. Gone.

[2:10 The phone — C06]
But here's the part nobody expects.
Right after, the player tried to call her. He tried to meet up with her.
Blocked.
Hold that thought, because it comes back.

[2:30 Test 3: accidents — C07, C08, C09, C10]
Next idea: make it look like an accident.
C4? It won't even stick to her. Blow it up right next to her... she walks out of the smoke, and Jason goes in for a hug like nothing happened.
A ramp jump that ends in a crash? Lucia climbs out alive and starts defending Jason.
Push her off a cliff? Alive. Hair everywhere, but alive.
A motorbike jump with a parachute? This time they both die... and wake up together, like nothing ever happened.

[3:20 The pattern — C11, C12, C13]
And that's the pattern.
Accidents? She shrugs them off. If you both die together, the game just puts you back.
But when you hit her on purpose, a message pops up. "Crime reported." And the heart breaks.
Then she doesn't come back right away. She won't take your calls. She basically tells you to get over it.
And you're alone in Vice City.

[3:55 The real system — C14, C15]
Because Lucia isn't just a character with a health bar. She's a score.
Pause the game, open the Jason and Lucia tab, and there's a heart with a level out of four. From "Hot Together" at the top... down through "Partners in Crime"... all the way to "Running on Empty."
Answer her texts, pull off crimes together, buy her a necklace, paint a room in the house: plus one heart.
Rob Nelson told IGN that even a quick "see you later" is enough. Don't answer at all, and it may hurt the relationship a bit.
Now imagine what running her over does to that number.

[4:50 Why Rockstar did it — gameplay switching characters, C16, C17]
Rockstar hasn't said why they locked the trigger. But look at how GTA 6 is built.
There are two main characters. You switch between them. Half the story happens through Lucia's eyes. If you could shoot her in the first hour, there would be no game left.
So Rockstar made a different choice. You can't end Lucia... but you can wreck what she has with Jason.
And here's the catch. Late in the story, in a mission called Protective Custody, some players get two buttons. Stay together... or split up.
Players with a full heart never saw that choice. The ones who did were at the very bottom: broken heart, worst relationship.
You can't kill Lucia. But you can lose her.

[5:50 Twist, spoilers — SPOILER card, C20]
Quick spoiler warning. If you haven't finished the story, skip ahead ten seconds.
There is one way Lucia dies in GTA 6. At the very end, the game gives you a final choice. Pick "No Surrender"... and Jason and Lucia don't make it out.
After everything. The locked trigger. The C4 that won't stick. The cliffs she walks away from.
The only one allowed to kill Lucia... is Rockstar.

[6:20 Outro — Vice City at sunset]
So, be honest. Would you keep that heart full the whole game... or would you be the one trying the cliff?
Tell me in the comments.
I'm just visiting Vice City. Subscribe and come along.
```

## Cómo comprobar que está bien antes de entregar

- **Recuento de palabras** del `.txt`: entre 1.500 y 2.250.
- **Datos:** cada dato del guion aparece en la tabla de fuentes de `guion-es.md`.
- **Clips:** cada `[VISUAL]` apunta a un ID que existe en `clips.md`.
- **Inglés:** las ideas nuevas no tienen un vídeo propio en inglés. Búscalo sin filtro de fecha.
- **Mensaje final al creador, en español y corto:** qué bloques nuevos hay, cuántas palabras y minutos salen, qué datos tienen una sola fuente y qué tiene que comprobar él en el juego antes de grabar.
