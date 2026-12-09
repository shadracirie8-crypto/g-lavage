# Déploiement sur PythonAnywhere

## Offre choisie pour le premier mois

Le dépôt GitHub est public. Pour la démonstration initiale, utiliser l’offre **Explore gratuite** et SQLite, avec une base neuve initialisée par les migrations Django. Les visiteurs pourront s’inscrire et tester l’interface. Ne pas téléverser le `db.sqlite3` local ni ses comptes, lavages ou paiements.

L’offre gratuite est limitée à une application web, deux consoles, un worker, 512 MiB de stockage et un accès Internet sortant restreint. Une application inutilisée expire après un mois. PythonAnywhere fournit SQLite sur toutes les offres, mais déconseille cette base pour la production. Cette configuration sert à présenter le logiciel ; ne pas y gérer les opérations financières réelles d’un centre.

Pour une utilisation réelle avec plusieurs établissements, prévoir ensuite l’offre payante **Developer** (actuellement à partir de 10 USD/mois) et l’option PostgreSQL hébergée, qui est facturée séparément. Vérifier le tarif total affiché avant tout achat.

## Versions et sources

- Le projet local utilise Python 3.14 ; l’image système PythonAnywhere courante fournit Python jusqu’à 3.13. Utiliser Python 3.13 pour le virtualenv et l’application.
- Cloner le code depuis `https://github.com/shadracirie8-crypto/g-lavage.git`.
- Le démarrage suit le guide officiel de déploiement Django existant de PythonAnywhere, avec configuration manuelle.

## Étapes de déploiement

1. Se connecter à PythonAnywhere et choisir le plan/les options de base souhaités. Ne finaliser aucun paiement avant d’avoir vérifié le prix total et l’option PostgreSQL.
2. Dans une console Bash, cloner le dépôt, créer un virtualenv Python 3.13 et installer `requirements.txt`.
3. Créer une base PostgreSQL dans l’onglet Databases et récupérer les paramètres de connexion depuis cet onglet.
4. Créer un fichier `.env` privé dans le dossier du projet. Le WSGI du projet le charge ; ce fichier est ignoré par Git.
5. Renseigner `DJANGO_DEBUG=False`, une vraie `DJANGO_SECRET_KEY`, le nom exact `votre-identifiant.pythonanywhere.com` dans `DJANGO_ALLOWED_HOSTS`, et `https://votre-identifiant.pythonanywhere.com` dans `DJANGO_CSRF_TRUSTED_ORIGINS`. Laisser `DATABASE_URL` vide pour utiliser SQLite et ne renseigner les coordonnées Wave que si elles doivent apparaître dans la démonstration.
6. Depuis la console Bash, charger `.env`, appliquer `python manage.py migrate`, créer le compte opérateur si nécessaire, créer `media/` et exécuter `python manage.py collectstatic`.
7. Créer une application web en **Manual configuration**, sélectionner Python 3.13, relier son virtualenv et configurer le WSGI vers `config.wsgi`.
8. Dans l’onglet Web, mapper `/static/` vers le dossier `staticfiles/`, activer HTTPS, recharger l’application et parcourir le flux d’inscription avant de partager le lien.

Ne pas activer HSTS tant que HTTPS et le domaine ne sont pas validés. Garder le fichier `.env`, la base et les médias hors du dépôt GitHub.

## Variables d’environnement

Variables lues par `config/settings.py` :

- `DJANGO_DEBUG`
- `DJANGO_SECRET_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `DJANGO_CSRF_TRUSTED_ORIGINS`
- `DATABASE_URL` (PostgreSQL sur le serveur)
- `PGSSLMODE`
- `DJANGO_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE`, `DJANGO_HSTS_SECONDS`
- `WAVE_PAYMENT_PHONE`, `WAVE_PAYMENT_NAME`
- `DJANGO_MEDIA_ROOT` (laisser vide pour conserver les téléversements dans le dossier `media/` du projet)

Les logos téléversés sont des fichiers utilisateur : conserver le dossier `media/` sur un stockage persistant et mettre en place une sauvegarde séparée.
