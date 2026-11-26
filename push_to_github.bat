@echo off
title Push CrimeGraph AI to GitHub
echo ==============================================================
echo   PUSHING CRIMEGRAPH AI TO GITHUB
echo   Repository: https://github.com/LEELAKRISHNA12345/crime-graph-ai-2.git
echo ==============================================================
echo.
cd /d "%~dp0"
set "PATH=%~dp0.tools\git\cmd;%PATH%"

git remote set-url origin https://github.com/LEELAKRISHNA12345/crime-graph-ai-2.git
git branch -M main
git push -u origin main

echo.
if %ERRORLEVEL% equ 0 (
    echo ==============================================================
    echo   SUCCESSFULLY PUSHED TO GITHUB!
    echo ==============================================================
) else (
    echo.
    echo If authentication was requested:
    echo 1. Generate a GitHub Personal Access Token (PAT) with 'repo' scope at:
    echo    https://github.com/settings/tokens
    echo 2. When prompted for password, paste your GitHub Personal Access Token (PAT).
)
echo.
pause
