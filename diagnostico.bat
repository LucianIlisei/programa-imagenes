@echo off
cd /d "%~dp0"
echo.
echo  Comprobando el SDK de Gemini (no gasta nada)...
echo.
".venv\Scripts\python.exe" diagnostico.py
echo.
echo  Listo: el resultado esta en diagnostico.txt. Ya puedes cerrar esta ventana.
pause
