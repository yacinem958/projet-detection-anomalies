# Journal de bord

J'y note ce que j'ai essayé, ce qui a marché, ce qui n'a pas marché et pourquoi j'ai pris telle
décision. Ça servira pour la partie « démarche » du rapport et pour ne pas refaire deux fois la
même erreur.

Format : date, ce qui a été fait, décisions, questions ouvertes.

---

## 05/12/2026 — Mise en place du pipeline complet

**Fait**

- Script de téléchargement des 17 séries `realAWSCloudwatch` + labels NAB.
- Exploration : quelques pas de temps irréguliers, distributions très asymétriques, compteurs
  d'octets nuls 80-90 % du temps, peu de saisonnalité journalière. Les fenêtres d'anomalie
  couvrent environ 10 % de chaque série.
- 5 méthodes : z-score glissant, IQR glissant, Isolation Forest, LOF, autoencodeur (MLP sklearn).
- Évaluation point par point **et** par événement, avec une référence « hasard ».
- Première version de l'appli Streamlit.

**Problèmes rencontrés et décisions**

1. *Isolation Forest ne détectait rien.* Mon seuil était exprimé en « multiple du quantile
   99,5 % du score d'apprentissage » et je l'avais mis à 1,5. Or le score d'IF est borné et sature :
   en test il dépasse à peine le max vu en apprentissage. Leçon : un même seuil « normalisé » n'a pas
   le même sens pour toutes les méthodes.
2. *Comment comparer équitablement ?* Comparer aux seuils par défaut revient à comparer mes
   réglages plus que les méthodes. Choisir le seuil qui maximise le F1 sur les labels serait de la
   triche. **Décision :** calibrer chaque méthode pour qu'elle produise le même nombre d'alarmes
   (1 par jour et par série). Ce critère n'utilise pas les labels et il a un sens métier :
   c'est le volume d'alertes que l'astreinte peut absorber.
3. *IQR glissant pire que le z-score*, alors que je pensais l'inverse (l'IQR est censé être plus
   robuste). Explication : sur les séries très arrondies (`24ae8d`), l'IQR de la journée passée vaut
   presque 0 et chaque petit pic devient un outlier « extrême ». Le z-score, lui, est gonflé par ces
   pics récurrents, et c'est justement ce qui l'aide ici. J'ai ajouté un plancher (`min_scale`) mais
   ça ne change presque rien. C'est un vrai comportement de la méthode, pas un bug. À expliquer dans le rapport.
4. *Graphique de `rds_cpu_utilization_e47b3b`* : après le changement de niveau du 19/04, IF, LOF
   et l'autoencodeur signalent **tout** le reste de la série. Ils n'ont vu que 2 jours d'apprentissage
   et ne connaissent qu'un seul régime. Les méthodes glissantes s'adaptent toutes seules.
   **Idée d'amélioration :** réentraîner IF tous les jours sur les 2 derniers jours.
   Résultat : F1 de 0,355 → 0,373 à budget égal. Petit gain, mais dans le bon sens et logique.
5. *Ensemble.* Première version (z-score + IF classique + autoencodeur) : F1 = 0,367. En remplaçant
   IF par IF réentraîné : F1 = 0,449, 25 anomalies sur 30 détectées. ⚠️ J'ai fait ce changement
   *après* avoir vu les résultats, il y a donc un risque de sur-ajustement au jeu de test.
   L'argument pour le garder : le choix est justifié par le diagnostic du point 4, pas par un
   balayage de combinaisons. Pour en être sûr, il faudra **valider sur d'autres données NAB**
   (`realKnownCause`, `realTraffic`) sans rien retoucher.
6. *Filtre de persistance* (n'alerter que si ≥ 2 ou 3 points consécutifs dépassent le seuil),
   pour réduire les « pics isolés » qui sont la première cause de fausses alarmes. **Échec :** le F1
   baisse pour toutes les méthodes. Beaucoup d'anomalies NAB sont elles-mêmes des pics de 1 ou 2 points.
   Piste abandonnée (détail dans le notebook 02).
7. *Performances.* Le comptage des alarmes dans la calibration était une boucle Python appelée des
   milliers de fois, et le benchmark n'en finissait plus. Après vectorisation (`np.diff` sur les
   indices détectés), il tourne en 4 min environ, dont l'essentiel pour l'autoencodeur et IF réentraîné.

8. *Série `iio_us-east-1_i-a2eb1cd9_NetworkIn` ratée par tout le monde.* En regardant de près :
   l'anomalie est labellisée à 09:35, mais sa fenêtre commence à 10:35. L'ensemble détecte le pic
   labellisé et c'est compté comme une fausse alarme. **Incohérence dans les labels NAB.** Je ne
   corrige pas (pour rester comparable), mais c'est un exemple concret pour la partie limites.
9. *Sensibilité du z-score* : avec une fenêtre de 48 h au lieu de 24 h, F1 = 0,41. Je ne change pas
   le paramètre (ce serait régler sur le test). À reprendre lors de la validation sur d'autres données.

**Questions pour l'encadrant**

- Le score officiel NAB est-il attendu, ou ma métrique par événement suffit-elle ?
- Est-ce que je dois ajouter une méthode de clustering (k-means / DBSCAN), citée dans la fiche ?
- Format et longueur attendus pour le pré-rapport ?

**Prochaines étapes**

- Rédiger le pré-rapport (problématique, état de l'art, cas d'usage, premiers résultats).
- Janvier : clustering, validation sur d'autres catégories NAB, robustesse (graines, durée d'apprentissage).

---

<!-- Modèle pour les prochaines entrées

## JJ/MM/AAAA — Titre

**Fait**
-

**Problèmes / décisions**
-

**Questions**
-
-->
