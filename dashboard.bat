@echo off
title Auto Find Job - Dashboard
cd /d "%~dp0"
echo.
echo  Abriendo dashboard en http://localhost:5000
echo  Presiona Ctrl+C para cerrar
echo.
start http://localhost:5000
.venv\Scripts\python.exe dashboard.py
