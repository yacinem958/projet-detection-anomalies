#!/usr/bin/env bash
# Lance l'application de démonstration (macOS / Linux) : ./lancer_demo.sh
# Au premier lancement, l'environnement est installé automatiquement (2-5 min).
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "Premier lancement : installation de l'environnement (2 à 5 minutes)..."
  command -v python3 >/dev/null || { echo "Python 3 introuvable : https://www.python.org/downloads/"; exit 1; }
  python3 -m venv .venv
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt
fi

[ -d data/raw/realAWSCloudwatch ] || .venv/bin/python scripts/download_nab.py
.venv/bin/python -m streamlit run app/streamlit_app.py
