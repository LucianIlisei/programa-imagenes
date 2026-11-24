# bg12 — Planos para animar con Kling 3.0 (imagen a vídeo, sin sonido)

Kling 3.0 hace clips de **3 a 15 segundos**. Si un plano sale dos veces en el guion, se genera un clip que llegue para los dos y en la edición se usa un trozo en cada sitio.

**Ajustes en Kling:** imagen a vídeo · audio **apagado** · cámara fija. Las imágenes están en `episodios/bg12/imagenes/`.

**Añade al final de cada prompt:**
`Static camera, no zoom. Keep exactly the same flat 2D cartoon style, the same character and the same plain cream background. Only he moves.`

**Prompt negativo (el mismo para todos):**
`mouth, nose, lips, teeth, eyebrows, facial expression, hair, extra fingers, extra hands, extra arms, extra dumbbells, merging objects, deformed hands, text, logo, camera movement, zoom, background change, 3D, realistic`

## Por orden de prioridad

| # | Plano (imagen) | Dónde sale | Generar | Prompt |
|---|---|---|---|---|
| 1 | **005** (`BG12-005_v6.png`) — el bíceps con fibras | 2 veces: plano 5 (2 s) y 42 (6 s) | 10 s | The arm slowly straightens and bends again: as the elbow opens, the red biceps stretches long and thin, its red fibers pulling apart; as the elbow bends, the biceps shortens and bulges into a round peak. Slow and smooth, twice. |
| 2 | **022** (`BG12-022_v6.png`) — suelta las mancuernas | 1 vez: plano 46 (4 s) | 5 s | The two dumbbells fall from his open hands and hit the floor with a small bounce; his arms hang loose and his shoulders drop, tired. |
| 3 | **011 → 010** (inicio `BG12-011_v3.png`, final `BG12-010_v2.png`) — curl en banco Scott | 4 veces: planos 16, 17, 18 y 19 (17 s en total) | 10 s | He curls the barbell on the preacher bench: from the arms almost straight on the pad up to the top near his chin, and slowly back down. Use 011 as the **first frame** and 010 as the **last frame**. |
| 4 | **008** (`BG12-008_v10.png`) — el balanceo | 2 veces: planos 11 (3 s) y 14 (2,5 s) | 5 s | He cheats the curl: he leans his whole torso back and thrusts his hips forward to swing the dumbbells up, then falls forward as they drop. Twice. |
| 5 | **009** (`BG12-009_v4.png`) — el curl estricto | 2 veces: planos 12 (7 s) y 13 (2,5 s) | 10 s | A slow, strict dumbbell curl: his body stays completely still, only his forearm moves up and down, the elbow pinned to his side. Three slow reps. |
| 6 | **024 → 027** (inicio `BG12-024_v2.png`, final `BG12-027_v5.png`) — la repetición perfecta | 024 sale 2 veces (planos 50 y 51) y 025–027 en el 52 | 5 s | One perfect dumbbell curl: from the arms straight down, both forearms curl up slowly with the elbows pinned at his sides until the dumbbells are in front of his shoulders. Use 024 as the **first frame** and 027 as the **last frame**. |
| 7 | **023** (`BG12-023_v3.png`) — la última repetición | 1 vez: plano 49 (8 s) | 10 s | He fights through the last rep: the dumbbells rise very slowly, his arms tremble, drops of sweat fly off his head. |
| 8 | **028** (`BG12-028_v1.png`) — se despide | 1 vez: plano 56 (3 s) | 3 s | He waves goodbye with his raised hand, side to side, twice. |

## Mejor sin animar

- **Los móviles con pantalla verde (018, 029–038):** si se mueven, el verde se deforma y luego cuesta meter la app.
- **004 (giro de cara) y 007 (la palma):** el giro y la flecha quedan mejor hechos en la edición.
- **Primeros planos con texto o con rótulos encima (012, 016, 019):** mejor quietos con un zoom suave en la edición.
