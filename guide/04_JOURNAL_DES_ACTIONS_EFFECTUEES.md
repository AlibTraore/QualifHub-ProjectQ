# Guide 4 : Journal des Actions Effectuées & Fonctionnement Interne

Ce document récapitule toutes les actions exécutées sur le projet lors de la refonte **« Style Supabase » (Choix 1)** et de la **correction métier 3NF**, afin de vous servir de référence technique.

---

## 1. Chronologie des changements réalisés

### Étape A : Planification & Environnement
- Création du plan directeur global : [`PLAN_MISE_EN_OEUVRE.md`](../PLAN_MISE_EN_OEUVRE.md).
- Création de l'environnement virtuel Python `.venv` dans `qualifications/Outils-de-qualification/.venv` (avec `--system-site-packages` pour disposer de Django 6.1.2 et Playwright).

### Étape B : Mise en place des 4 Niveaux & Authentification (Choix 1)
1. **Authentification & RBAC :**
   - Création de `config/management/commands/setup_roles.py` (groupes `Testeur QA`, `Responsabilité Qualité` et comptes `admin`, `testeur`, `qualite`).
   - Création de `config/views/auth_views.py` (`login_view`, `logout_view`, `switch_context_view`) et `config/templates/login.html`.
   - Configuration de `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`, `LANGUAGE_CODE = 'fr-fr'` et du `timeout: 20` SQLite dans `config/settings.py`.
2. **Gestionnaire de Contexte Workspace :**
   - Création de `config/context_processors.py` pour mémoriser le projet et l'application actifs dans la session utilisateur (`request.session['active_projet_id']` et `request.session['active_app_id']`).
3. **Refonte de l'Interface en 4 Niveaux :**
   - **Niveau 1 :** `/login/`
   - **Niveau 2 (Hub des Projets) :** `/projets/` (`projets.html`) — grille de cartes sans sidebar.
   - **Niveau 3 (Hub du Projet) :** `/projets/<id>/` (`detail_projet.html`) — grille des applications du projet sans sidebar.
   - **Niveau 4 (Workspace Application) :** `/applications/<id>/` (`workspace_application.html`) — dashboard filtré + activation de la Sidebar contextuelle et du *Project/App Switcher* dans `base.html`.

### Étape C : Purge des Redondances & Normalisation Métier 3NF
1. **Base de données & Modèles (`config/models.py`, `admin.py`, `automatiser_module.py`) :**
   - Migration `0018_alter_campagnetest_projet.py` puis `0019_remove_campagnetest_projet_and_more.py`.
   - Rattachement d'`Environnement` à `ApplicationCible` (et non plus au `Projet`) pour que chaque application gère ses propres URLs de Recette / Pré-prod / Prod.
   - Rattachement exclusif de `CampagneTest` à `ApplicationCible` (suppression de la colonne redondante `CampagneTest.projet`).
   - Passage de `ApplicationCible.url_base` en optionnel (`blank=True`).
2. **Suppression des champs redondants dans les formulaires & templates :**
   - Retrait de `projet` et `url_base` dans `ApplicationCibleForm` / `creer_application.html`.
   - Retrait de `projet` dans `EnvironnementForm` / `creer_environnement.html`.
   - Retrait de `application` dans `SuiteDeTestForm` / `creer_suite.html`.
   - Retrait de `projet` dans `CampagneTestForm` / `creer_campagne.html`, avec filtrage strict des listes `environnement`, `suite_de_test` et `cas_de_test` sur `active_application`.
   - Retrait des colonnes répétitives (`Projet`, `Application`) dans `environnements.html`, `suites.html`, `cas_test.html`, `etapes.html`, `campagnes.html` et `execution_run.html`.

---

## 2. Comprendre l'astuce clé : l'affectation automatique (`commit=False`)

Lorsque vous créez une **Suite**, un **Environnement**, une **Application** ou une **Campagne**, l'utilisateur n'a plus besoin de choisir le Projet ou l'Application dans une liste déroulante. Voici comment Django l'enregistre côté serveur (exemple dans `suite_views.py`) :

```python
@login_required
def creer_suite(request: HttpRequest) -> HttpResponse:
    # 1. Vérifie qu'une application est bien sélectionnée en session
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    if request.method == "POST":
        form = SuiteDeTestForm(request.POST)
        if form.is_valid():
            # 2. Crée l'objet Python SANS l'écrire tout de suite en base
            suite = form.save(commit=False)
            # 3. Rattache automatiquement à l'application active
            suite.application = active_application
            # 4. Enregistre en base SQLite
            suite.save()
            return redirect("liste_suites")
```

Pour les formulaires contenant un champ `ManyToManyField` comme `CampagneTestForm` (`cas_de_test`), on ajoute impérativement `form.save_m2m()` après `campagne.save()`, sinon les cas cochés dans la relation N-N ne seraient pas sauvegardés.

---

## 3. Vérifications techniques validées

- `.\.venv\Scripts\python.exe manage.py migrate` : migrations `0018` et `0019` appliquées sans perte des données existantes.
- `.\.venv\Scripts\python.exe manage.py check` : `System check identified no issues (0 silenced)`.
- Tests automatisés via `django.test.Client` :
  - Redirection des utilisateurs anonymes vers `/login/`.
  - Connexion avec `admin` / `admin123`.
  - Absence de sidebar aux Niveaux 2 et 3 ; présence de la sidebar au Niveau 4.
  - Création d'application, d'environnement, de suite, de cas et de campagne sans aucun champ parent dans le POST.
  - Isolation stricte vérifiée entre deux applications distinctes d'un même projet.
