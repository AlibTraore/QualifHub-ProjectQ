# Plan Directeur de Mise en Œuvre — Évolution de ProjectQ (Qualification)

> **Objectif :** Faire évoluer **ProjectQ (Qualification)** vers une plateforme d'automatisation de qualification logicielle de niveau industriel, combinant une ergonomie cloisonnée **« Style Supabase »**, une gestion hybride **« Catalogue vs Playlist »** des cas et suites de test, et un moteur d'exécution **Playwright** résilient, data-driven et auditable.

---

## 1. Synthèse des Choix Architecturaux Retenus

Les décisions d'ingénierie ci-dessous répondent à la fois aux constats techniques identifiés dans le socle actuel, aux besoins métier exprimés par la direction QA (contrôle granulaire des cas lancés), et aux impératifs d'expérience utilisateur (navigation contextualisée par projet et application).

### Choix 1 : Navigation Contextualisée « Style Supabase » en 4 Niveaux
Actuellement, `base.html` et `config/urls.py` exposent 8 entités à plat (*Projets, Applications, Suites, Cas, Étapes, Environnements, Campagnes, Rapports*), ce qui mélange les données de tous les projets et oblige l'utilisateur à re-sélectionner le contexte dans chaque formulaire.

L'architecture retenue isole le travail en **4 niveaux hiérarchiques** :
1. **Niveau 1 — Authentification & RBAC (`/login/`, `/logout/`) :**
   - Écran de connexion épuré (sans sidebar ni navbar), appuyé sur `django.contrib.auth` et les 3 profils métier (*Administrateur*, *Testeur QA*, *Responsable Qualité*).
