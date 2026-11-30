@echo off
cd /d %~dp0
if not exist .venv\Scripts\streamlit.exe echo Run setup.bat first & exit /b 1
call .venv\Scripts\activate.bat
streamlit run app.py
