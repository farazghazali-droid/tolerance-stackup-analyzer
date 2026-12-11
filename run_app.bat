@echo off
rem Double-click to start the Tolerance Stack-up Analyzer on this computer.
rem Needs Python (python.org). Your CSV never leaves this PC.
cd /d "%~dp0"
python -m pip install --quiet -r requirements.txt
python -m streamlit run app.py
pause
