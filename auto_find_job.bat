@echo off
title Auto Find Job - Automatizacion Completa
cd /d "%~dp0"
echo.
echo  ============================================
echo     Auto Find Job - Pipeline Completo
echo     %date% %time:~0,5%
echo  ============================================
echo.

echo  [1/3] Scrapeando 6 portales (LinkedIn + LATAM)...
echo  Keywords: python, react, flutter, fullstack, developer, node, typescript
echo.
.venv\Scripts\python.exe main.py --keywords python,react,flutter,fullstack,developer,node,typescript --pages 2
echo.

echo  [2/3] Generando reporte TOP ofertas...
echo.
.venv\Scripts\python.exe main.py --report --min-score 40
echo.

echo  [3/3] Abriendo dashboard visual...
echo.
start http://localhost:5000
.venv\Scripts\python.exe dashboard.py

pause
