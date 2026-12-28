@echo off
cd /d "%~dp0"
chcp 65001 >nul
where py >nul 2>&1
if errorlevel 1 (set "PYTHON=python") else (set "PYTHON=py -3")
%PYTHON% -c "import sys;sys.exit(sys.version_info < (3,10))"
if errorlevel 1 (
  echo Installez Python 3.10 ou plus recent depuis python.org.
  pause
  exit /b 1
)
echo 1. Assistant local avec Ollama
echo 2. Simulation sans modele
echo 3. Tests automatiques
echo 4. Evaluation locale sur huit cas
echo 5. Verification du premier appel avec Ollama
echo 6. Assistant local en lecture seule
choice /c 123456 /n /m "Choisissez de 1 a 6 : "
set "selection=%errorlevel%"
if "%selection%"=="1" %PYTHON% app.py
if "%selection%"=="2" %PYTHON% app.py --demo
if "%selection%"=="3" %PYTHON% -m unittest discover -v
if "%selection%"=="4" %PYTHON% evaluer.py
if "%selection%"=="5" %PYTHON% evaluer.py --smoke
if "%selection%"=="6" %PYTHON% app.py --readonly
pause
