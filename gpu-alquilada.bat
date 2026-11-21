@echo off
setlocal
cd /d "%~dp0"
title Grafica alquilada - Imagenes-Lucian
echo.
echo  GRAFICA ALQUILADA: prepara ComfyUI alli y conecta este portatil (Imagenes-Lucian 0.13.2)
echo  Necesitas los datos de "SSH over exposed TCP" de RunPod (o los de SSH de Vast.ai):
echo  la IP y el puerto. La clave SSH tiene que estar ya puesta en RunPod (mira el LEEME).
echo.
set /p IP=IP del servidor:
set /p PUERTO=Puerto SSH:
set COMFY=18188
set /p COMFY=Puerto de ComfyUI por dentro [Intro = 18188, el de la plantilla de RunPod; en otras, 8188]:
set CARPETA=
set /p CARPETA=Carpeta de modelos de ComfyUI en el servidor [Intro = la busca sola]:
set SSHOPC=-o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30

echo.
echo  1/3 Copio el script de descarga al servidor...
scp %SSHOPC% -P %PUERTO% "herramientas\gpu_alquilada\bajar_modelos.py" root@%IP%:/tmp/bajar_modelos.py
if errorlevel 1 goto fallo

echo.
echo  2/3 Descargo los modelos en el servidor (unos 52 GB; en el centro de datos, pocos minutos)...
ssh %SSHOPC% -p %PUERTO% root@%IP% "python3 /tmp/bajar_modelos.py %CARPETA%"
if errorlevel 1 goto fallo

echo.
echo  3/3 Tunel abierto. Ahora, en la web: Ajustes - ComfyUI - pon  http://127.0.0.1:8189  y guarda.
echo      Deja ESTA ventana abierta mientras generas. Para desconectar, cierrala.
echo      Al terminar, vuelve a poner http://127.0.0.1:8188 en Ajustes y APAGA la grafica en RunPod (si no, se sigue pagando).
ssh %SSHOPC% -N -L 8189:127.0.0.1:%COMFY% -p %PUERTO% root@%IP%
goto fin

:fallo
echo.
echo  Algo ha fallado: mira el mensaje de arriba. Si se corto la descarga, vuelve a abrir este archivo: sigue por donde iba.

:fin
echo.
pause
