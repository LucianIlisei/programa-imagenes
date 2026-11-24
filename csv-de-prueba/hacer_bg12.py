"""bg12: «You're Doing Bicep Curls Wrong» (Blue Gains, 4 min, con Symmetry), del guion del 24/11/2026.
Escribe escenas-bg12.csv (solo los planos con Blue; lo demás es de edición) y guion-bg12.csv (una fila por frase).
Estilo nuevo (0.16): Blue sobre crema, centrado, solo con lo que toca; el fondo, los textos, los gráficos y los rayos X,
en edición. El rojo, solo en los primeros planos que nombran el músculo (y solo cuando la voz lo nombra)."""
import csv
from pathlib import Path

AQUI = Path(__file__).resolve().parent
C = "tight close-up crop (the rest of his body is outside the picture) of "
DOS = "one black hexagonal dumbbell in each hand, each hand closed firmly around the middle of its handle"
# id, sección, vista, seg, escena_en, en_edicion, ejercicio, fase
PLANOS = [
    ("001", "gancho", "frontal", 1, f"standing straight and facing the viewer at the bottom of a dumbbell curl: both arms hang straight down at his sides, {DOS}, palms facing forward", "Secuencia 001-003 en bucle (curls). Calendario que pasa semanas.", "Dumbbell_Bicep_Curl", "0"),
    ("002", "gancho", "frontal", 1, f"standing straight and facing the viewer in the middle of a dumbbell curl: both elbows pinned to his sides and bent at ninety degrees, both forearms horizontal, {DOS}, palms facing up", "Secuencia 001-003", "Dumbbell_Bicep_Curl", "1"),
    ("003", "gancho", "frontal", 1, f"standing straight and facing the viewer at the top of a dumbbell curl: both elbows pinned to his sides, both forearms raised so the dumbbells are in front of his shoulders, {DOS}, palms facing his shoulders", "Secuencia 001-003", "Dumbbell_Bicep_Curl", "1"),
    ("004", "gancho", "tres_cuartos", 2, C + "his head and neck as he turns his head toward the viewer, seen slightly from the side", "Primer plano de la cara (giro)", "", ""),
    ("005", "gancho", "frontal", 3, C + "his upper arm from the front, the arm raised and flexed so the biceps bulges into a big round peak", "Zoom al brazo con rayos X; se iluminan la cabeza larga y la corta (edición)", "", ""),
    ("006", "gancho", "frontal", 2, f"standing and facing the viewer, holding his right forearm straight out in front of his chest with the elbow bent at ninety degrees and the hand open, the palm facing down toward the floor; his left arm relaxed at his side", "La mano gira (006 → 007) con una flecha curva", "", ""),
    ("007", "gancho", "frontal", 2, f"standing and facing the viewer, holding his right forearm straight out in front of his chest with the elbow bent at ninety degrees and the hand open, the palm turned up toward the ceiling; his left arm relaxed at his side", "La mano gira (006 → 007)", "", ""),
    ("008", "error 1: the swing", "lateral", 3, f"seen from the side, standing with his feet apart and his knees slightly bent, cheating a dumbbell curl: his whole torso leans far back and his hips push forward to swing {DOS} up toward his shoulders, his head tipping back", "1 · THE SWING. Estelas de movimiento", "", ""),
    ("009", "error 1: the swing", "lateral", 4, f"seen from the side, standing perfectly upright and still in the middle of a dumbbell curl: his elbow pinned to his side and bent at ninety degrees, his forearm exactly parallel to the floor, {DOS}", "Arco con la zona media en naranja «HARDEST». Pantalla partida: verde (009) / rojo (008)", "Dumbbell_Bicep_Curl", "1"),
    ("010", "error 2: half reps", "tres_cuartos", 3, "a preacher curl seen from a three-quarter angle, at the top of the movement: he sits at a preacher curl bench, the backs of both upper arms lying on its slanted black arm pad in front of his chest, both elbows bent so his forearms point up, holding a barbell up near his chin with both palms facing him", "2 · HALF REPS. Arco: solo la mitad de arriba", "Preacher_Curl", "1"),
    ("011", "error 2: half reps", "tres_cuartos", 3, "a preacher curl seen from a three-quarter angle, at the bottom of the movement: he sits at a preacher curl bench, the backs of both upper arms lying on its slanted black arm pad, both arms almost straight along the pad, holding a barbell low at the bottom edge of the pad with both palms facing up", "Tarjeta Sato et al. 2021. Para «dos Blue»: 010 y 011 lado a lado", "Preacher_Curl", "0"),
    ("012", "error 2: half reps", "tres_cuartos", 3, C + "his arms lying almost straight on the slanted black pad of a preacher curl bench, elbows not locked, both hands holding a barbell with the palms facing up", "Verde: «JUST LONG»", "", ""),
    ("013", "error 3: your wrist", "frontal", 3, C + "his upper arm and forearm as he curls a black hexagonal dumbbell and turns his palm up toward his shoulder, the biceps bulging", "3 · YOUR WRIST. Primer plano: la mano gira y el bíceps se marca", "", ""),
    ("014", "error 3: your wrist", "frontal", 2, f"standing and facing the viewer in the middle of a hammer curl: both elbows at his sides and bent at ninety degrees, {DOS}, both palms facing each other so the dumbbells point forward", "Pantalla partida en rojo (014 y 015): el antebrazo se enciende", "Hammer_Curls", "1"),
    ("015", "error 3: your wrist", "frontal", 2, f"standing and facing the viewer in the middle of a dumbbell curl, both forearms horizontal, {DOS}, both wrists bent sharply backward so the backs of his hands point toward his forearms and the dumbbells tip back toward him", "Pantalla partida en rojo (014 y 015)", "", ""),
    ("016", "error 3: your wrist", "frontal", 3, C + "his arm at the top of a dumbbell curl, the palm turned up and his little finger pointing at the ceiling, holding a black hexagonal dumbbell", "Verde: flecha del meñique «PINKY UP»", "", ""),
    ("017", "symmetry", "tres_cuartos", 4, "standing in front of a tall standing mirror with a simple frame, seen from a three-quarter angle from behind his shoulder, flexing one biceps; the mirror shows his reflection doing exactly the same flex", "Fondo de baño en edición. El reflejo, igual semana tras semana", "", ""),
    ("018", "symmetry", "frontal", 2, "standing and facing the viewer, holding up a smartphone with a plain green screen in one hand beside his shoulder and pointing at it with the other", "Pantalla verde: la app, las repeticiones y el peso suben semana a semana (colección: holds-phone-upright)", "", ""),
    ("019", "error 4: your elbows", "lateral", 3, f"seen from the side, curling a black hexagonal dumbbell the wrong way: his upper arm swings forward and up so his elbow is far in front of his chest, not at his side, his forearm pointing up; his other arm relaxed at his side", "4 · YOUR ELBOWS. Estela del codo; hombro delantero en rojo", "", ""),
    ("020", "error 4: your elbows", "lateral", 3, f"seen from the side, standing upright in the middle of a dumbbell curl with his elbow pinned tightly to his side and pointing straight down, his forearm curling up, {DOS}", "Verde: codo pegado al costado", "Dumbbell_Bicep_Curl", "1"),
    ("021", "error 4: your elbows", "tres_cuartos", 4, f"an incline dumbbell curl seen from above and slightly in front: he sits leaning back on an adjustable gym bench whose backrest is raised to a 45-degree incline, both arms hanging straight down toward the floor behind the line of his torso, {DOS}, palms facing forward", "Banco inclinado, cenital: el brazo cuelga por detrás", "", ""),
    ("022", "error 5: the burn", "frontal", 3, f"standing and facing the viewer with his shoulders slumped and his head down, tired, both hands open with the fingers spread, two black hexagonal dumbbells in the air just below his open hands, falling toward the floor", "5 · THE BURN. Llamas en el brazo; contador «10» y «+5 LEFT»", "", ""),
    ("023", "error 5: the burn", "frontal", 4, f"standing and facing the viewer, straining hard on the last rep of a dumbbell curl: both forearms halfway up and trembling, {DOS}, drops of sweat flying off his head and shoulders", "Llama de «STOP» a «START». «1–2 LEFT»", "Dumbbell_Bicep_Curl", "1"),
    ("024", "cierre", "frontal", 3, f"standing tall and facing the viewer, ready to curl: both arms straight down at his sides, {DOS}, palms facing forward", "«THE PERFECT REP» y la lista de ✓ a la derecha", "Dumbbell_Bicep_Curl", "0"),
    ("025", "cierre", "frontal", 1, f"standing tall and facing the viewer at the bottom of a dumbbell curl: both arms straight down at his sides, {DOS}, palms facing forward", "Secuencia 025-027 (contrapicado). Contador «8–15» y «1–2 LEFT»", "Dumbbell_Bicep_Curl", "0"),
    ("026", "cierre", "frontal", 1, f"seen from a low camera angle below him, standing tall in the middle of a dumbbell curl: both elbows pinned to his sides, both forearms horizontal, {DOS}, palms facing up", "Secuencia 025-027", "Dumbbell_Bicep_Curl", "1"),
    ("027", "cierre", "frontal", 1, f"standing tall and facing the viewer at the top of a dumbbell curl: both elbows pinned to his sides and pointing down, the forearms curled up so the dumbbells are just in front of his shoulders, {DOS}, palms facing his shoulders", "Secuencia 025-027", "Dumbbell_Bicep_Curl", "1"),
    ("028", "cierre", "frontal", 3, "standing tall and facing the viewer, waving goodbye with his right hand raised, his left arm relaxed at his side", "Pantalla final con dos vídeos", "", ""),
    # Symmetry, dinámico y con la colección (el creador, 24/11/2026): un cambio cada 2-3 s; las pantallas verdes del
    # móvil son para meter en edición la grabación real de la app (colección: coleccion/bg_coleccion_1131/ordenadas/otras/)
    ("029", "symmetry", "frontal", 2, "standing in front of a tall standing mirror, looking at his reflection, his arms relaxed at his sides", "El reflejo, igual semana tras semana (colección: stands-before-mirror)", "", ""),
    ("030", "symmetry", "lateral", 2, "standing in front of a tall wooden mirror, scratching his head with one hand as he stares at his unchanged reflection", "Duda delante del espejo (colección: stares-at-mirror)", "", ""),
    ("031", "symmetry", "frontal", 2, "standing and facing the viewer, holding a smartphone with a plain green screen out toward the viewer in one hand and giving a thumbs up with the other", "Pantalla verde: Symmetry con los números (registro de series). Rótulo «YOUR NUMBERS»", "", ""),
    ("032", "symmetry", "frontal", 3, "first-person view of his two blue hands holding a smartphone with a plain green screen, one thumb tapping the screen", "Subjetiva. Pantalla verde: grabación real de Symmetry apuntando una serie", "", ""),
    ("033", "symmetry", "frontal", 2, "close view of him from the chest up, holding a smartphone with a plain green screen beside his head and pointing at it with his other hand", "Pantalla verde: la app. Rótulo «NOT A CHEAP AI APP» hecho a mano", "", ""),
    ("034", "symmetry", "frontal", 3, "two scientists in white lab coats with round glasses, standing apart and writing in notebooks", "El equipo detrás de la app: «50+ PEOPLE» (colección: two-scientists)", "", ""),
    ("035", "symmetry", "frontal", 2, "standing and facing the viewer, holding up a smartphone with a plain green screen in one hand and pointing at it with the other", "Pantalla verde: la ficha de la app. Rótulos «3M+» y cinco estrellas «4.9»", "", ""),
    ("036", "symmetry", "frontal", 2, "first-person view of his two blue hands holding a smartphone with a plain green screen, both thumbs resting at its sides", "Subjetiva. Pantalla verde: la app (valoración, estrellas)", "", ""),
    ("037", "symmetry", "frontal", 3, "first-person view of his two blue hands holding a smartphone with a plain green screen, one thumb hovering over it", "Subjetiva. Pantalla verde: gráfico real de la app, la línea de repeticiones sube", "", ""),
    ("038", "symmetry", "frontal", 3, "close view of him from the waist up, holding a smartphone with a plain green screen out toward the viewer and pointing at it with his other hand", "Pantalla verde: la app. «FREE · LINK BELOW» y el código QR", "", ""),
]
# frase de la voz → planos (vacío = gráfico de edición)
GUION = [
    ("You curl every single week, and your arms still look exactly the same.", ["001", "002", "003"], 4),
    ("Here's what nobody tells you. Your biceps isn't one muscle doing one job.", ["004", "005"], 4),
    ("It has two heads, it crosses two joints, and it doesn't just bend your elbow. It also turns your palm up.", ["006", "007"], 6),
    ("Miss any of that, and other muscles steal the work.", [], 3),
    ("Here are the five curl mistakes keeping your arms small.", [], 3),
    ("And the last one is the opposite of what almost everyone in the gym does.", [], 4),
    ("Mistake one. The swing.", [], 2),
    ("Heavy dumbbells, lean back, and throw them up with your hips.", ["008"], 3),
    ("But the hardest part of a curl is the middle, when your forearm is parallel to the floor. That's exactly the part the swing skips.", ["009"], 7),
    ("Drop the weight until your body stays still. If your torso moves, it's too heavy.", ["009", "008"], 5),
    ("Mistake two. Half reps.", [], 2),
    ("Most people never let the arm go long, because the bottom feels hard. But the bottom is where the growth is.", ["010"], 7),
    ("In a 2021 study, beginners trained one arm on a preacher bench for five weeks.", ["011"], 5),
    ("One group only did the bottom half of the curl. The other, only the top half.", ["011", "010"], 5),
    ("The bottom group grew their arm about 9%. The top group, about 3%.", [], 5),
    ("So let your arm get almost straight on every rep. Not locked. Just long.", ["012"], 5),
    ("Mistake three. Your wrist.", [], 2),
    ("Your biceps has a second job: it turns your palm up.", ["013"], 3),
    ("Curl with your palms facing each other, or your wrists bent back, and your forearms take over.", ["014", "015"], 5),
    ("So turn your palm up as you lift, and at the top, point your little finger at the ceiling.", ["016"], 5),
    ("Now, here's the problem. A few percent of growth is invisible in the mirror from one week to the next.", ["004", "029", "030"], 7),
    ("Your numbers aren't. That's why I log every set in Symmetry, the free app we made.", ["031", "032"], 5),
    ("And no, it's not some cheap AI app. A team of over 50 people builds it.", ["033", "034"], 5),
    ("Over 3 million people use it, and it's rated 4.9 stars.", ["035", "036"], 4),
    ("If your reps or your weight go up week after week, your arms are growing, even when the mirror says nothing. The link is in the description.", ["037", "017", "018", "038"], 8),
    ("Mistake four. Your elbows.", [], 2),
    ("Watch anyone curl, and their elbows drift forward as the weight comes up. That's your front delts joining in.", ["019"], 6),
    ("And the long head of your biceps starts above your shoulder. When your elbows come forward, it does less.", ["005"], 6),
    ("Keep your elbows at your sides. That's why incline curls work so well. Your arm hangs behind you, and your shoulders can't help.", ["020", "021"], 8),
    ("Mistake five. The one almost everyone gets backwards.", [], 3),
    ("You stop when it starts to burn, with five easy reps left.", ["022"], 4),
    ("In 2024, researchers pulled together 55 studies. The closer people trained to failure, the more muscle they built.", [], 6),
    ("But strength didn't care. That's why so many people get stronger every month, and their arms never change.", [], 6),
    ("The burn isn't the signal to stop. It's where the set starts working. Stop when one or two more clean reps would be impossible.", ["023"], 8),
    ("So here's the whole fix in one rep.", ["024"], 2),
    ("Palm up. Elbows at your sides. Arm almost straight at the bottom. No swing.", ["024"], 5),
    ("Curl up, pinky to the ceiling, and control the way down. Eight to fifteen reps, close to failure.", ["025", "026", "027"], 6),
    ("Which mistake were you making? Tell me in the comments.", [], 3),
    ("Train smart. I'll see you in the next one.", ["028"], 3),
]

with open(AQUI / "escenas-bg12.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "seccion", "modo", "fondo_hex", "seg", "escena_en", "en_edicion", "vista", "ejercicio", "fase",
                "zona_roja", "posicion", "fondo"])
    for n, sec, vista, seg, texto, edicion, ejercicio, fase in PLANOS:
        w.writerow([f"BG12-{n}", sec, "ejercicio" if ejercicio else "personaje", "#F3E7D1", seg, texto, edicion, vista,
                    ejercicio, fase, "", "", ""])
with open(AQUI / "guion-bg12.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["plano", "id", "tipo", "imagen", "audio", "seg"])
    plano = 0
    for voz, ids, seg in GUION:
        if not ids:
            plano += 1
            w.writerow([plano, "", "Gráfico", "En edición (ver el guion)", f"NARRATOR: {voz}", seg])
            continue
        for k, i in enumerate(ids):
            plano += 1
            reparto = round(seg / len(ids), 1)
            w.writerow([plano, f"BG12-{i}", "Ilustración", "", f"NARRATOR: {voz}" if k == 0 else "", reparto])
print(len(PLANOS), "ilustraciones;", plano, "planos en el guion")
