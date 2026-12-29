@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "HERE=%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONDONTWRITEBYTECODE=1"
if not exist "%HERE%runtime\python\python.exe" (
  echo [render] runtime\python\python.exe not found. Please extract the whole skill package again.
  exit /b 4
)
"%HERE%runtime\python\python.exe" -X utf8 -u "%HERE%scripts\main.py" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
