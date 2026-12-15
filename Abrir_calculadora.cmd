@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m streamlit run app.py
) else if exist "%USERPROFILE%\anaconda3\python.exe" (
    "%USERPROFILE%\anaconda3\python.exe" -m streamlit run app.py
) else (
    python -m streamlit run app.py
)
if errorlevel 1 (
    echo Consulta el README para instalar las dependencias.
    pause
    exit /b 1
)
