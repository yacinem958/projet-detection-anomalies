# Notes pour l'état de l'art

Notes de lecture qui serviront de base aux parties 1 et 2 du rapport. Ce n'est pas encore
rédigé « propre » : l'objectif est d'avoir les idées, les références et la grille de
comparaison au même endroit.

## 1. C'est quoi une anomalie ?

Définition de référence (Hawkins, 1980) : *une observation qui s'écarte tellement des autres
qu'on soupçonne qu'elle a été générée par un mécanisme différent*. Pour les séries
temporelles, on distingue en général trois types (Chandola et al., 2009 ; Blázquez-García et al., 2021) :

- **ponctuelle** : une valeur isolée aberrante (pic de CPU à 99 % pendant 5 min) ;
- **contextuelle** : une valeur normale dans l'absolu mais pas à ce moment-là
  (80 % de CPU à 3 h du matin sur un serveur web) ;
- **collective** : une suite de points qui, ensemble, forment un comportement anormal
  (une courbe qui devient plate parce qu'un process est bloqué).

Sur nos données CloudWatch on retrouve surtout des pics et des **changements de niveau**
(le niveau de base saute et reste à la nouvelle valeur). Ce deuxième cas est le plus
difficile à traiter : au début c'est une anomalie, ensuite c'est le nouveau normal.

## 2. Pourquoi c'est difficile

- **Pas (ou peu) de labels.** Les anomalies sont rares et personne ne les annote. En pratique
  on est presque toujours en non supervisé.
- **Le « normal » bouge** : saisonnalité jour/nuit, déploiements, montée en charge (*concept drift*).
- **Coût asymétrique des erreurs.** Une anomalie ratée peut coûter une panne. Trop de fausses
  alarmes, et l'équipe d'astreinte finit par ignorer les alertes (*alert fatigue*).
- **Évaluer est lui-même un problème** : où commence une anomalie ? Faut-il récompenser une
  détection précoce ? Voir partie 5.

## 3. Domaines d'application (à développer)

| Domaine | Exemple | Particularité |
|---|---|---|
| Supervision IT / cloud | CPU, latence, trafic réseau | flux continu, beaucoup de séries, réaction en minutes |
| Cybersécurité | intrusion, exfiltration de données | adversaire qui cherche à paraître normal |
| Industrie / maintenance prédictive | vibrations, température de machines | capteurs multiples, dégradation lente |
| Énergie | consommation électrique, fraude au compteur | forte saisonnalité |
| Finance | fraude à la carte bancaire | gros volumes, données tabulaires, labels partiels |
| Santé | ECG, signaux physiologiques | erreurs très coûteuses |

## 4. Les familles de méthodes

### 4.1 Statistiques

- **z-score / règle des 3σ** : suppose une distribution normale, sensible aux valeurs
  extrêmes elles-mêmes (la moyenne et l'écart-type sont « tirés » par l'anomalie).
- **IQR / boîte à moustaches** (Tukey, 1977) : basé sur les quartiles donc plus robuste.
  Variante proche : écart à la médiane en nombre de MAD (Rousseeuw & Croux, 1993).
- **Décomposition saisonnière + test sur les résidus** : STL puis ESD. C'est l'approche de
  Twitter, S-H-ESD (Hochenbaum et al., 2017).
- **Modèles de prévision** (ARIMA, Prophet) : on prédit la valeur suivante et on alerte si
  l'erreur de prévision est trop grande.

✔ simple, rapide, interprétable, rien à entraîner
✘ hypothèses fortes sur la distribution, univarié, réglage du seuil

### 4.2 Machine learning non supervisé

- **Isolation Forest** (Liu, Ting & Zhou, 2008) : des arbres de coupes aléatoires ; un point
  anormal est isolé en peu de coupes. Complexité faible, marche bien en grande dimension.
- **LOF – Local Outlier Factor** (Breunig et al., 2000) : compare la densité locale d'un point à
  celle de ses k voisins. Détecte des anomalies *locales*, mais il est coûteux et sensible au choix de k.
- **One-Class SVM** (Schölkopf et al., 2001) : apprend une frontière autour des données
  normales. Lent sur gros volumes, sensible aux hyperparamètres.
- **Clustering** (k-means, DBSCAN – Ester et al., 1996) : les points loin de tout centre
  ou classés « bruit » par DBSCAN sont suspects.

✔ pas d'hypothèse de distribution, multivarié possible
✘ il faut construire des features temporelles à la main, et le score est peu interprétable

### 4.3 Deep learning

- **Autoencodeurs** : on apprend à compresser puis reconstruire des fenêtres normales ;
  l'erreur de reconstruction sert de score.
- **LSTM / prévision** : Malhotra et al. (2016) ; Hundman et al. (2018) pour la télémétrie de la NASA,
  avec un seuillage dynamique intéressant pour nous.
- Revue générale : Pang et al. (2021).

✔ capture des motifs complexes et la dépendance temporelle
✘ données d'entraînement, temps de calcul, boîte noire ; pas toujours meilleur (Schmidl et al., 2022)

### 4.4 Approches « streaming » / spécifiques NAB

- **HTM** (Hierarchical Temporal Memory) de Numenta, l'algorithme de référence du NAB
  (Ahmad et al., 2017).
- Idée intéressante à reprendre : apprendre **en continu** plutôt qu'une fois pour toutes.
  C'est ce qui m'a donné l'idée de l'Isolation Forest réentraîné.

## 5. Comment évaluer ?

- **Point par point** (précision, rappel, F1) : simple, mais pénalise les détecteurs qui ne
  signalent que le début d'une anomalie longue.
- **Point-adjust** : très utilisé dans les articles de deep learning, critiqué parce qu'il
  gonfle artificiellement les scores (Kim et al., 2022).
- **Par événement / fenêtre** : c'est ce que je fais. Une alarme dans la fenêtre = anomalie
  détectée.
- **Score NAB** (Lavin & Ahmad, 2015) : récompense la détection précoce dans la fenêtre,
  pénalise les FP avec des poids qui dépendent du profil (« faible FP », « faible FN »).
- **Critique des benchmarks** : Wu & Keogh (2021) montrent que beaucoup de benchmarks (dont
  certaines séries NAB) ont des labels discutables ou des anomalies triviales. À citer dans les
  limites.

## 6. Grille de comparaison (pour le tableau du rapport)

| Critère | z-score | IQR | Isolation Forest | LOF | Autoencodeur |
|---|---|---|---|---|---|
| Hypothèse sur les données | gaussienne | aucune forte | aucune | densité locale | données normales reconstructibles |
| Apprentissage nécessaire | non | non | oui (rapide) | oui | oui (plus long) |
| Prise en compte du temps | fenêtre glissante | fenêtre glissante | via les features | via les features | fenêtres en entrée |
| Interprétabilité | forte | forte | moyenne | moyenne | faible |
| Coût de calcul | très faible | très faible | faible | moyen | élevé |
| Hyperparamètres clés | fenêtre, seuil | fenêtre, k | nb d'arbres, seuil | k, seuil | architecture, fenêtre, seuil |

## 7. Bibliographie

- Ahmad, S., Lavin, A., Purdy, S., Agha, Z. (2017). Unsupervised real-time anomaly detection for streaming data. *Neurocomputing*, 262, 134-147.
- Blázquez-García, A., Conde, A., Mori, U., Lozano, J. A. (2021). A review on outlier/anomaly detection in time series data. *ACM Computing Surveys*, 54(3).
- Breunig, M. M., Kriegel, H.-P., Ng, R. T., Sander, J. (2000). LOF: identifying density-based local outliers. *ACM SIGMOD*.
- Chandola, V., Banerjee, A., Kumar, V. (2009). Anomaly detection: a survey. *ACM Computing Surveys*, 41(3).
- Ester, M., Kriegel, H.-P., Sander, J., Xu, X. (1996). A density-based algorithm for discovering clusters in large spatial databases with noise. *KDD*.
- Hawkins, D. M. (1980). *Identification of Outliers*. Chapman and Hall.
- Hochenbaum, J., Vallis, O. S., Kejariwal, A. (2017). Automatic anomaly detection in the cloud via statistical learning. arXiv:1704.07706.
- Hundman, K., Constantinou, V., Laporte, C., Colwell, I., Soderstrom, T. (2018). Detecting spacecraft anomalies using LSTMs and nonparametric dynamic thresholding. *KDD*.
- Kim, S., Choi, K., Choi, H.-S., Lee, B., Yoon, S. (2022). Towards a rigorous evaluation of time-series anomaly detection. *AAAI*.
- Lavin, A., Ahmad, S. (2015). Evaluating real-time anomaly detection algorithms – the Numenta Anomaly Benchmark. *IEEE ICMLA*.
- Liu, F. T., Ting, K. M., Zhou, Z.-H. (2008). Isolation Forest. *IEEE ICDM*.
- Malhotra, P., Ramakrishnan, A., Anand, G., Vig, L., Agarwal, P., Shroff, G. (2016). LSTM-based encoder-decoder for multi-sensor anomaly detection. arXiv:1607.00148.
- Pang, G., Shen, C., Cao, L., van den Hengel, A. (2021). Deep learning for anomaly detection: a review. *ACM Computing Surveys*, 54(2).
- Rousseeuw, P. J., Croux, C. (1993). Alternatives to the median absolute deviation. *JASA*, 88(424).
- Schmidl, S., Wenig, P., Papenbrock, T. (2022). Anomaly detection in time series: a comprehensive evaluation. *PVLDB*, 15(9).
- Schölkopf, B., Platt, J. C., Shawe-Taylor, J., Smola, A. J., Williamson, R. C. (2001). Estimating the support of a high-dimensional distribution. *Neural Computation*, 13(7).
- Tukey, J. W. (1977). *Exploratory Data Analysis*. Addison-Wesley.
- Wu, R., Keogh, E. (2021). Current time series anomaly detection benchmarks are flawed and are creating the illusion of progress. *IEEE TKDE*.
