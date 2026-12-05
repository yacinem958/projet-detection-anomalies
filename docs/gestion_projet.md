# Gestion de projet

Projet 18 « Détection intelligente d'anomalies », encadré par R. Sasportas.
Je suis seul sur le projet. Le planning doit donc rester réaliste : pas de tâches en parallèle
partout, et une marge avant chaque rendu.

Rendus officiels :

| Jalon | Date | Contenu attendu |
|---|---|---|
| Pré-rapport | **31/12/2026** | problématique, état de l'art, cas d'usage, premiers résultats |
| Point mi-parcours (proposé) | 12/03/2027 | améliorations testées, démo de l'appli |
| Prototype figé | 07/05/2027 | plus de nouvelle fonctionnalité après cette date, uniquement des corrections |
| Rapport final | **26/06/2027** | rapport complet + code + démo |
| Soutenance | fin juin / début juillet (à confirmer) | présentation + démo live |

## 1. Diagramme de Gantt

![Gantt](gantt.png)

Le fichier source est [`planning.csv`](planning.csv). Pour régénérer l'image :
`python scripts/make_gantt.py`.

Version texte (rendu automatique sur GitHub / GitLab) :

```mermaid
gantt
    title Détection intelligente d'anomalies (2026-2027)
    dateFormat YYYY-MM-DD
    axisFormat %d/%m

    section Cadrage
    Lecture du sujet, RDV encadrant      :done, c1, 2026-10-05, 2026-10-16
    Choix du cas d'usage et des données  :done, c2, 2026-10-12, 2026-10-30
    Retours sur le pré-rapport           :c3, 2027-01-04, 2027-01-15

    section Étude
    Problématique                        :active, e1, 2026-10-19, 2026-11-20
    État de l'art                        :active, e2, 2026-10-26, 2026-12-18

    section Données
    Récupération NAB + exploration       :done, d1, 2026-11-09, 2026-11-27
    Préparation                          :done, d2, 2026-11-16, 2026-12-04

    section Expérimentation
    5 méthodes + protocole d'évaluation  :active, x1, 2026-11-23, 2026-12-11
    Améliorations                        :x2, 2027-01-11, 2027-02-26
    Généralisation (autres données NAB)  :x3, 2027-02-15, 2027-03-26
    Analyse critique                     :x4, 2027-03-01, 2027-04-02

    section Prototype
    Streamlit v1                         :active, p1, 2026-12-01, 2026-12-18
    Streamlit v2                         :p2, 2027-03-15, 2027-04-30

    section Rédaction
    Pré-rapport                          :r1, 2026-12-07, 2026-12-30
    Rédaction rapport final              :r2, 2027-04-12, 2027-06-18
    Relecture                            :r3, 2027-06-07, 2027-06-24

    section Jalons
    Rendu pré-rapport                    :milestone, m1, 2026-12-31, 0d
    Mi-parcours                          :milestone, m2, 2027-03-12, 0d
    Prototype figé                       :milestone, m3, 2027-05-07, 0d
    Rendu rapport final                  :milestone, m4, 2027-06-26, 0d
```

Quelques choix derrière ce planning :

- J'ai avancé le code dès novembre, en parallèle de l'état de l'art. Lire des articles sans
  jamais toucher aux données rend la synthèse très abstraite. À l'inverse, tester des méthodes
  m'a montré quelles questions chercher dans la littérature (par exemple comment évaluer quand
  les labels sont des fenêtres).
- Le premier semestre vise un pipeline **complet mais simple** : données → 5 méthodes →
  évaluation → appli. Les améliorations arrivent en janvier, une fois les retours sur le
  pré-rapport reçus.
- Le prototype est figé début mai. Ça laisse 7 semaines pleines pour la rédaction, ce qui est
  le minimum pour un rapport de cette taille rédigé seul.

## 2. Backlog

