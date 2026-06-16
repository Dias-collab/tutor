@echo off
title English File - interactive textbook

if "%TUTOR_BACKEND%"=="" set TUTOR_BACKEND=ollama
if "%TUTOR_MODEL%"=="" set TUTOR_MODEL=llama3.1:8b

echo Starting English File textbook...
echo Backend: %TUTOR_BACKEND%

REM Start Ollama only when the local backend is selected.
if /I "%TUTOR_BACKEND%"=="ollama" (
  tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I "ollama.exe" >NUL
  if errorlevel 1 (
    echo Starting Ollama...
    start "" /B ollama serve
    timeout /t 3 /nobreak >NUL
  )
)

if /I "%TUTOR_BACKEND%"=="gemini" (
  if "%GEMINI_API_KEY%"=="" (
    echo WARNING: GEMINI_API_KEY is not set.
  ) else (
    echo Gemini backend enabled.
  )
)

echo Starting server...
start "EnglishFile server" /MIN python "%~dp0server.py"
timeout /t 3 /nobreak >NUL

start "" http://localhost:8000
echo Ready: http://localhost:8000
timeout /t 4 /nobreak >NUL
