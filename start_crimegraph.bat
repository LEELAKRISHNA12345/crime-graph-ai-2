@echo off
title CrimeGraph AI — Version 2 Rebuild Launcher
echo ===================================================
echo   CRIMEGRAPH AI (VERSION 2 REBUILD)
echo   Autonomous Multimodal Intelligence Platform
echo ===================================================
echo.
echo Starting backend server on http://localhost:8000 ...
cd /d "%~dp0"
start "" http://localhost:8000/
python rebuild/run_backend.py
pause
