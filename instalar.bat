@echo off
setlocal
cd /d "%~dp0"
echo.
echo  Programa de imagenes de 21 Days In - instalacion
echo.
where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py -3"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo  No encuentro Python. Instalalo desde https://www.python.org/downloads/
    echo  y marca "Add python.exe to PATH" durante la instalacion. Luego vuelve a abrir imagenes.bat.
    pause
    exit /b 1
  )
  set "PY=python"
)
if not exist ".venv\Scripts\python.exe" (
  echo  Creando el entorno .venv ...
  %PY% -m venv .venv
  if errorlevel 1 ( echo  No he podido crear .venv & pause & exit /b 1 )
)
echo  Instalando o actualizando lo necesario (puede tardar un minuto) ...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt
if errorlevel 1 ( echo  Ha fallado la instalacion & pause & exit /b 1 )
echo.
echo  Listo.
if /i not "%~1"=="auto" (
  echo  Abre el programa con doble clic en imagenes.bat
  pause
)
exit /b 0
