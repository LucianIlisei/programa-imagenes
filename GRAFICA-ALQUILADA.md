# Probar Qwen-Image-Edit en una gráfica alquilada (3 horas)

El programa se queda en tu portátil; en la gráfica alquilada solo va ComfyUI. Tu portátil se conecta a ella por un **túnel SSH**: para el programa es como si ComfyUI estuviera en tu ordenador (`http://127.0.0.1:8189`) y no queda abierto a internet.

## Antes de alquilar (gratis, una sola vez)

1. **Crea tu clave SSH** (tu llave para entrar en la gráfica). En una ventana de PowerShell:
   ```
   ssh-keygen -t ed25519
   ```
   Pulsa Intro en todo (o pon una contraseña si quieres). Se crea `C:\Users\lucia\.ssh\id_ed25519.pub`.
2. Abre ese archivo `.pub` con el Bloc de notas, copia la línea entera y pégala en **RunPod → Settings → SSH Public Keys** (en Vast.ai: **Account → SSH Keys**). La clave privada (`id_ed25519`, sin `.pub`) no se la des a nadie.

## Alquilar

- **RunPod → Pods → Deploy**, plantilla de **ComfyUI** (la oficial o «ComfyUI» de la comunidad, con ComfyUI reciente).
- Gráfica: **L40S de 48 GB** (unos 0,8 $/hora): Qwen y el juez caben a la vez. Una RTX 4090 de 24 GB también sirve, algo más justa.
- Disco del pod: **al menos 50 GB** (desde la 0.15.6 solo se baja Qwen, unos 32 GB; con `--con-juez` y `--con-flux` en `bajar_modelos.py`, también el juez visual y FLUX, unos 52 GB en total). En un pod nuevo el disco empieza vacío y hay que bajarlo todo otra vez.
- La plantilla oficial de ComfyUI de RunPod pide dos contraseñas en **Set overrides → Environment variables**: `COMFYUI_PASSWORD` y `FILEBROWSER_PASSWORD`, **de 12 caracteres o más** (con menos, no arranca ComfyUI). Inventa dos, distintas, y no las compartas.
- Cuando arranque, en **Connect** copia los datos de **«SSH over exposed TCP»**: la IP y el puerto (por ejemplo `ssh root@213.x.x.x -p 22045`). **Si reinicias o editas el pod, el puerto cambia:** vuelve a mirarlo.

## Conectar (doble clic)

1. Doble clic en **`gpu-alquilada.bat`** (en la carpeta del programa). Te pide la IP y el puerto de SSH; en el de ComfyUI pulsa Intro (**18188**: en la plantilla de RunPod, el 8188 es la puerta con contraseña y ComfyUI está por dentro en el 18188).
2. Copia el script a la gráfica y **descarga allí los modelos** (Qwen, su acelerador, el juez y FLUX para comparar), comprobando que llegan bien. Si se corta, vuelve a abrirlo: sigue por donde iba.
3. Deja **abierto el túnel**: esa ventana tiene que quedarse abierta mientras generas.
4. En la web: **Ajustes → ComfyUI** → en «Dirección» pon `http://127.0.0.1:8189`, pulsa **Comprobar** (tiene que decir que responde) y guarda los ajustes. En el episodio ya no saldrá «ComfyUI no responde».
5. Para comprobar que está todo (sin generar), en otra ventana: `.venv\Scripts\python herramientas\comprobar_qwen.py http://127.0.0.1:8189` (o pídeselo a Claude).

## Las 3 horas

| Tiempo | Qué | Cómo |
|---|---|---|
| 0:00–0:20 | Alquilar, conectar y comprobar | lo de arriba |
| 0:20–1:00 | Las 4 que más fallaban | **qw02** ya está creado: pulsa **Generar**. Después, **Añadir episodio** con `csv-de-prueba\escenas-qwen02.csv` y el estilo **«con Qwen-Image-Edit (calidad completa)»** (40 pasos, más lento) y compara |
| 1:00–2:00 | Las mismas 10 de bg09 | **Añadir episodio** con `csv-de-prueba\escenas-comparar-bg09.csv` y el estilo **«con Qwen-Image-Edit»**; compara con bg09 (FLUX) |
| 2:00–3:00 | Retocar y decidir | **Arreglar una zona** (también con Qwen), regenerar las que fallen y decidir si vale la pena para el vídeo |

Los estilos de Qwen hacen **2 candidatas** por escena (qw02, 1).

## Dos episodios enteros en 2 horas (modo rápido, 0.13.5)

Medido en la A40 (bg10, 21/11/2026): **31 s por imagen** con 8 pasos (más 14 s del juez visual, que ya no se usa). Dos episodios de ~160 planos con 8 pasos en la A40 son unas 3 horas. Para que quepan en 2:

1. Alquila una **L40S** (48 GB): cabe todo como en la A40 y su chip es unas 2 veces más rápido. **No una RTX 4090 ni una 5090**: con menos de 40 GB de tarjeta (y menos de 64 GB de RAM) el programa vacía la memoria en cada imagen y se pierde lo ganado. Si no hay L40S libres, una H100 (más cara) también vale.
2. Al empezar, genera los mismos 5 planos con el estilo **«con Qwen-Image-Edit (rápido, 4 pasos)»** y con **«con Qwen-Image-Edit»** (8 pasos) y compáralos. Mira también los segundos por imagen (en el `.json` de cada imagen, «segundos»).
3. Si con 4 pasos se ve igual, los dos episodios con el estilo rápido (calculado: ~9 s por imagen en la L40S, unos 50 minutos para los dos; con 8 pasos, ~14 s y 1 h 15 min; sin medir).

Ten **los dos CSV listos antes de alquilar**: la gráfica cobra por hora aunque espere.

## Al terminar

1. En la web, **Ajustes → ComfyUI** → vuelve a poner `http://127.0.0.1:8188` (el de tu portátil).
2. Cierra la ventana del túnel.
3. **Apaga (Stop) o borra (Terminate) el pod en RunPod.** Si no, se sigue pagando, también el disco.
