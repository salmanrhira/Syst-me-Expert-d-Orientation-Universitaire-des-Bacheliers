@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ==============================================================================
echo   Systeme Expert d'Orientation Universitaire Post-Bac (Maroc)
echo ==============================================================================
echo.

REM 1. Verification de Python (python ou py -3)
set "PY_CMD="
where python >nul 2>&1
if %ERRORLEVEL%==0 (
    set "PY_CMD=python"
) else (
    where py >nul 2>&1
    if %ERRORLEVEL%==0 set "PY_CMD=py -3"
)

if "%PY_CMD%"=="" (
    echo [ERREUR] Python 3.10+ est introuvable dans le PATH.
    echo Installez Python depuis https://www.python.org/downloads/ et cochez "Add Python to PATH".
    pause
    exit /b 1
)

REM 2. Verification / installation des dependances Python
%PY_CMD% -c "import streamlit, pandas, altair" >nul 2>&1
if not %ERRORLEVEL%==0 (
    echo [INFO] Installation des dependances requises depuis requirements.txt...
    %PY_CMD% -m pip install -r requirements.txt
    if not %ERRORLEVEL%==0 (
        echo [ERREUR] Echec de l'installation des dependances Python.
        pause
        exit /b 1
    )
)

REM 3. Verification de SWI-Prolog
where swipl >nul 2>&1
if not %ERRORLEVEL%==0 (
    if exist "C:\Program Files\swipl\bin\swipl.exe" (
        set "PATH=C:\Program Files\swipl\bin;%PATH%"
    ) else if exist "C:\Program Files (x86)\swipl\bin\swipl.exe" (
        set "PATH=C:\Program Files (x86)\swipl\bin;%PATH%"
    ) else if exist "%LOCALAPPDATA%\Programs\swipl\bin\swipl.exe" (
        set "PATH=%LOCALAPPDATA%\Programs\swipl\bin;%PATH%"
    ) else (
        echo [ERREUR] SWI-Prolog est introuvable.
        echo Installez SWI-Prolog depuis https://www.swi-prolog.org/download/stable
        echo puis ajoutez son dossier "bin" au PATH Windows.
        pause
        exit /b 1
    )
)

REM 4. Regeneration automatique de knowledge_base.pl si absent
if not exist "knowledge_base.pl" (
    echo [INFO] Generation de knowledge_base.pl depuis formations.csv...
    %PY_CMD% build_kb.py
    if not %ERRORLEVEL%==0 (
        echo [ERREUR] Echec de la generation de knowledge_base.pl.
        pause
        exit /b 1
    )
)

echo [OK] Python et SWI-Prolog detectes. Lancement de l'interface Streamlit...
echo.
%PY_CMD% -m streamlit run app.py
if not %ERRORLEVEL%==0 (
    echo.
    echo [ERREUR] L'application s'est arretee avec le code d'erreur %ERRORLEVEL%.
    pause
    exit /b 1
)
