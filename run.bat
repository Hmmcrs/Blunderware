@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.13 -m venv .venv
if not exist .venv\Scripts\python.exe (
  echo Python 3.13 is required. Install it from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist .venv\blunderware-ready (
  .venv\Scripts\python.exe -m pip install -r requirements.lock
  if errorlevel 1 (
    pause
    exit /b 1
  )
  type nul > .venv\blunderware-ready
)
if not exist engines\stockfish\stockfish-windows-x86-64-universal.exe (
  .venv\Scripts\python.exe scripts\engine.py
  if errorlevel 1 exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "chess_analyzer.py"
