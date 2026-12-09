# G-Lavage

G-Lavage est une application web Django pour gérer l’activité d’un centre de lavage automobile : prestations, lavages, clients, personnel, commissions, caisse, dépenses, rapports et abonnements.

## Technologies

- Python 3.13 ou supérieur compatible avec Django 6
- Django 6
- SQLite pour le développement local et la démonstration initiale ; PostgreSQL recommandé pour la production
- Pillow pour les logos et ReportLab pour les reçus et exports PDF

## Démarrage local

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Ouvre `http://127.0.0.1:8000/` et crée un établissement depuis la page d’inscription. La base `db.sqlite3` locale et les fichiers téléversés sont ignorés par Git.

## Configuration

Les paramètres de déploiement sont lus depuis l’environnement : `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` et `DATABASE_URL`. Les valeurs d’exemple sont dans `.env.example`. Ne publie jamais de vrais secrets ni de données clients.

## Déploiement

Voir [HEBERGEMENT.md](HEBERGEMENT.md) pour le déploiement PythonAnywhere, la base PostgreSQL, les fichiers statiques, les migrations et la configuration privée.
