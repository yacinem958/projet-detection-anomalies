"""
Téléchargement des séries AWS CloudWatch du Numenta Anomaly Benchmark (NAB).

Source : https://github.com/numenta/NAB (licence AGPL-3.0 pour le code,
les données sont publiques). On ne récupère que le sous-dossier
realAWSCloudwatch + les fichiers de labels, ça suffit pour le projet.

Usage :
    python scripts/download_nab.py
"""

import json
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/numenta/NAB/master"
CATEGORY = "realAWSCloudwatch"

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / CATEGORY
LABEL_DIR = ROOT / "data" / "labels"


def fetch(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"  déjà présent : {dest.name}")
        return
    print(f"  téléchargement : {dest.name}")
    with urllib.request.urlopen(url, timeout=30) as resp:
        dest.write_bytes(resp.read())


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    LABEL_DIR.mkdir(parents=True, exist_ok=True)

    print("Labels NAB...")
    for name in ("combined_windows.json", "combined_labels.json"):
        fetch(f"{BASE_URL}/labels/{name}", LABEL_DIR / name)

    # La liste des fichiers est déduite du fichier de labels, ça évite
    # de devoir maintenir une liste à la main.
    windows = json.loads((LABEL_DIR / "combined_windows.json").read_text())
    files = sorted(k for k in windows if k.startswith(CATEGORY + "/"))

    print(f"{len(files)} séries {CATEGORY}...")
    for rel in files:
        fetch(f"{BASE_URL}/data/{rel}", RAW_DIR / Path(rel).name)

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
