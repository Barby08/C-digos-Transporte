@echo off
REM Lanzador de la actualizacion mensual Marine (equivalente al .bat de Vida).
REM Uso: run_actualizacion_marine.bat 202610 [--ant 202609] [--desde 2] [--sin-sql]
REM Tambien sirve como accion del Programador de Tareas de Windows.

set PYTHON_EXE=python
cd /d "%~dp0"

if not exist logs mkdir logs
set LOGFILE=logs\marine_%1_%date:~-4,4%%date:~-7,2%%date:~-10,2%.log

"%PYTHON_EXE%" run_actualizacion_marine.py %* >> "%LOGFILE%" 2>&1
echo Codigo de salida: %ERRORLEVEL% >> "%LOGFILE%"
exit /b %ERRORLEVEL%
