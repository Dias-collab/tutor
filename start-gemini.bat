@echo off
title English File - Gemini backend

set TUTOR_BACKEND=gemini
if "%GEMINI_MODEL%"=="" set GEMINI_MODEL=gemini-2.5-flash

if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY is not set.
  echo Set it first:
  echo   set GEMINI_API_KEY=your_key_here
  echo.
  pause
  exit /b 1
)

call "%~dp0start.bat"
