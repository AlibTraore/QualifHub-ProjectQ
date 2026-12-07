# Guide 2 : Explication des Modifications sur `models.py` et la Base de Données

Ce document explique **pourquoi** et **comment** le modèle relationnel (`config/models.py`) a été corrigé pour respecter la **3ème Forme Normale (3NF)** et la réalité métier d'un banc de qualification multi-applications.

---

## 1. Les 3 défauts de l'ancien modèle

Avant la refonte, `config/models.py` présentait trois incohérences structurelles :

1. **`CampagneTest.projet` en `OneToOneField` (1..1) :**
   - Une relation `OneToOneField` interdit d'avoir plus d'une campagne par projet.
   - Or un projet bancaire possède plusieurs applications (*Portail Client*, *Back-Office*, etc.) et plusieurs types de campagnes (*Smoke Test*, *Non-Régression*, *Recette*).
2. **`Environnement` rattaché à `Projet` au lieu d'`ApplicationCible` :**
   - Chaque `Environnement` porte une `url_base` (ex: `https://recette-client.bdm.ml`).
   - Si deux applications appartiennent au même projet, elles n'ont pas les mêmes URLs de recette ni de pré-production. Lier `Environnement` au `Projet` rendait impossible la distinction d'URL entre deux applications du même projet.
   - De plus, `ApplicationCible` portait aussi un champ obligatoire `url_base` ("URL de Base en Recette"), ce qui créait un doublon avec `Environnement.url_base`.
3. **Redondance `projet` + `application` sur `CampagneTest` :**
   - `CampagneTest` avait à la fois un champ `projet` et un champ `application`, alors qu'une `ApplicationCible` appartient déjà à un `Projet`. Conserver les deux colonnes en base créait un risque d'incohérence (une campagne pointant vers le Projet A et l'Application du Projet B).

---

## 2. Le Nouveau Modèle Cible (Hiérarchie 3NF)

Désormais, la chaîne de dépendance est stricte et sans aucun doublon :

```mermaid
erDiagram
    Projet ||--o{ ApplicationCible : "contient (1..N)"
    ApplicationCible ||--o{ Environnement : "possède ses URLs (1..N)"
    ApplicationCible ||--o{ SuiteDeTest : "regroupe (1..N)"
    ApplicationCible ||--o{ CampagneTest : "pilote (1..N)"
    SuiteDeTest ||--o{ CasDeTest : "contient (1..N)"
    CasDeTest ||--o{ EtapeTest : "se décompose en (1..N)"
    CampagneTest ||--o{ ExecutionRun : "déclenche (1..N)"
    Environnement ||--o{ ExecutionRun : "cible lors du tir"
```

### Ce qui a été modifié concrètement dans `config/models.py`

#### A. Sur `ApplicationCible`
```python
url_base = models.URLField(
    max_length=255,
    blank=True,
    default="",
    verbose_name="URL par défaut (optionnel)",
    help_text="Les URLs par palier sont portées par les Environnements de l'application."
)
```
- Le champ reste présent en base pour ne casser aucun script existant (`automatiser_module.py`), mais il est devenu **optionnel** et n'est plus affiché dans le formulaire `ApplicationCibleForm`. Les vraies URLs sont gérées dans les `Environnement` de l'application.

#### B. Sur `Environnement`
- Remplacement de `projet = models.ForeignKey(Projet, ...)` par :
```python
application = models.ForeignKey(
    ApplicationCible,
    on_delete=models.CASCADE,
    related_name='environnements',
    verbose_name="Application Cible",
    null=True,
    blank=False
)
```
- Ajout d'une **propriété calculée Python (`@property`)** :
```python
@property
def projet(self):
    return self.application.projet if self.application_id else None
```
**Pourquoi utiliser `@property` ?**
En base SQL, la colonne `projet_id` n'existe plus (zéro redondance). Mais dans le code Python ou les templates HTML, si quelque chose appelle `env.projet`, Python remonte automatiquement vers `env.application.projet`.

#### C. Sur `CampagneTest`
- Suppression définitive du champ `projet` en base de données.
- `CampagneTest` pointe uniquement vers `application = models.ForeignKey(ApplicationCible, ...)` et expose lui aussi la propriété calculée :
```python
@property
def projet(self):
    return self.application.projet if self.application_id else None
```

---

## 3. Comment les données existantes ont été préservées (`migrations/0019`)

Si on avait simplement supprimé la colonne `projet` dans la migration, les environnements et campagnes déjà enregistrés dans `db.sqlite3` auraient perdu leur rattachement.

Dans `config/migrations/0019_remove_campagnetest_projet_and_more.py`, l'ordre des opérations a été écrit ainsi :

1. **`migrations.AddField`** : ajoute la nouvelle colonne `environnement.application_id` (autorisant temporairement `null=True`).
2. **`migrations.RunPython(rattacher_env_et_campagne_a_application)`** : avant de supprimer l'ancienne colonne `projet_id`, une fonction Python parcourt tous les enregistrements existants :
   - Pour chaque `Environnement`, elle récupère la première `ApplicationCible` de son ancien `projet_id` et l'assigne à `env.application_id`.
   - Pour chaque `CampagneTest` sans `application_id`, elle utilise l'application de sa `suite_de_test` ou la première `ApplicationCible` de son ancien `projet_id`.
3. **`migrations.RemoveField`** : supprime `campagnetest.projet` et `environnement.projet` en toute sécurité, sans perte de données.

---

## 4. Comment le moteur `PlaywrightRunnerService` utilise cette relation

Lorsque vous cliquez sur **« Lancer »** sur une campagne :
1. `campagne_views.lancer_campagne` crée un `ExecutionRun` avec `campagne=campagne` et `environnement=campagne.environnement`.
2. `PlaywrightRunnerService._executer_run(run_id)` lit :
   - `url_base = run.environnement.url_base` (qui est maintenant **l'URL spécifique de cette application sur ce palier**, ex: Recette vs Pré-prod).
   - `cas_tests = run.campagne.get_cas_de_test()` (qui récupère les étapes ordonnées).
3. Pour chaque étape `GOTO` contenant un chemin relatif (ex: `/public/home`), le runner construit automatiquement `f"{url_base}/{dest.lstrip('/')}"` avec l'URL exacte de l'environnement de l'application testée.