2. **Niveau 2 — Hub des Projets (`/projets/`) :**
   - Grille de cartes type *Supabase Organization* affichant chaque `Projet` (code, nom, nombre d'applications, statut du dernier tir, taux de réussite) avec un bouton `+ Nouveau Projet`.
3. **Niveau 3 — Hub du Projet (`/projets/<projet_id>/`) :**
   - Affiche uniquement les `ApplicationCible` et les `Environnement` (*Recette*, *Pré-production*, *Production*) rattachés au projet sélectionné.
4. **Niveau 4 — Workspace de l'Application (`/applications/<app_id>/...`) :**
   - La **Sidebar contextuelle** et le **Project/App Switcher** dans la Topbar (`Projet › Application ▾`) ne s'activent qu'à ce niveau.
   - Toutes les vues (*Tableau de bord App, Cas de test & Étapes, Suites de test, Campagnes, Rapports d'exécution*) sont automatiquement filtrées sur l'application active et pré-remplissent le contexte à la création.

### Choix 2 : Architecture Hybride « Catalogue vs Playlist » (Cas & Suites de Test)
Pour répondre au besoin de **contrôle total sur les cas exécutés** (pouvoir lancer un cas indépendamment d'une suite et composer des suites par sélection de cas) tout en évitant les cas orphelins et les ruptures de dépendances E2E :
- **Catalogue rattaché à l'Application :** `CasDeTest` est directement rattaché à `ApplicationCible` (`application = ForeignKey(ApplicationCible)`), ce qui garantit qu'aucun cas de test ne flotte sans contexte applicatif.
- **Suites de Test en « Playlists » (`ManyToManyField`) :** `SuiteDeTest` devient une sélection libre de cas de test de l'application (avec une table intermédiaire portant l'ordre d'exécution `CompositionSuite` si besoin d'ordonnancement propre à la suite), permettant au testeur de cocher librement les cas à inclure.
- **Gestion des Pré-requis E2E :** Ajout d'un champ optionnel `prerequis = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL)` sur `CasDeTest` (ex. *Authentification* pré-requis à *Virement*). Si un cas est lancé seul ou sélectionné sans son pré-requis, l'interface avertit le testeur ou propose son inclusion automatique.
- **Tirs Unitaires & Re-tir des Échecs :** `ExecutionRun.campagne` devient optionnel (`null=True, blank=True`), complété par `cas_cible` (`ForeignKey(CasDeTest, null=True, blank=True)`) et `cas_selectionnes` (`ManyToManyField(CasDeTest, blank=True)`). Cela permet deux nouveaux modes de tir natifs :
  - **« ▶️ Lancer ce cas seul »** directement depuis le catalogue des cas ou la vue des étapes (`declencheur = 'TIR_UNITAIRE'`).
  - **« 🔄 Relancer uniquement les cas échoués »** depuis un rapport en `ECHEC_PARTIEL`.

### Choix 3 : Refonte de la Relation `Projet` ↔ `CampagneTest`
- Dans `config/models.py`, `CampagneTest.projet` passe de `OneToOneField` à **`ForeignKey`** (`1..*`).
- Un même projet bancaire ou applicatif peut ainsi héberger plusieurs campagnes distinctes (*Smoke Test Matinal*, *Non-Régression Complète*, *Recette Paiement*, etc.).

### Choix 4 : Fiabilisation & Industrialisation de `PlaywrightRunnerService`
- **Paramétrage Headless / Headed au lancement :** Suppression du codage en dur `headless=False, slow_mo=600` dans `runner_service.py`. Ajout d'options par tir (`mode_headless: bool`, `slow_mo_ms: int`) exposées dans l'IHM (*Mode Rapide Serveur* vs *Mode Démonstration Visuelle*).
- **Concurrence & Protection SQLite :**
  - Activation du mode **WAL (Write-Ahead Logging)** sur SQLite et ajout d'un `timeout` (`20s`) dans `DATABASES['default']['OPTIONS']` (`settings.py`) pour éviter `OperationalError: database is locked` lors des écritures threadées (`ResultatEtape.objects.create`).
  - Encapsulation du lancement Chromium derrière un `threading.Semaphore(2)` pour borner la consommation RAM/CPU en cas de tirs concurrents.
- **Complétude de la Grammaire d'Actions & Macros Métier :**
  - Implémentation des actions déclarées dans `EtapeTest.ACTIONS` mais absentes de `_executer_etape()` : `ASSERT_VALUE`, `VIRTUAL_KEYBOARD`, et sauvegarde effective de `SCREENSHOT` dans `ArtefactTest`.
  - Ajout de macro-actions dédiées aux composants complexes Ng-Zorro / Angular : `SELECT_NZ_OPTION` (ouverture + sélection dans `.cdk-overlay-container`) et `PICK_NZ_DATE` (navigation calendrier automatisée à partir d'une date `JJ/MM/AAAA`).
- **Moteur de Variables Dynamiques (Data-Driven) :**
  - Résolution à la volée dans `_executer_etape()` des jetons dynamiques (`{{RANDOM_EMAIL}}`, `{{RANDOM_PHONE_8}}`, `{{TODAY}}`, `{{TIMESTAMP}}`) afin d'éviter les blocages d'unicité en base métier lors des tirs répétés.
- **Alignement CLI / Documentation :**
  - Support dans `automatiser_module.py` du schéma JSON plat documenté dans `.agents/AUTOMATISER_MODULE.md` en plus du format imbriqué, avec nettoyage propre des étapes lors de la mise à jour d'un cas existant.

### Choix 5 : Exploitation Visuelle des Artefacts & Certificat de Qualification PDF
- **Galerie de Preuves dans les Rapports :** Activation du tracing Playwright (`context.tracing.start(screenshots=True, snapshots=True)`) et enregistrement vidéo optionnel sur échec ; affichage direct des miniatures de captures d'écran (avec zoom modale) et liens de téléchargement des traces `.zip` et vidéos `.webm` dans `detail_run.html` et `details_etape_run.html`.
- **Procès-Verbal / Certificat de Qualification PDF :** Export PDF officiel d'un `ExecutionRun` (cartouche projet/environnement/version, KPIs, détail des cas et étapes, captures d'anomalies, encart de validation pour la Responsabilité Qualité).

---

## 2. Schémas d'Architecture Cible

### 2.1. Flux de Navigation UX « Style Supabase » (4 Niveaux)

```mermaid
flowchart TD
    Auth["🔐 Niveau 1 : Connexion (/login/)\nDjango Auth + Rôles RBAC"] --> HubProjets["🗂️ Niveau 2 : Hub des Projets (/projets/)\nGrille de cartes type Supabase"]
    HubProjets -->|Sélection d'un Projet| HubProjet["📱 Niveau 3 : Hub du Projet (/projets/&lt;id&gt;/)\nApplications Cibles & Environnements"]
    HubProjet -->|Sélection d'une Application| Workspace["⚙️ Niveau 4 : Workspace Application (/applications/&lt;app_id&gt;/...)\nSidebar Contextuelle + Project/App Switcher"]

    subgraph WorkspaceDetail ["Workspace Filtré sur l'Application Active"]
        direction TB
        Dash["📊 Dashboard App & Santé QA"]
        Cat["🧪 Catalogue Cas & Étapes\n(Pré-requis + Bouton ▶️ Tir Unitaire)"]
        Suites["📦 Suites de Test (Playlists)\n(Sélection libre par cases à cocher)"]
        Camp["🚀 Campagnes & Tirs\n(Mode Headless/Headed + Choix Env)"]
        Rapports["📄 Rapports & Preuves\n(Screenshots, Traces, Re-tir Échecs, Export PDF)"]
    end

    Workspace --> WorkspaceDetail
```

### 2.2. Modèle Conceptuel / Logique de Données Cible

```mermaid
erDiagram
    Projet ||--o{ ApplicationCible : "contient"
    Projet ||--o{ Environnement : "possède"
    Projet ||--o{ CampagneTest : "pilote (1..N)"

    ApplicationCible ||--o{ CasDeTest : "héberge (catalogue)"
    ApplicationCible ||--o{ SuiteDeTest : "regroupe"
    ApplicationCible ||--o{ CampagneTest : "cible"

    CasDeTest o|--o| CasDeTest : "prerequis"
    CasDeTest ||--o{ EtapeTest : "se décompose en"

    SuiteDeTest }o--o{ CasDeTest : "sélectionne (M2M / Playlist)"
    CampagneTest }o--o{ CasDeTest : "inclut (M2M)"
    CampagneTest }o--o| SuiteDeTest : "référence (optionnel)"
    CampagneTest }o--|| Environnement : "cible par défaut"

    ExecutionRun }o--o| CampagneTest : "exécute (optionnel)"
    ExecutionRun }o--o| CasDeTest : "cas_cible (tir unitaire)"
    ExecutionRun }o--o{ CasDeTest : "cas_selectionnes (re-tir échecs)"
    ExecutionRun }o--|| Environnement : "s'exécute sur"

    ExecutionRun ||--o{ ResultatDetail : "produit"
    ExecutionRun ||--o{ ResultatEtape : "trace"
    ResultatDetail ||--o{ ArtefactTest : "attache (PNG/ZIP/WEBM)"
```

---

## 3. Feuille de Route d'Implémentation Phasée

### Phase 1 : Évolution du Modèle de Données & Base (`config/models.py`, `config/settings.py`)
**Objectif :** Poser le socle relationnel cible sans perte des données existantes.

1. **`CasDeTest` (`config/models.py`) :**
   - Ajouter `application = models.ForeignKey(ApplicationCible, on_delete=models.CASCADE, related_name='cas_de_test', null=True)` et migrer les données existantes depuis `cas.suite.application` via une migration de données (`RunPython`) avant de rendre le champ non-nullable.
   - Ajouter `prerequis = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='dependants')`.
2. **`SuiteDeTest` (`config/models.py`) :**
   - Introduire la relation `cas_inclus = models.ManyToManyField(CasDeTest, through='CompositionSuite', related_name='suites_playlist', blank=True)` avec un modèle intermédiaire `CompositionSuite(suite, cas_de_test, ordre_execution)` afin d'ordonner librement les cas dans chaque suite sans altérer leur ordre global. Conserver temporairement l'ancienne FK `CasDeTest.suite` en `null=True, blank=True` le temps de la migration de données.
3. **`CampagneTest` (`config/models.py`) :**
   - Remplacer `projet = models.OneToOneField(Projet, ...)` par `projet = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='campagnes', null=True)`.
4. **`ExecutionRun` (`config/models.py`) :**
   - Passer `campagne` en `null=True, blank=True`.
   - Ajouter `application = models.ForeignKey(ApplicationCible, null=True, blank=True, on_delete=models.CASCADE, related_name='runs')`.
   - Ajouter `cas_cible = models.ForeignKey(CasDeTest, null=True, blank=True, on_delete=models.SET_NULL, related_name='runs_unitaires')`.
   - Ajouter `cas_selectionnes = models.ManyToManyField(CasDeTest, blank=True, related_name='runs_personnalises')`.
   - Ajouter `mode_headless = models.BooleanField(default=True)` et `slow_mo_ms = models.PositiveIntegerField(default=0)`.
5. **`EtapeTest.ACTIONS` (`config/models.py`) :**
   - Ajouter les macro-actions `("SELECT_NZ_OPTION", "Sélectionner option Ng-Zorro")` et `("PICK_NZ_DATE", "Choisir date (DatePicker Ng-Zorro)")`.
6. **Configuration SQLite & Auth (`config/settings.py`) :**
   - Configurer `DATABASES['default']['OPTIONS'] = {'timeout': 20}` et un signal `connection_created` activant `PRAGMA journal_mode=WAL;` et `PRAGMA synchronous=NORMAL;`.
   - Définir `LANGUAGE_CODE = 'fr-fr'`, `TIME_ZONE = 'Africa/Bamako'` (ou `'UTC'`), `LOGIN_URL = 'login'`, `LOGIN_REDIRECT_URL = 'liste_projets'`, `LOGOUT_REDIRECT_URL = 'login'`.

---

### Phase 2 : Authentification, RBAC & Navigation « Style Supabase » (`urls.py`, `views/`, `templates/`)
**Objectif :** Remplacer la navigation à plat par l'entonnoir contextualisé en 4 niveaux.

1. **Authentification & Rôles :**
   - Créer les vues/templates `/login/` et `/logout/` (template `login.html` autonome sans sidebar).
   - Créer la commande de gestion `setup_roles.py` (alignée avec `IMPLEMENTATION_ETAPE_1_DJANGO.md`) initialisant les groupes *Testeur QA* et *Responsabilité Qualité* et leurs permissions.
   - Ajouter un `context_processor` (`config/context_processors.py`) injectant `active_projet`, `active_application`, la liste des projets/applications de l'utilisateur pour le *Switcher* de la Topbar.
2. **Nouvelles Vues & Routes Imbriquées (`config/urls.py`) :**
   - `/projets/` → Grille de cartes *Hub des Projets* (avec KPIs agrégés : nb apps, dernier statut, taux de succès).
   - `/projets/<int:projet_id>/` → *Hub du Projet* (cartes des `ApplicationCible` + gestion des `Environnement` du projet).
   - `/applications/<int:app_id>/dashboard/` → Tableau de bord synthétique de l'application active.
   - `/applications/<int:app_id>/cas/` → Catalogue des cas de test filtré sur `app_id`.
   - `/applications/<int:app_id>/suites/` → Suites de test filtrées sur `app_id`.
   - `/applications/<int:app_id>/campagnes/` → Campagnes filtrées sur `app_id`.
   - `/applications/<int:app_id>/executions/` → Rapports d'exécution filtrés sur `app_id`.
   - Maintenir la rétrocompatibilité des anciennes URLs ou les rediriger proprement vers les vues contextualisées.
3. **Refonte de `base.html` :**
   - Conditionner l'affichage de la Sidebar technique (*Dashboard, Cas & Étapes, Suites, Campagnes, Rapports*) à la présence d'une `active_application`.
   - Remplacer les onglets plats de la Topbar par le **Breadcrumb / Switcher Supabase** (`Qualification / 📁 Projet ▾ / 🌐 Application ▾`) et le menu utilisateur connecté à droite.
   - Simplifier les formulaires (`CasDeTestForm`, `SuiteDeTestForm`, `CampagneTestForm`) en pré-affectant automatiquement `projet` et `application` depuis l'URL.

---

### Phase 3 : Modèle « Catalogue vs Playlist », Pré-requis & Tirs Unitaires
**Objectif :** Donner au testeur le contrôle total sur les cas sélectionnés et exécutés.

1. **Sélection libre des Cas dans les Suites & Campagnes :**
   - Mettre à jour `SuiteDeTestForm` et `CampagneTestForm` pour afficher la liste filtrée des `CasDeTest` de l'application sous forme de **tableau à cocher avec filtre par priorité/type** et réordonnancement drag-and-drop.
2. **Contrôle des Pré-requis (`CasDeTest.prerequis`) :**
   - Créer une méthode utilitaire `resoudre_ordre_avec_prerequis(cas_list)` qui détecte si un cas sélectionné dépend d'un `prerequis` absent de la sélection, alerte l'utilisateur dans l'UI (bannière/modale) et propose de l'ajouter automatiquement en amont.
3. **Tir Unitaire & Re-tir des Échecs :**
   - Ajouter la vue POST `/applications/<int:app_id>/cas/<int:cas_id>/lancer/` : choix de l'environnement (et option d'inclure le pré-requis), création d'un `ExecutionRun(application=app, cas_cible=cas, environnement=env, declencheur='TIR_UNITAIRE')`, lancement asynchrone et redirection vers `detail_run`.
   - Ajouter la vue POST `/runs/<int:run_id>/relancer-echecs/` : récupère les `CasDeTest` ayant un `ResultatDetail.statut_unitaire in ['FAILED', 'TIMEOUT']`, crée un nouveau `ExecutionRun` avec `cas_selectionnes` et `declencheur='RETIR_ECHECS'`.
   - Ajouter une méthode unifiée `ExecutionRun.get_cas_a_executer()` utilisée par `PlaywrightRunnerService` (gère indifféremment : tir unitaire `cas_cible`, sélection `cas_selectionnes`, ou campagne complète `campagne.get_cas_de_test()`).

---

### Phase 4 : Mise à Niveau du Moteur `PlaywrightRunnerService` & CLI
**Objectif :** Rendre le moteur rapide, thread-safe, complet et compatible Data-Driven.

1. **Concurrence & Paramétrage du Navigateur (`runner_service.py`) :**
   - Instancier `_browser_semaphore = threading.Semaphore(2)` au niveau de `PlaywrightRunnerService` pour limiter à 2 les navigateurs Chromium parallèles.
   - Lire `run.mode_headless` et `run.slow_mo_ms` au lieu de coder `headless=False, slow_mo=600` en dur.
   - Utiliser `ExecutionRun.get_cas_a_executer()` pour supporter campagnes, tirs unitaires et re-tirs.
2. **Variables Dynamiques (`_resoudre_variables`) :**
   - Avant chaque action `FILL`, `SELECT`, `ASSERT_TEXT` ou `ASSERT_VALUE`, substituer les jetons `{{RANDOM_EMAIL}}`, `{{RANDOM_PHONE_8}}`, `{{RANDOM_STR_6}}`, `{{TODAY}}`, `{{NOW_TS}}` (avec un dictionnaire de contexte par exécution de cas pour que le même email généré puisse être réutilisé dans une assertion plus loin dans le même cas).
3. **Actions Manquantes & Macros Ng-Zorro :**
   - Implémenter `ASSERT_VALUE` (vérification `input_value()`), `VIRTUAL_KEYBOARD` (clics séquentiels sur les touches du pavé numérique virtuel), et sauvegarde effective de `SCREENSHOT` dans `ArtefactTest` (même sur un cas `PASSED`).
   - Implémenter `SELECT_NZ_OPTION` (clic sur `cible`, attente `.cdk-overlay-container .ant-select-item-option:has-text(valeur)` et clic).
   - Implémenter `PICK_NZ_DATE` (ouverture du `nz-date-picker` et navigation automatique année/mois/jour pour une date `JJ/MM/AAAA`).
4. **Tracing Playwright & Vidéo sur Échec :**
   - Activer `context.tracing.start(screenshots=True, snapshots=True, sources=False)` au début de chaque `CasDeTest`.
   - En cas d'échec (`FAILED` / `TIMEOUT`), stopper et sauvegarder `trace.zip` dans `ArtefactTest(type_artefact='TRACE_CDP')` en plus du `SCREENSHOT`.
5. **Alignement CLI `automatiser_module.py` :**
   - Accepter indifféremment le schéma JSON plat (`code_projet`, `nom_projet`, `application` string, etc. décrit dans `AUTOMATISER_MODULE.md`) et le schéma JSON imbriqué actuel.
   - Synchroniser proprement les étapes (suppression des étapes d'ordre supérieur si le scénario a raccourci) et renseigner `cas.application` et `suite.cas_inclus`.

---

### Phase 5 : Restitution Visuelle des Artefacts & Certificat PDF
**Objectif :** Exploiter pleinement les preuves collectées et fournir un livrable officiel de recette.

1. **Service des Médias en Développement (`config/urls.py`) :**
   - Ajouter `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` lorsque `DEBUG = True` pour que les fichiers `ArtefactTest.fichier` soient accessibles depuis le navigateur.
2. **Galerie d'Artefacts dans `detail_run.html` & `details_etape_run.html` :**
   - Retourner la liste des artefacts (`url`, `type_artefact`, `taille_octets`) dans `statut_run_api` et le contexte de `detail_etape_run`.
   - Afficher les captures d'écran en vignette cliquable (modale plein écran) et un bouton de téléchargement pour la trace Playwright (`.zip`, ouvrable avec `playwright show-trace`).
   - Ajouter le bouton **« 🔄 Relancer les cas en échec »** sur `detail_run.html` dès que le tir est terminé en `ECHEC_PARTIEL`.
3. **Export Certificat / PV de Qualification PDF :**
   - Ajouter une vue `/runs/<int:id>/certificat-pdf/` générant un document PDF structuré (via `weasyprint` ou `xhtml2pdf` / `reportlab`) incluant : en-tête Mediasoft Lafayette, métadonnées du tir, KPIs (taux de succès, durée totale), tableau récapitulatif des cas et étapes, captures d'erreurs éventuelles et zone de signature *Responsable Qualité*.

---

### Phase 6 : Sécurisation (POST, CSRF, Permissions) & Ouverture CI/CD
**Objectif :** Mettre la plateforme en conformité sécurité et l'ouvrir à l'automatisation continue.

1. **Sécurisation des Vues & Actions Destructives :**
   - Protéger toutes les vues applicatives par `@login_required` et les décorateurs `@permission_required` adaptés aux 3 rôles (*Admin*, *Testeur QA*, *Responsable Qualité*).
   - Transformer tous les liens de lancement et de suppression (`supprimer_*`, `lancer_campagne`) actuellement en `GET` (`<a href="...">`) en formulaires `POST` avec jeton `{% csrf_token %}` et `@require_POST` côté Django.
2. **Endpoint Webhook CI/CD :**
   - Exposer `POST /api/v1/campagnes/<int:id>/trigger/` authentifié par token API (`X-QualifHub-Token`) permettant à GitLab CI / GitHub Actions de déclencher une campagne (`declencheur = 'WEBHOOK_CICD'`) et d'interroger `GET /runs/<id>/statut/` pour valider ou bloquer un pipeline de déploiement.

---

## 4. Matrice de Traçabilité des Fichiers Impactés

| Fichier / Composant | Évolution Prévue | Phase |
| :--- | :--- | :--- |
| `config/models.py` | `CasDeTest.application`, `CasDeTest.prerequis`, `SuiteDeTest` M2M (`CompositionSuite`), `CampagneTest.projet` en `ForeignKey`, `ExecutionRun` polyvalent (`campagne` nullable, `cas_cible`, `cas_selectionnes`, `mode_headless`, `slow_mo_ms`), nouvelles actions `EtapeTest`. | Phase 1 |
| `config/settings.py` | SQLite WAL + `timeout=20`, `LOGIN_URL`/`REDIRECT`, `LANGUAGE_CODE = 'fr-fr'`, context processor workspace. | Phases 1 & 2 |
| `config/urls.py` | Routes hiérarchiques `/projets/`, `/projets/<id>/`, `/applications/<app_id>/...`, `/login/`, `/logout/`, `/lancer/` unitaire, `/relancer-echecs/`, `/certificat-pdf/`, service `MEDIA_URL`. | Phases 2, 3, 5, 6 |
| `config/context_processors.py` *(nouveau)* | Injection `active_projet`, `active_application`, `projets_switcher` dans tous les templates. | Phase 2 |
| `config/views/*` | Filtrage systématique par `app_id`, gestion connexion/déconnexion, lancement unitaire et re-tir échecs, passage des actions mutantes en `@require_POST` + `@login_required` + `@permission_required`. | Phases 2, 3, 5, 6 |
| `config/forms/*` | Pré-remplissage du contexte projet/app, sélection par cases à cocher des cas dans Suites/Campagnes. | Phases 2 & 3 |
| `config/services/runner_service.py` | Sémaphore Chromium, `mode_headless`/`slow_mo_ms`, `get_cas_a_executer()`, variables dynamiques `{{...}}`, `ASSERT_VALUE`, `VIRTUAL_KEYBOARD`, `SCREENSHOT`, macros `SELECT_NZ_OPTION` & `PICK_NZ_DATE`, tracing `.zip`. | Phase 4 |
| `config/management/commands/automatiser_module.py` | Support double format JSON (plat + imbriqué), nettoyage des étapes obsolètes, liaison `application` & `suites_playlist`. | Phase 4 |
| `config/management/commands/setup_roles.py` *(nouveau)* | Initialisation automatique des groupes RBAC (*Testeur QA*, *Responsabilité Qualité*). | Phase 2 |
| `config/templates/base.html` & templates | Page `login.html`, Hub Projets (cartes Supabase), Hub Projet (Apps + Envs), Sidebar conditionnelle au workspace App, Switcher Topbar, modales captures/traces, bouton PDF & Re-tir échecs. | Phases 2, 3, 5, 6 |

---

## 5. Critères d'Acceptation & Recette par Phase

| Phase | Critères de Validation |
| :--- | :--- |
| **Phase 1** | `python manage.py makemigrations` et `migrate` passent sans perte des cas/étapes/runs existants ; création de 2 campagnes sur un même projet autorisée ; écritures concurrentes SQLite sans `database is locked`. |
| **Phase 2** | Accès anonyme redirigé vers `/login/` ; parcours complet `Login → Carte Projet → Carte Application → Workspace filtré` opérationnel ; aucune fuite de données d'une application A dans l'espace de l'application B. |
| **Phase 3** | Création d'une Suite en cochant des cas hétérogènes ; avertissement si un cas possède un `prerequis` non sélectionné ; tir réussi d'un cas isolé (`TIR_UNITAIRE`) et d'un `RETIR_ECHECS`. |
| **Phase 4** | Tir réussi en mode `headless=True` (`slow_mo=0`) puis `headless=False` ; résolution vérifiée de `{{RANDOM_EMAIL}}` et des macros `SELECT_NZ_OPTION` / `PICK_NZ_DATE` ; import CLI réussi avec le JSON plat de `AUTOMATISER_MODULE.md`. |
| **Phase 5** | Affichage de la capture PNG d'erreur et téléchargement du `.zip` de trace depuis `details_etape_run.html` ; téléchargement d'un Certificat PDF lisible et complet depuis `detail_run.html`. |
| **Phase 6** | Toute requête `GET` sur `/supprimer/` ou `/lancer/` est rejetée (HTTP 405) ; un utilisateur *Responsabilité Qualité* est bloqué en écriture/lancement (HTTP 403) mais peut consulter et exporter les certificats PDF. |
