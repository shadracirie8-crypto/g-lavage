# AutoLav

Application de gestion pour lavage automobile, en cours de cadrage et de développement.

## Environnement

- Python 3.14
- Django 6.x
- Pillow 13.x (validation des fichiers logo)
- SQLite (base locale `db.sqlite3`)

Les logos importés sont enregistrés en local sous `media/establishment/logos/`. Le champ logo de l’établissement est facultatif.

Les fichiers statiques du projet se trouvent dans `static/`, organisé en `css/`, `js/` et `images/`.

Les templates partagés sont dans `templates/` (`base.html`), et chaque application possède son espace `templates/<application>/` pour ses pages.

## Lancer en développement (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py runserver
```

Puis ouvrir `http://127.0.0.1:8000/` dans le navigateur.

Pour créer un compte d’administration Django :

```powershell
python manage.py createsuperuser
```

Les règles métier, modèles et écrans de l’application seront ajoutés après validation des décisions fonctionnelles avec le responsable du projet.

## Applications Django

- `core` : accueil, paramètres généraux et éléments communs.
- `personnel` : gérants, laveurs et employés.
- `catalogue` : prestations et tarifs.
- `clients` : clients et véhicules.
- `lavages` : opérations de lavage, attribution du laveur, commission et reçu.
- `caisse` : encaissements, dépenses, paiements de commissions et clôtures.
- `rapports` : bilans journaliers et mensuels.

Les applications sont déclarées dans `INSTALLED_APPS`. Leurs modèles sont encore vides ; les règles métier seront ajoutées après validation.
