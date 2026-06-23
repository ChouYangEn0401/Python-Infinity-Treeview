@echo off
if "%VIRTUAL_ENV%"=="" (
    echo Warning: You are not in a virtual environment. Activate your venv first.
    exit /b 1
)
"%VIRTUAL_ENV%\Scripts\python.exe" -m pip install --upgrade pip build setuptools wheel
"%VIRTUAL_ENV%\Scripts\python.exe" -m build
echo Done!
