### Le projet

Projet d'ingénierie de 4e année (ECAM-EPMI, 2026-2027), sujet n°18 : *Détection intelligente d'anomalies*.

Cas d'usage choisi : **la supervision d'infrastructure IT**. On part de métriques collectées
toutes les 5 minutes par AWS CloudWatch (CPU, trafic réseau, écritures disque, requêtes sur un
load balancer) et on cherche à repérer automatiquement les comportements anormaux : pannes,
surcharges, changements brusques de régime.

### Les données

Les 17 séries de la catégorie `realAWSCloudwatch` du
[Numenta Anomaly Benchmark](https://github.com/numenta/NAB) (Lavin & Ahmad, 2015).
Les anomalies ont été labellisées à la main par l'équipe Numenta. Chaque anomalie est
associée à une *fenêtre* : détecter n'importe où dans la fenêtre compte comme une bonne détection.

### Les méthodes

| Méthode | Famille | Principe |
|---|---|---|
| Z-score glissant | Statistique | écart à la moyenne des dernières 24 h, en nombre d'écarts-types |
| IQR glissant | Statistique | écart aux quartiles des dernières 24 h (règle de Tukey) |
| Isolation Forest | ML (arbres) | un point rare s'isole en peu de coupes aléatoires |
| LOF | ML (densité) | un point situé dans une zone peu dense par rapport à ses voisins est suspect |
| Autoencodeur | ML (reconstruction) | un réseau apprend à reconstruire les fenêtres de 2 h « normales » |
| Isolation Forest réentraîné | Amélioration | la forêt est réapprise chaque jour sur les 2 derniers jours |
| Ensemble (médiane) | Amélioration | il faut l'accord de 2 méthodes sur 3 (z-score, IF réentraîné, autoencodeur) |

Les méthodes ML apprennent uniquement sur les 15 premiers % de chaque série (≈ 2 jours),
comme la « période probatoire » du NAB.

### Comment lire les métriques

- **Alarme** : des détections espacées de moins de 30 min sont regroupées en une seule alarme
  (c'est ce que recevrait l'équipe d'astreinte).
- **Précision** : part des alarmes qui tombent sur une vraie anomalie.
- **Rappel** : part des anomalies qui ont reçu au moins une alarme.
- **Seuil calibré** : pour comparer les méthodes équitablement, chaque seuil est choisi pour
  produire en moyenne 1 alarme par jour et par série. Ce réglage n'utilise **pas** les labels.
