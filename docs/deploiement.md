# Mettre l'application en ligne (Streamlit Community Cloud)

But : obtenir un lien du type `https://detection-anomalies.streamlit.app` que n'importe qui peut
ouvrir dans son navigateur, sans rien installer. C'est gratuit.

Il faut deux comptes : **GitHub** (pour héberger le code) et **Streamlit Community Cloud**
(qui se connecte avec le compte GitHub).

## 1. Créer un compte GitHub

Sur https://github.com/signup. Garder un nom d'utilisateur sobre, il apparaîtra dans l'adresse du dépôt.

## 2. Créer un dépôt vide

1. Sur GitHub, bouton **New** (ou https://github.com/new).
2. Nom : par exemple `detection-anomalies`.
3. Visibilité : **Public** (le plus simple pour Streamlit Cloud) ou Private.
4. **Ne rien cocher** (pas de README, pas de .gitignore, pas de licence) : le projet les a déjà.
5. **Create repository**, puis copier l'adresse affichée, du type
   `https://github.com/MON-PSEUDO/detection-anomalies.git`.

## 3. Envoyer le projet sur GitHub

Dans un terminal, dans le dossier du projet :

```powershell
git remote add origin https://github.com/MON-PSEUDO/detection-anomalies.git
```

```powershell
git push -u origin main
```

Une fenêtre de connexion GitHub s'ouvre la première fois. Se connecter, et le code part en ligne.

## 4. Déployer sur Streamlit Community Cloud

1. Aller sur https://share.streamlit.io et **se connecter avec GitHub** (accepter l'accès demandé).
2. **Create app**, puis choisir de déployer depuis un dépôt GitHub.
3. Remplir :
   - Repository : `MON-PSEUDO/detection-anomalies`
   - Branch : `main`
   - Main file path : `app/streamlit_app.py`
   - App URL : choisir un nom lisible, par ex. `detection-anomalies`
4. **Advanced settings** → Python version : **3.12**.
5. **Deploy**. Premier démarrage : 2 à 5 minutes (installation des bibliothèques).

## 5. Après

- Mettre le lien en haut du README et dans le rapport.
- Chaque `git push` met l'application à jour automatiquement.
- **L'application s'endort** après quelques jours sans visite. La personne qui ouvre le lien voit
  alors un bouton « Yes, get this app back up » et attend environ 30 secondes. Pensez à l'ouvrir
  vous-même la veille d'une démo ou d'une correction.

## En cas de problème

L'onglet **Manage app** (en bas à droite de l'application en ligne) affiche les logs. Une erreur
d'installation vient presque toujours de `requirements.txt` ; une erreur au lancement est indiquée
avec le nom du fichier et la ligne.
