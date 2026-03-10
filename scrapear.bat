@echo off
title Auto Find Job - Scrapear Ofertas
cd /d "%~dp0"
echo.
echo ========================================
echo   Scrapeando ofertas de los 6 portales
echo   Keywords: python, react, flutter, fullstack, developer, node, typescript
echo ========================================
echo.
.venv\Scripts\python.exe main.py --keywords python,react,flutter,fullstack,developer,node,typescript --pages 2
echo.
echo ========================================
echo   Scraping terminado. Mostrando TOP ofertas...
echo ========================================
echo.
.venv\Scripts\python.exe main.py --report --min-score 40
echo.
pause
