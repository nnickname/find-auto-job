@echo off
title Auto Find Job - Reporte
cd /d "%~dp0"
.venv\Scripts\python.exe main.py --report --min-score 30
pause
