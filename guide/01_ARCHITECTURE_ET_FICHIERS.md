# Guide 1 : Architecture du Projet & Rôle de Chaque Fichier (« Quel fichier gère quoi ? »)

Ce guide explique comment est structurée l'application **Qualification (ProjectQ)** sous **Django (patron MVT : Modèle - Vue - Template)** et quel est le rôle exact de chaque dossier et fichier.

---

## 1. Vue d'ensemble de l'arborescence

Le cœur de l'application se trouve dans `qualifications/Outils-de-qualification/` :

```text
Outils-de-qualification/
├── manage.py                       # Point d'entrée CLI Django (runserver, migrate, setup_roles...)
├── db.sqlite3                      # Base de données relationnelle SQLite
├── media/                          # Fichiers générés par les tests (captures d'écran PNG d'erreurs)
└── config/                         # Package principal Django
    ├── settings.py                 # Configuration globale (BDD, templates, auth, langues)
    ├── urls.py                     # Table de routage : associe chaque URL à une fonction Vue
    ├── models.py                   # Schéma de la base de données (tables & relations)
    ├── admin.py                    # Configuration du back-office /admin/ de Django
    ├── context_processors.py       # Cerveau du contexte Workspace (Projet/Application actifs en session)
    ├── services/
    │   └── runner_service.py       # Moteur d'exécution asynchrone Playwright (Chromium)
    ├── management/commands/
    │   ├── setup_roles.py          # Initialise les groupes RBAC et comptes par défaut
    │   └── automatiser_module.py   # Importe un scénario JSON en base et lance le tir CLI
    ├── forms/                      # Formulaires Django (validation & génération des champs HTML)
    ├── views/                      # Contrôleurs métier (logique HTTP, filtrage, appels BDD)
    ├── migrations/                 # Historique des évolutions de la base de données (0001 -> 0019)
    └── templates/                  # Pages HTML (Django Templates + Bootstrap 5)
```

---

## 2. Cycle de vie d'une requête HTTP dans ProjectQ

Lorsqu'un utilisateur clique sur un lien ou valide un formulaire, voici le trajet exact de la requête :

```mermaid
sequenceDiagram
    autonumber
    actor User as Navigateur (Utilisateur)
    participant URL as config/urls.py
    participant View as config/views/*.py
    participant Ctx as context_processors.py
    participant DB as models.py (SQLite)
    participant Tpl as config/templates/*.html

    User->>URL: Requête GET /suites/
    URL->>View: Appelle suite_views.liste_suites(request)
    View->>View: @login_required vérifie la session utilisateur
    View->>Ctx: require_active_application(request)
    Ctx-->>View: Retourne active_application depuis request.session
    View->>DB: SuiteDeTest.objects.filter(application=active_application)
    DB-->>View: Liste filtrée des suites de cette app
    View->>Tpl: render(request, "suites.html", {"suites": suites})
    Note over Tpl,Ctx: workspace_context() injecte automatiquement active_projet, active_application, nav_level
    Tpl-->>User: Page HTML complète retournée
```

---

## 3. Rôle détaillé de chaque fichier

### A. Socle et Configuration (`config/`)
| Fichier | Ce qu'il gère |
| :--- | :--- |
| `manage.py` | Script utilitaire pour lancer le serveur (`runserver`), créer/appliquer les migrations (`makemigrations`, `migrate`) et exécuter nos commandes personnalisées (`setup_roles`, `automatiser_module`). |
| `config/settings.py` | Paramètres centraux : base SQLite (`timeout: 20`), langue (`fr-fr`), `context_processors` (dont `config.context_processors.workspace_context`), et redirections d'authentification (`LOGIN_URL = 'login'`, `LOGIN_REDIRECT_URL = 'liste_projets'`). |
| `config/urls.py` | Routeur principal. Associe chaque chemin (`/login/`, `/projets/`, `/projets/<id>/`, `/applications/<id>/`, `/environnements/`, `/suites/`, `/cas-tests/`, `/etapes/`, `/campagnes/`, `/runs/<id>/`, `/executions/`) à sa vue Python. |
| `config/models.py` | Définit toutes les tables SQL et leurs relations : `Projet`, `ApplicationCible`, `SuiteDeTest`, `CasDeTest`, `EtapeTest`, `Environnement`, `CampagneTest`, `ExecutionRun`, `ResultatDetail`, `ResultatEtape`, `ArtefactTest`. |
| `config/admin.py` | Enregistre les modèles dans l'interface d'administration native `/admin/` (utile pour gérer les utilisateurs, groupes, permissions ou inspecter la BDD). |

### B. Le Gestionnaire de Contexte Workspace (`config/context_processors.py`)
C'est le fichier clé qui rend possible la navigation cloisonnée « Style Supabase » :
- **`set_active_projet(request, projet)`** : stocke `active_projet_id` dans la session HTTP du navigateur et efface `active_app_id`.
- **`set_active_application(request, application)`** : stocke `active_app_id` et son `active_projet_id` parent dans la session.
- **`clear_workspace_context(request)`** : vide le contexte projet/application quand on revient sur la liste globale des projets.
- **`require_active_application(request)`** : garde-fou appelé par toutes les vues du Niveau 4 (*Environnements, Suites, Cas, Étapes, Campagnes, Rapports*). Si aucune application n'est active en session, il redirige l'utilisateur vers le projet ou la liste des projets avec un message d'information.
- **`workspace_context(request)`** : exécuté automatiquement à chaque affichage de page HTML pour fournir `active_projet`, `active_application`, `nav_level` (`'projets'`, `'projet'` ou `'application'`), les listes pour les menus déroulants du haut (`all_projets_nav`, `projet_applications_nav`) et `user_role_label`.

