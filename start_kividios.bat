@echo off
cd /d "%~dp0"
echo Starte Ki Vidios auf http://localhost:8787
"..\.venv_video\Scripts\python.exe" backend\server.py
pause
