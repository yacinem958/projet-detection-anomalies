@echo off
rem ============================================================
rem  Lance l application de demonstration (double-clic suffit).
rem  Au premier lancement : installation automatique (2-5 min).
rem ============================================================
cd /d "%~dp0"
title Detection d anomalies - demo

if exist ".venv\Scripts\python.exe" goto run

echo.
echo Premier lancement : installation de l environnement (2 a 5 minutes)...
echo.
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python est introuvable sur cet ordinateur.
  echo Installez-le depuis https://www.python.org/downloads/
  echo en cochant "Add python.exe to PATH", puis relancez ce fichier.
  pause
  exit /b 1
)
%PY% -m venv .venv || goto error
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error

:run
if not exist "data\raw\realAWSCloudwatch" ".venv\Scripts\python.exe" scripts\download_nab.py
echo.
echo L application va s ouvrir dans le navigateur.
echo Pour l arreter : fermez cette fenetre.
echo.
".venv\Scripts\python.exe" -m streamlit run app\streamlit_app.py
goto end

:error
echo.
echo Une erreur est survenue pendant l installation (voir le message ci-dessus).

:end
pause
