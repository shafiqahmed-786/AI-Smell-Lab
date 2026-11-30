#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv || python -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/download_data.py
.venv/bin/python scripts/validate_data.py
.venv/bin/python scripts/preprocess_data.py
if [ ! -f models/nose_classifier.joblib ]; then .venv/bin/python train_nose.py; fi
if [ ! -f models/smell_model/smell_baseline.joblib ]; then .venv/bin/python train_smell_model.py; fi
.venv/bin/python test_app.py
echo "Setup complete. Run ./run.sh to start the app."
