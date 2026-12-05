# Plan du rapport final (rendu le 26/06/2027)

Objectif : environ 40 pages hors annexes. Chaque partie correspond à un attendu de la fiche
du projet ; les numéros entre crochets renvoient aux livrables de la fiche (1 à 4).

Le **pré-rapport du 31/12/2026** reprend les parties 1 à 4 dans une version courte
(15-20 pages) avec les premiers résultats de la partie 5.

---

## Pages liminaires

- Page de garde (titre, nom, encadrant, ECAM-EPMI, année)
- Remerciements
- Résumé / *abstract* (½ page chacun) : le problème, ce que j'ai fait, le résultat principal en chiffres
- Sommaire, table des figures, glossaire (anomalie, FP/FN, précision, rappel, F1, alarme, fenêtre NAB, *concept drift*…)

## 1. Introduction (2 p.)

- Contexte : des systèmes qui produisent de plus en plus de données, impossible de tout surveiller à la main
- Le problème en une phrase : repérer automatiquement les comportements anormaux d'une infrastructure
  à partir de ses métriques, sans noyer les équipes sous les alertes
- Démarche suivie (comprendre → explorer → développer → expérimenter → évaluer → proposer)
- Annonce du plan

## 2. Problématique générale de la détection d'anomalies [1] (5-6 p.)

2.1 Définitions : anomalie, *outlier*, nouveauté ; types ponctuelle / contextuelle / collective (avec schémas)
2.2 Enjeux : coût d'une panne non détectée, *alert fatigue*, coût asymétrique des erreurs
2.3 Difficultés : rareté et absence de labels, normalité qui évolue, bruit, choix du seuil, évaluation
2.4 Domaines d'application : industrie, énergie, IoT, cybersécurité, maintenance, finance, IT (tableau comparatif)
2.5 Positionnement : pourquoi je me concentre sur la supervision IT

## 3. État de l'art [2] (8-10 p.)

3.1 Approches statistiques : z-score, IQR/MAD, décomposition saisonnière, modèles de prévision
3.2 Machine learning non supervisé : Isolation Forest, LOF, One-Class SVM, clustering (k-means, DBSCAN)
3.3 Deep learning : autoencodeurs, LSTM, mention des transformers
3.4 Approches orientées flux (HTM / NAB)
3.5 Évaluer un détecteur sur des séries temporelles : point par point, *point-adjust* et ses biais,
    par événement, score NAB, critiques des benchmarks (Wu & Keogh)
3.6 **Tableau de synthèse** : principe / avantages / limites / coût / interprétabilité
3.7 Méthodes retenues pour la suite et pourquoi

*Sources : voir `docs/etat_de_l_art.md`.*

## 4. Cas d'usage : supervision d'une infrastructure cloud [3] (5-6 p.)

4.1 Le contexte métier : supervision, astreinte, ce qu'est une « bonne » alerte
4.2 Les données : NAB `realAWSCloudwatch` (17 séries, pas de 5 min, CPU, réseau, disque, ELB, RDS)
4.3 Exploration (figures du notebook 01) : qualité, distributions, saisonnalité, labels
4.4 Anomalies recherchées : pics, chutes, changements de niveau (exemples illustrés)
4.5 Préparation : régularisation, log, features causales, période d'apprentissage
4.6 **Critères d'évaluation** et justification :
    - précision / rappel / F1 par événement (+ point par point pour mémoire)
    - fausses alarmes par jour, délai de détection
    - comparaison à budget d'alarmes égal, référence « hasard »

## 5. Expérimentation et résultats [4] (10-12 p.)

5.1 Protocole : apprentissage sur les 15 % initiaux, pas de réglage sur les labels, calibration par budget
5.2 Description de chaque méthode implémentée (paramètres, choix)
5.3 Résultats globaux
    - tableau à budget égal (`results/benchmark_budget.csv`)
    - figure précision/rappel (`02_precision_rappel.png`) et F1 selon le budget (`03_f1_selon_budget.png`)
5.4 Résultats par série (`06_f1_par_serie.png`) : quelles séries sont faciles, lesquelles sont impossibles et pourquoi
5.5 **Analyse des faux positifs** (`05_faux_positifs.png` + exemples) : pics isolés, effets de bord autour des
    anomalies, changements de régime
5.6 Améliorations proposées
    - réentraînement glissant de l'Isolation Forest (diagnostic → solution → gain mesuré)
    - ensemble par vote médian
    - piste écartée : filtre de persistance (et pourquoi)
5.7 Validation sur d'autres données NAB (prévu en février-mars)
5.8 Coût de calcul (temps par méthode) et faisabilité en temps réel

## 6. Le prototype (4-5 p.)

6.1 Besoin : montrer le fonctionnement à un non-spécialiste
6.2 Architecture (schéma) : `src/anomaly` (cœur) ↔ `scripts/` (benchmark) ↔ `app/` (Streamlit)
6.3 Fonctionnalités, avec captures d'écran : choix série / méthode / seuil, graphique, liste des alarmes, comparaison
6.4 Limites du prototype et évolutions (rejeu temps réel, déploiement, alertes par mail/Slack)

## 7. Analyse critique et perspectives (4 p.)

7.1 Ce que montrent vraiment les résultats (et ce qu'ils ne montrent pas) : 17 séries, 30 anomalies,
    donc une incertitude importante sur les chiffres
7.2 Limites : labels NAB discutables, fenêtres larges, risque de sur-ajustement de l'ensemble,
    univarié uniquement
7.3 Ce que je ferais en entreprise : multivarié (CPU + réseau + latence ensemble), retour des opérateurs
    pour réapprendre les seuils, saisonnalité hebdomadaire sur des historiques plus longs
7.4 Pistes : LSTM / transformers, seuils dynamiques (Hundman et al.), détection de changements de régime (CUSUM)

## 8. Gestion de projet (3 p.)

8.1 Planning prévu vs réalisé (Gantt, `docs/gantt.png`)
8.2 Jalons et livrables
8.3 Risques identifiés et ce qui s'est réellement passé
8.4 Retour sur l'organisation en solo

## 9. Conclusion (1-2 p.)

- Réponse à la problématique
- Résultat principal chiffré
- Ce que le projet m'a appris (technique + démarche)

## Bibliographie

Format IEEE ou APA, au choix de l'école.

## Annexes

- A. Installation et utilisation du dépôt (reprendre le README)
- B. Tableaux complets par série et par méthode
- C. Détail des hyperparamètres
- D. Extraits de code commentés (évaluation, calibration)
- E. Journal de bord résumé

---

### Figures à produire / déjà prêtes

| Figure | Fichier | État |
|---|---|---|
| Aperçu des 17 séries | `results/figures/01_apercu_series.png` | ✅ |
| Précision / rappel selon le budget | `results/figures/02_precision_rappel.png` | ✅ |
| F1 selon le budget | `results/figures/03_f1_selon_budget.png` | ✅ |
| Comparaison à budget égal | `results/figures/04_comparaison_budget.png` | ✅ |
| Catégories de faux positifs | `results/figures/05_faux_positifs.png` | ✅ |
| F1 par série | `results/figures/06_f1_par_serie.png` | ✅ |
| Exemple détaillé (RDS) | `results/figures/07_exemple_rds_cpu.png` | ✅ |
| Gantt | `docs/gantt.png` | ✅ |
| Schéma des types d'anomalies | à dessiner | ⏳ |
| Schéma d'architecture du code | à dessiner | ⏳ |
| Captures de l'appli | à faire | ⏳ |
