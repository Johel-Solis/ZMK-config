@echo off
rem Sin argumentos: pregunta los datos de un teclado nuevo.
rem Con argumentos: los pasa al generador, por ejemplo: CREAR-TECLADO.cmd generar
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\listo" (
  echo Preparando el generador por primera vez...
  python -m venv .venv || goto :error
  ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt || goto :error
  echo listo> ".venv\listo"
)
if "%~1"=="" (
  ".venv\Scripts\python.exe" -m generador nuevo
  pause
) else (
  ".venv\Scripts\python.exe" -m generador %*
)
exit /b %errorlevel%

:error
echo No se pudo preparar el generador. Comprueba que Python este instalado y que haya conexion a Internet.
pause
exit /b 1
