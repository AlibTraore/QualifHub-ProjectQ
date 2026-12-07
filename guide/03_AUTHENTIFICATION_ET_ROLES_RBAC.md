# Guide 3 : Authentification, Utilisateurs et Rôles (RBAC)

Ce guide explique comment fonctionnent la connexion, la gestion de plusieurs utilisateurs et le contrôle d'accès par rôles (RBAC) dans ProjectQ.

---

## 1. Comment Django gère les utilisateurs et les rôles

ProjectQ s'appuie sur le système natif `django.contrib.auth` (activé dans `INSTALLED_APPS` et `MIDDLEWARE` de `config/settings.py`). Il repose sur 3 tables SQL natives :

1. **`User` (`auth_user`) :** stocke chaque compte utilisateur (`username`, `password` chiffré avec PBKDF2, `email`, `is_superuser`, `is_active`).
2. **`Group` (`auth_group`) :** représente les **Rôles métier** (ex: `Testeur QA`, `Responsabilité Qualité`). Un utilisateur peut appartenir à un ou plusieurs groupes.
3. **`Permission` (`auth_permission`) :** Django génère automatiquement 4 permissions pour chaque modèle de `models.py` :
   - `view_<modele>` (consulter)
   - `add_<modele>` (créer)
   - `change_<modele>` (modifier)
   - `delete_<modele>` (supprimer)

---

## 2. Les 3 Profils configurés dans ProjectQ (`setup_roles.py`)

Le fichier `config/management/commands/setup_roles.py` définit la fonction `ensure_roles_and_demo_users()` qui configure 2 groupes et 3 comptes prêts à l'emploi :

| Compte | Mot de passe | Statut / Groupe | Droits attribués |
| :--- | :--- | :--- | :--- |
| **`admin`** | `admin123` | `is_superuser=True` | **Administrateur** : tous les droits CRUD sur toute la plateforme et accès à `/admin/`. |
| **`testeur`** | `testeur123` | Groupe `Testeur QA` | Consultation des projets/apps/environnements, création & modification des suites, cas, étapes, campagnes, et lancement des tirs (`add_executionrun`). |
| **`qualite`** | `qualite123` | Groupe `Responsabilité Qualité` | **Lecture seule** (`view_*`) sur les projets, campagnes, exécutions, résultats détaillés et artefacts. |

> **Exécution manuelle :** Vous pouvez relancer à tout moment `python manage.py setup_roles` (c'est idempotent : il ne recrée pas ce qui existe déjà). De plus, si la table `User` est vide lors d'une visite sur `/login/`, `login_view` l'exécute automatiquement.

---

## 3. Comment fonctionne le flux de connexion / déconnexion

### Étape A : Protection des routes (`@login_required` et `settings.py`)
Dans `config/settings.py` :
```python
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'liste_projets'
LOGOUT_REDIRECT_URL = 'login'
```
Dans chaque fichier de `config/views/*.py`, toutes les vues portent le décorateur `@login_required`.
- Si un visiteur non connecté tente d'ouvrir `/projets/` ou `/suites/`, Django intercepte la requête et le redirige vers `/login/?next=/projets/`.

### Étape B : Traitement du formulaire (`config/views/auth_views.py`)
1. L'utilisateur remplit `config/templates/login.html` et envoie un `POST` vers `/login/`.
2. `login_view(request)` extrait `username` et `password`, puis appelle :
   ```python
   user = authenticate(request, username=username, password=password)
   ```
3. Si `user` est valide :
   - `login(request, user)` crée une session sécurisée en base (`django_session`) et dépose un cookie `sessionid` dans le navigateur.
   - `clear_workspace_context(request)` remet à zéro tout projet/application resté d'une session précédente.
   - L'utilisateur est redirigé vers `liste_projets` (Niveau 2) ou vers l'URL demandée dans `next` (après vérification de sécurité `url_has_allowed_host_and_scheme`).
4. Lors du clic sur **Déconnexion** (`/logout/`), `logout_view(request)` nettoie le contexte, appelle `logout(request)` (qui détruit la session serveur) et renvoie vers `/login/`.

### Étape C : Affichage du rôle dans la Topbar (`context_processors.py`)
La fonction `get_user_role_label(user)` inspecte l'utilisateur connecté :
- Si `user.is_superuser` $\rightarrow$ `"Administrateur"`
- Sinon si `"Testeur QA"` dans ses groupes $\rightarrow$ `"Testeur QA"`
- Sinon si `"Responsabilité Qualité"` dans ses groupes $\rightarrow$ `"Responsabilité Qualité"`
Le résultat est injecté dans `base.html` via `{{ user_role_label }}` à côté du nom d'utilisateur.

---

## 4. Comment ajouter et gérer d'autres utilisateurs

### Méthode 1 : Via l'interface d'administration Django (`/admin/`)
1. Connectez-vous avec le compte `admin` (`admin123`).
2. Ouvrez **`http://127.0.0.1:8000/admin/`** dans votre navigateur.
3. Allez dans **Authentification et autorisation $\rightarrow$ Utilisateurs $\rightarrow$ Ajouter un utilisateur**.
4. Saisissez l'identifiant et le mot de passe, puis dans la fiche de l'utilisateur, section **Permissions $\rightarrow$ Groupes**, sélectionnez `Testeur QA` ou `Responsabilité Qualité` et enregistrez.

### Méthode 2 : En Python / Shell Django
```python
from django.contrib.auth.models import User, Group

u = User.objects.create_user(username="aliou", password="MonMotDePasse!", email="aliou@mediasoft.ci")
groupe_qa = Group.objects.get(name="Testeur QA")
u.groups.add(groupe_qa)
```

---

## 5. Comment restreindre concrètement les actions selon le rôle (Prochaine étape recommandée)

Aujourd'hui, les groupes et leurs permissions sont créés en base, et `@login_required` vérifie que l'utilisateur est connecté. Pour empêcher un utilisateur *Responsabilité Qualité* (lecture seule) de modifier, supprimer ou lancer un tir :

1. **Côté Serveur (dans les vues Python) :**
   Ajouter `@permission_required` sur les vues d'écriture/lancement :
   ```python
   from django.contrib.auth.decorators import login_required, permission_required

   @login_required
   @permission_required('config.add_executionrun', raise_exception=True)
   def lancer_campagne(request, id):
       ...
   ```
   Si un compte `qualite` tente de forcer l'URL `/campagnes/1/lancer/`, Django renverra automatiquement une erreur **`HTTP 403 Forbidden`**.

2. **Côté Interface HTML (dans les templates) :**
   Masquer les boutons d'action aux utilisateurs qui n'ont pas la permission grâce à la variable native `perms` de Django :
   ```django
   {% if perms.config.add_executionrun %}
       <a href="{% url 'lancer_campagne' camp.id %}" class="btn btn-sm btn-primary">Lancer</a>
   {% endif %}

   {% if perms.config.change_campagnetest %}
       <a href="{% url 'modifier_campagne' camp.id %}" class="btn btn-sm btn-outline-primary">Modifier</a>
   {% endif %}
   ```

> **Conseil :** Pour tester dès maintenant l'interface avec plusieurs profils, utilisez le bouton **Déconnexion** en haut à droite et reconnectez-vous sur `/login/` avec `testeur` ou `qualite` via les boutons de démonstration en 1 clic.
