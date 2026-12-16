@echo off
cd /d "%~dp0"
set "PY=python"
set "PYW=pythonw"
python --version >nul 2>nul
if errorlevel 1 (
    py --version >nul 2>nul
    if errorlevel 1 (
        echo Python is not installed. Install Python 3.13 from the Microsoft Store and run this again.
        pause
        exit /b 1
    )
    set "PY=py"
    set "PYW=pyw"
)
%PY% -c "import PIL" >nul 2>nul
if errorlevel 1 (
    echo Installing dependencies...
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        pause
        exit /b 1
    )
)
start "" %PYW% diners.py
