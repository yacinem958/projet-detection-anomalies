# Détection intelligente d'anomalies — supervision d'infrastructure IT

Projet d'ingénierie de 4e année, ECAM-EPMI, 2026-2027 (projet n°18, encadrant : R. Sasportas).

On cherche à repérer automatiquement les comportements anormaux de serveurs (pics de CPU, chutes de
trafic, changements de régime) à partir de métriques collectées toutes les 5 minutes par AWS CloudWatch.
Sept méthodes sont comparées, des statistiques glissantes à un autoencodeur, sur les 17 séries
`realAWSCloudwatch` du [Numenta Anomaly Benchmark](https://github.com/numenta/NAB). Une application
Streamlit permet de les tester.

![Exemple de détection](results/figures/07_exemple_rds_cpu.png)

## Résultats en bref

À **budget d'alarmes égal** (chaque méthode a droit à 1 alarme par jour et par série en moyenne ;
le seuil est fixé sans regarder les labels) :

| Méthode | Précision | Rappel | F1 | Anomalies détectées |
|---|---|---|---|---|
| Z-score glissant | 0,23 | 0,77 | 0,35 | 23 / 30 |
| IQR glissant | 0,16 | 0,40 | 0,23 | 12 / 30 |
| Isolation Forest | 0,25 | 0,63 | 0,36 | 19 / 30 |
| LOF | 0,15 | 0,57 | 0,24 | 17 / 30 |
| Autoencodeur | 0,22 | 0,77 | 0,34 | 23 / 30 |
| Isolation Forest réentraîné *(amélioration)* | 0,27 | 0,63 | 0,37 | 19 / 30 |
| **Ensemble médiane** *(amélioration)* | **0,31** | **0,83** | **0,45** | **25 / 30** |
| *Hasard (même nombre d'alarmes)* | *0,11* | *0,52* | *0,18* | — |

Ce que j'en retiens pour l'instant :

- un simple **z-score glissant** fait aussi bien que la plupart des méthodes de ML, pour un coût de
  calcul des centaines de fois plus faible ;
- les modèles ML appris une seule fois se trompent surtout **après un changement de régime**. Le
  réentraîner chaque jour corrige une partie du problème ;
- la majorité des fausses alarmes sont des **pics isolés** que les labels NAB ne considèrent pas comme anormaux ;
- combiner trois méthodes de familles différentes (il faut l'accord de 2 sur 3) donne le meilleur
  compromis. Ce résultat reste à confirmer sur d'autres données (voir `docs/journal.md`).

## Structure du dépôt

```
├── app/
│   ├── streamlit_app.py      application de démonstration
│   └── about.md              texte de l'onglet « À propos »
├── data/                     (créé par le script de téléchargement, non versionné)
├── docs/
│   ├── gestion_projet.md     Gantt, jalons, backlog, risques
│   ├── plan_rapport.md       plan du rapport final
│   ├── etat_de_l_art.md      notes de lecture + bibliographie
│   ├── journal.md            journal de bord (décisions, essais ratés)
│   ├── planning.csv          source du Gantt
│   └── gantt.png
├── notebooks/
│   ├── 01_exploration.ipynb  exploration et préparation des données
│   └── 02_experiences.ipynb  comparaison des méthodes, analyse des faux positifs
├── results/                  tableaux CSV et figures produits par le benchmark
├── scripts/
│   ├── download_nab.py       téléchargement des données
│   ├── run_benchmark.py      benchmark complet → results/
│   └── make_gantt.py         génération du Gantt
├── src/anomaly/
│   ├── data.py               chargement des séries et des labels
│   ├── features.py           prétraitement et features (toutes causales)
│   ├── detectors.py          les 7 méthodes
│   ├── evaluation.py         métriques point par point et par événement, faux positifs
│   ├── calibration.py        calibration des seuils par budget d'alarmes
│   └── plots.py              figures matplotlib
├── tests/                    tests unitaires (évaluation, features)
└── requirements.txt
```

## Installation

Python 3.10 ou plus récent (développé avec 3.15).

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
python scripts/download_nab.py        # ~2 Mo, données + labels NAB
```

## Utilisation

```bash
# lancer l'application
streamlit run app/streamlit_app.py

# refaire tout le benchmark (≈ 4 min) : tableaux + figures dans results/
python scripts/run_benchmark.py

# tests
python -m pytest tests/
```

Les notebooks s'ouvrent avec `jupyter notebook notebooks/`. Le notebook 02 relit les scores
sauvegardés par le benchmark : il faut lancer `run_benchmark.py` une fois avant.

## Méthodologie

**Données.** 17 séries, pas de 5 minutes, 4 à 17 jours chacune, 31 anomalies labellisées à la main
par Numenta, regroupées en 30 fenêtres. Une détection n'importe où dans la fenêtre compte comme correcte.

**Apprentissage.** Comme dans le NAB, les 15 premiers % de chaque série servent de période
d'apprentissage et ne sont pas évalués. Les méthodes ML n'apprennent que sur cette période
(sauf la version réentraînée, qui réapprend chaque jour sur les 2 derniers jours, sans jamais voir le futur).
Toutes les features sont causales.

**Évaluation par événement.** Les détections espacées de moins de 30 min sont regroupées en une
*alarme* (ce que recevrait l'astreinte). Précision = part des alarmes qui tombent dans une fenêtre
d'anomalie. Rappel = part des fenêtres qui reçoivent au moins une alarme. Les métriques point par
point sont aussi calculées, mais elles sont peu parlantes ici : une fenêtre NAB dure de 5 à 39 heures.

**Comparaison équitable.** Chaque méthode est calibrée pour produire le même nombre total
d'alarmes. Le calcul ne demande que de compter les alarmes, pas de regarder les labels. Une
référence « hasard » (alarmes tirées aléatoirement, même nombre) donne le plancher à battre.

## Limites connues

- 30 anomalies seulement : un écart de 0,02 de F1 entre deux méthodes n'est pas significatif.
- Les labels NAB sont discutables par endroits (Wu & Keogh, 2021). Exemple sur
  `iio_us-east-1_i-a2eb1cd9_NetworkIn` : le pic labellisé à 09:35 tombe *avant* sa propre fenêtre
  (10:35-15:45), donc le détecter compte comme une fausse alarme.
- L'ensemble a été ajusté après avoir vu les résultats (voir le journal). Il doit être validé
  sur d'autres catégories du NAB.
- Méthodes univariées : chaque métrique est traitée seule.

## Données et licences

Données : Numenta Anomaly Benchmark, © Numenta, licence AGPL-3.0.
Référence : A. Lavin, S. Ahmad, *Evaluating Real-time Anomaly Detection Algorithms – the Numenta
Anomaly Benchmark*, IEEE ICMLA 2015.
