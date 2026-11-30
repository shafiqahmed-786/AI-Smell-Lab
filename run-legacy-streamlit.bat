@echo off
cd /d %~dp0
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
python -m smell_lab.cli verify
streamlit run app.py