### C. Les Vues / Contrôleurs (`config/views/`)
| Fichier | Responsabilité |
| :--- | :--- |
| `auth_views.py` | Gère la connexion (`login_view`), la déconnexion (`logout_view`) et le changement rapide depuis la Topbar (`switch_context_view`). |
| `projet_views.py` | **Niveaux 2 et 3** : affiche la grille des projets (`liste_projets`), le Hub d'un projet avec ses applications (`detail_projet`), et gère création/modification/suppression de projet. |
| `appication_cible_views.py` | **Niveau 4** : affiche le tableau de bord d'une application (`workspace_application`), crée une application en la rattachant automatiquement au projet actif (`creer_application`), modifie et supprime. |
| `environnement_views.py` | CRUD des environnements (*Recette, Pré-prod, Prod*) filtrés sur `active_application`. Affecte automatiquement `env.application = active_application` à la création. |
| `suite_views.py` | CRUD des suites de test filtrées sur `active_application`. Affecte automatiquement `suite.application = active_application`. |
| `cas_views.py` | CRUD des cas de test de l'application active + endpoint JSON `reordonner_cas` pour le glisser-déposer (`SortableJS`). |
| `etape_views.py` | CRUD des étapes Playwright filtrées sur les cas de l'application active + endpoint JSON `reordonner_etapes`. |
| `campagne_views.py` | CRUD des campagnes de l'application active, déclenchement asynchrone d'un tir (`lancer_campagne`), suivi temps réel (`detail_run`, `statut_run_api`) et détail par étape (`detail_etape_run`). |
| `execution_views.py` | Historique et suppression des rapports (`ExecutionRun`) filtrés sur l'application active. |

### D. Les Formulaires (`config/forms/`)
Chaque modèle éditable possède son `ModelForm` :
- `projet_form.py` (`ProjetForm`) : `code_projet`, `nom_projet`.
- `application_cible_form.py` (`ApplicationCibleForm`) : `nom_app`, `version_app`, `description` *(sans `projet` ni `url_base`)*.
- `environnement_form.py` (`EnvironnementForm`) : `nom_environnement`, `type_environnement`, `url_base` *(sans `application`)*.
- `suite_test_form.py` (`SuiteDeTestForm`) : `nom_suite`, `description` *(sans `application`)*.
- `cas_test_form.py` (`CasDeTestForm`) : `suite` (filtrée sur `active_application`), `titre_test`, `description`, `niveau_priorite`, `type_test`.
- `etape_test_form.py` (`EtapeTestForm`) : `cas_test` (filtré sur `active_application`), `ordre`, `action`, `cible`, `valeur`, `resultat_attendu`, `description`.
- `campagne_test_form.py` (`CampagneTestForm`) : `libelle_campagne`, `environnement`, `suite_de_test`, `cas_de_test` (tous filtrés sur `active_application`), `statut_campagne`, `description`.

### E. Moteur d'Exécution & Commandes CLI
| Fichier | Responsabilité |
| :--- | :--- |
| `config/services/runner_service.py` | Contient `PlaywrightRunnerService`. Lance Chromium dans un thread en arrière-plan (`lancer_execution_asynchrone`), lit `run.environnement.url_base`, exécute chaque `EtapeTest` (`GOTO`, `CLICK`, `FILL`, `SELECT`, `CHECK`, `PRESS`, `ASSERT_*`), enregistre `ResultatEtape` et `ResultatDetail`, et capture une image PNG (`ArtefactTest`) en cas d'échec. |
| `config/management/commands/setup_roles.py` | Commande `python manage.py setup_roles` créant les groupes RBAC et comptes de démonstration. |
| `config/management/commands/automatiser_module.py` | Commande `python manage.py automatiser_module --spec fichier.json --run` pour injecter automatiquement un scénario complet en base et l'exécuter. |

### F. Les Gabarits HTML (`config/templates/`)
| Template | Niveau UX & Rôle |
| :--- | :--- |
| `login.html` | **Niveau 1** : Page de connexion autonome (n'hérite pas de `base.html`). |
| `base.html` | Squelette commun (CSS, Topbar avec Breadcrumb Switcher, profil utilisateur, messages flash, et Sidebar affichée **uniquement** au Niveau 4). |
| `projets.html` | **Niveau 2** : Grille de cartes des projets (style Supabase). |
| `detail_projet.html` | **Niveau 3** : Grille de cartes des applications cibles du projet sélectionné. |
| `workspace_application.html` | **Niveau 4** : Tableau de bord d'une application (environnements, KPIs, aperçu des cas et campagnes). |
| `environnements.html`, `suites.html`, `cas_test.html`, `etapes.html`, `campagnes.html`, `execution_run.html` | Pages de gestion à l'intérieur du Workspace de l'application active. |
| `detail_run.html`, `details_etape_run.html` | Suivi temps réel d'un tir (polling AJAX toutes les 2 secondes sur `/runs/<id>/statut/`) et diagnostic étape par étape. |
| `creer_*.html` | Formulaires de création et d'édition. |
