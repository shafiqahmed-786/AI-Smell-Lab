@echo off
cd /d %~dp0
python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
python scripts\download_data.py
python scripts\validate_data.py
python scripts\preprocess_data.py
if not exist models\nose_classifier.joblib python train_nose.py
if not exist models\smell_model\smell_baseline.joblib python train_smell_model.py
python test_app.py
echo Setup complete. Run run.bat to start the app.
