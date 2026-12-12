# Portail PEEJF Salemata — démonstration

Version de démonstration destinée à l'hébergement web. Les inscriptions publiques sont désactivées par défaut (`DEMO_MODE=true`). N'utilisez pas cette version pour collecter des données personnelles.

## Déploiement

- Build command : `pip install -r requirements.txt`
- Start command : `gunicorn app:app --bind 0.0.0.0:$PORT`

Définir dans les variables d'environnement de l'hébergeur :
- `DEPLOYED=true`
- `SECRET_KEY` : une longue valeur aléatoire et privée
- `ADMIN_USER` : un nom d'administrateur choisi
- `ADMIN_PASSWORD` : un mot de passe fort et unique
- `DEMO_MODE=true`

Ne jamais publier les secrets, le fichier `.env` ou `peejf.db` dans GitHub.

## Données

La base SQLite est créée automatiquement. Sur un hébergement sans disque persistant, les données peuvent être perdues lors d'un redémarrage ou d'un redéploiement. Ne pas activer les inscriptions réelles avant d'avoir configuré un stockage persistant et des sauvegardes.
