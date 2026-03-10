@echo off
:: Script silencioso para Task Scheduler (sin ventana interactiva)
cd /d "%~dp0"
.venv\Scripts\python.exe main.py --keywords python,react,flutter,fullstack,developer,node,typescript --pages 2