Priorités en MoSCoW (**M**ust / **S**hould / **C**ould / **W**on't pour cette année).
État au 05/12/2026.

### Données et préparation

| # | Élément | Priorité | État |
|---|---|---|---|
| B1 | Script de téléchargement reproductible des données NAB | M | ✅ fait |
| B2 | Chargement série + labels (points et fenêtres) | M | ✅ fait |
| B3 | Remise sur grille régulière de 5 min (trous, décalages d'horodatage) | M | ✅ fait |
| B4 | Passage en log des métriques à queue lourde (octets) | S | ✅ fait |
| B5 | Notebook d'exploration (stats descriptives, distributions, saisonnalité) | M | ✅ fait |
| B6 | Étendre aux autres catégories NAB (`realKnownCause`, `realTraffic`) | S | à faire (février) |

### Méthodes

| # | Élément | Priorité | État |
|---|---|---|---|
| B7 | Z-score glissant | M | ✅ fait |
| B8 | IQR glissant (Tukey) | M | ✅ fait |
| B9 | Isolation Forest | M | ✅ fait |
| B10 | LOF | M | ✅ fait |
| B11 | Autoencodeur (MLP scikit-learn) | S | ✅ fait |
| B12 | Isolation Forest réentraîné en continu | S | ✅ fait (v1) |
| B13 | Ensemble par vote médian | S | ✅ fait (v1) |
| B14 | Méthode saisonnière (STL ou comparaison J-1 / S-1) | C | à faire |
| B15 | Clustering (DBSCAN / k-means sur fenêtres) pour coller à la fiche | S | à faire (janvier) |
| B16 | Deep learning séquentiel (LSTM) | W | hors périmètre (temps + pas de GPU) |

### Évaluation

| # | Élément | Priorité | État |
|---|---|---|---|
| B17 | Précision / rappel / F1 point par point | M | ✅ fait |
| B18 | Précision / rappel / F1 par événement (alarmes regroupées) | M | ✅ fait |
| B19 | Calibration des seuils à budget d'alarmes égal (sans labels) | M | ✅ fait |
| B20 | Référence « hasard » au même budget | M | ✅ fait |
| B21 | Classification automatique des faux positifs | M | ✅ fait |
| B22 | Score NAB officiel (via le dépôt NAB) | S | à faire |
| B23 | Tests de robustesse (graine aléatoire, taille de la période d'apprentissage) | S | à faire |

### Prototype et livrables

| # | Élément | Priorité | État |
|---|---|---|---|
| B24 | Appli Streamlit : choix série / méthode / seuil, visualisation | M | ✅ fait |
| B25 | Appli : comparaison des méthodes sur une série | S | ✅ fait |
| B26 | Appli : import d'un CSV utilisateur | C | ✅ fait (sans évaluation, pas de labels) |
| B27 | Appli : rejeu « temps réel » (les points arrivent un par un) | C | à faire |
| B28 | Déploiement sur Streamlit Community Cloud | C | à faire |
| B29 | Tests unitaires sur l'évaluation | S | ✅ fait (base) |
| B30 | Pré-rapport | M | en cours |
| B31 | Rapport final + soutenance | M | à faire |

## 3. Risques

Probabilité (P) et impact (I) notés de 1 (faible) à 3 (fort). Criticité = P × I.

| # | Risque | P | I | C | Prévention / plan B |
|---|---|---|---|---|---|
| R1 | **Travail seul** : pas de relecture croisée, une absence (maladie, partiels) bloque tout | 2 | 3 | 6 | marge avant chaque rendu, points réguliers avec l'encadrant, faire relire le rapport par un camarade |
| R2 | Labels NAB discutables (fenêtres larges, anomalies non labellisées) → métriques peu fiables | 3 | 2 | 6 | deux niveaux de métriques (point / événement), référence « hasard », analyse qualitative des FP ; discuter la limite dans le rapport (Wu & Keogh, 2021) |
| R3 | Sur-ajustement des seuils sur les données de test | 2 | 3 | 6 | seuils calibrés sans labels (budget d'alarmes), paramètres fixés a priori, courbes de sensibilité montrées en entier |
| R4 | Résultats décevants (méthodes ML pas meilleures que le z-score) | 3 | 1 | 3 | c'est un résultat en soi : l'expliquer plutôt que le cacher. L'analyse critique est demandée par la fiche |
| R5 | Dérive de périmètre (vouloir tester LSTM, Prophet, etc.) | 2 | 2 | 4 | backlog priorisé, prototype figé le 07/05 |
| R6 | Perte de code / de données | 1 | 3 | 3 | dépôt Git poussé sur un remote, données re-téléchargeables par script |
| R7 | Problème d'environnement (versions Python, dépendances) le jour de la soutenance | 2 | 2 | 4 | `requirements.txt`, test sur une machine propre en juin, vidéo de démo en secours |
| R8 | Temps de calcul trop long pour une démo live (autoencodeur, IF réentraîné) | 2 | 1 | 2 | cache Streamlit, résultats globaux pré-calculés dans `results/` |
| R9 | Indisponibilité de l'encadrant à une période clé | 1 | 2 | 2 | envoyer les questions par mail en avance, ne pas attendre la veille d'un rendu |

## 4. Organisation au quotidien

- Un créneau fixe de 2 × 3 h par semaine pour le projet. Plus de temps en janvier (après les
  partiels) et en mai-juin (rédaction).
- Le code vit dans le dépôt Git, un commit par étape cohérente, avec des messages explicites.
- Les décisions et les essais ratés sont notés dans [`journal.md`](journal.md). C'est la source
  la plus utile au moment de rédiger la partie « démarche » du rapport.
- Un mail de point d'avancement à l'encadrant toutes les 3 à 4 semaines : ce qui est fait, ce
  qui bloque, les questions.
