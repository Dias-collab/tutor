@echo off
title English File - public HTTPS link

if "%TUTOR_BACKEND%"=="" set TUTOR_BACKEND=ollama
if "%TUTOR_MODEL%"=="" set TUTOR_MODEL=llama3.1:8b

echo Starting English File textbook + public tunnel...
echo Backend: %TUTOR_BACKEND%

if /I "%TUTOR_BACKEND%"=="ollama" (
  tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I "ollama.exe" >NUL
  if errorlevel 1 (
    start "" /B ollama serve
    timeout /t 3 /nobreak >NUL
  )
)

if /I "%TUTOR_BACKEND%"=="gemini" (
  if "%GEMINI_API_KEY%"=="" echo WARNING: GEMINI_API_KEY is not set.
)

start "EnglishFile server" /MIN python "%~dp0server.py"
timeout /t 3 /nobreak >NUL

echo.
echo === Public HTTPS link will appear below ===
echo Copy the https://...trycloudflare.com URL and open it in the browser.
echo Keep this window open while using the public link.
echo.
cloudflared tunnel --url http://localhost:8000
