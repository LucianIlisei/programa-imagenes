@echo off
setlocal
cd /d "%~dp0"
title 21 Days In - Programa de imagenes
if exist "abrir-galeria.bat" del /q "abrir-galeria.bat" >nul 2>nul
if not exist ".venv\Scripts\python.exe" (
  call "%~dp0instalar.bat" auto
  if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -c "import PIL" >nul 2>nul
if errorlevel 1 (
  call "%~dp0instalar.bat" auto
  if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" "%~dp0imagenes.py" %*
if errorlevel 1 pause
