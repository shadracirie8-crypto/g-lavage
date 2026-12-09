# Préparation de l’hébergement G-Lavage

## État actuel

- Le développement local continue d’utiliser SQLite (`db.sqlite3`).
- La configuration accepte une URL PostgreSQL via `DATABASE_URL` pour l’environnement hébergé.
- Les secrets et domaines de production sont lus depuis des variables d’environnement.
- Les fichiers statiques peuvent être collectés dans `staticfiles/` avec `manage.py collectstatic`.
- Les logos sont actuellement stockés dans `MEDIA_ROOT`. En production, ce répertoire doit être persistant ou remplacé par un stockage objet durable.

## Avant de choisir et configurer l’hébergeur

1. Choisir un fournisseur qui propose PostgreSQL géré, sauvegardes automatiques et stockage persistant des médias.
2. Définir les domaines, le HTTPS, les variables secrètes et la configuration du proxy HTTPS du fournisseur.
3. Définir une politique de sauvegarde (fréquence, durée de conservation, chiffrement) et effectuer un essai de restauration avant d’ouvrir les inscriptions.
4. Décider si les données locales de démonstration doivent être importées. Aucune importation SQLite → PostgreSQL n’est automatisée à ce stade.
5. Déployer d’abord un environnement pilote, appliquer les migrations sur sa base PostgreSQL, puis vérifier les reçus, téléversements, paiements et séparation des établissements.

## Variables à configurer sur l’hébergeur

`DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DATABASE_URL`, `PGSSLMODE=require`, ainsi que les coordonnées Wave. Les options SSL, HSTS et proxy doivent suivre les instructions du fournisseur retenu.

Ne jamais publier les valeurs réelles de `DJANGO_SECRET_KEY` ou `DATABASE_URL` dans le dépôt ou dans `.env.example`.
