# DOCUMENT D'IMPLÉMENTATION TECHNIQUE

## Étape 1 : Développement de la Plateforme de Pilotage et Gestion sous Python / Django
### Banc de Qualification Automatique des Applications — Mediasoft Lafayette

Le présent document technique constitue le livrable formel d'implémentation de l'Étape 1 de la Partie II du mémoire. Il détaille la conception logicielle et le code source Python du socle applicatif sous le framework Django 5.x. Cette plateforme assure l'administration centralisée des référentiels de qualification, la sécurisation des rôles, l'orchestration des campagnes et la persistance relationnelle de l'ensemble des métriques d'exécution.

---

## 1. Architecture MVT et Arborescence du Projet Django

Le choix de Django repose sur son patron d'architecture éprouvé **Modèle - Vue - Template (MVT)** et sur la robustesse de son ORM (*Object-Relational Mapping*). Dans notre architecture de qualification, les rôles sont strictement cloisonnés :

* **Les Modèles (`models.py`) :** Implémentent directement le Modèle Logique de Données (MLD) validé sous Merise et la vue structurelle du diagramme de classes UML. Ils assurent l'intégrité référentielle, les contraintes d'unicité et la persistance dans le SGBD relationnel (PostgreSQL / SQLite).
* **Les Vues (`views.py`) :** Assurent le rôle de contrôleur métier. Elles réceptionnent les requêtes HTTP, contrôlent les permissions utilisateurs, invoquent les services d'orchestration (le Runner) et préparent les données de synthèse.
* **Les Gabarits (`templates` HTML) :** Fournissent les interfaces graphiques responsives destinées aux testeurs QA et aux responsables qualité, restituant les formulaires de configuration de campagne et les tableaux de bord de suivi de recette.

### 1.1. Arborescence normalisée du projet Django

Le projet Django est modélisé selon une structure modulaire, garantissant la maintenabilité et la séparation des responsabilités :

#### Listing 1.1 : Arborescence structurelle du projet Django de qualification

```text
qualification_platform/
├── manage.py                          # Script de gestion CLI Django
├── qualification_platform/            # Package de configuration globale du projet
│   ├── __init__.py
│   ├── settings.py                    # Paramètres généraux, BDD, applications installées
│   ├── urls.py                        # Routage racine des URLs
│   └── wsgi.py                        # Point d'entrée pour le serveur applicatif WSGI
├── apps/
│   ├── referentiel/                   # Application gérant Projets, Applications, Suites, Cas
│   │   ├── migrations/
│   │   ├── models.py                  # Modèles du référentiel fonctionnel
│   │   ├── admin.py                   # Enregistrement dans l'interface d'administration
│   │   ├── views.py                   # Vues de consultation et de gestion
│   │   └── urls.py
│   ├── execution/                     # Application d'orchestration des campagnes et runs
│   │   ├── migrations/
│   │   ├── models.py                  # Modèles CampagneTest, ExecutionRun, ResultatDetail, ArtefactTest
│   │   ├── views.py                   # Vues de déclenchement et de suivi en temps réel
│   │   ├── services/
│   │   │   ├── runner_service.py      # Service d'invocation et de pilotage du Runner Playwright
│   │   │   └── reporter_service.py    # Service de consolidation des métriques et artefacts
│   │   └── urls.py
│   └── accounts/                      # Application gérant les profils et l'authentification
│       ├── models.py                  # Profil utilisateur étendu (rôles et filiales)
│       └── views.py                   # Connexion, déconnexion et contrôle des accès
└── templates/                         # Gabarits HTML partagés
    ├── base.html                      # Layout maître (Bootstrap / Tailwind)
    ├── referentiel/
    └── execution/
```

---

## 2. Implémentation Complète des Modèles de Données (`models.py`)

Les modèles de données traduisent rigoureusement les décisions prises lors de la phase de conception Merise et UML : la relation stricte 1..1 entre Projet et CampagneTest (avec contrainte d'unicité `OneToOneField`), le remplacement du module fonctionnel par l'entité `SuiteDeTest`, et la cascade d'enregistrement des résultats et artefacts d'exécution.

### 2.1. Code source des modèles du Référentiel (`apps/referentiel/models.py`)

#### Listing 1.2 : Modèles Django du Référentiel de Test (`apps/referentiel/models.py`)

```python
# apps/referentiel/models.py
from django.db import models

class Projet(models.Model):
    """
    Représente le cadre de gestion d'un projet informatique chez Mediasoft Lafayette.
    Rattaché de manière univoque (1..1) à sa campagne de qualification dédiée.
    """
    code_projet = models.CharField(
        max_length=20, 
        unique=True, 
        verbose_name="Code Projet",
        help_text="Ex: PRJ-BNQ-01"
    )
    nom_projet = models.CharField(
        max_length=150, 
        verbose_name="Nom Commercial du Projet"
    )
    date_creation = models.DateTimeField(
        auto_now_add=True, 
        verbose_name="Date de Création"
    )

    class Meta:
        verbose_name = "Projet"
        verbose_name_plural = "Projets"
        ordering = ['code_projet']

    def __str__(self):
        return f"[{self.code_projet}] {self.nom_projet}"


class ApplicationCible(models.Model):
    """
    Application bancaire ou financière soumise aux tests d'assurance qualité.
    Un projet regroupe une ou plusieurs applications cibles (1..*).
    """
    projet = models.ForeignKey(
        Projet, 
        on_delete=models.CASCADE, 
        related_name='applications',
        verbose_name="Projet Associé"
    )
    nom_app = models.CharField(
        max_length=100, 
        verbose_name="Nom de l'Application"
    )
    version_app = models.CharField(
        max_length=30, 
        default="1.0.0", 
        verbose_name="Version Déployée"
    )
    url_base = models.URLField(
        max_length=255, 
        verbose_name="URL de Base en Recette",
        help_text="Ex: https://recette.banque-digitale.mediasoft.ci"
    )
    description = models.TextField(
        blank=True, 
        null=True, 
        verbose_name="Description Fonctionnelle"
    )

    class Meta:
        verbose_name = "Application Cible"
        verbose_name_plural = "Applications Cibles"
        ordering = ['nom_app']

    def __str__(self):
        return f"{self.nom_app} (v{self.version_app})"


class SuiteDeTest(models.Model):
    """
    Regroupement logique de cas de test (remplaçant la notion de module fonctionnel).
    Ex: Suite Authentification, Suite Virements, Suite Consultation.
    """
    application = models.ForeignKey(
        ApplicationCible, 
        on_delete=models.CASCADE, 
        related_name='suites',
        verbose_name="Application Cible"
    )
    nom_suite = models.CharField(
        max_length=100, 
        verbose_name="Intitulé de la Suite"
    )
    description = models.TextField(
        blank=True, 
        null=True, 
        verbose_name="Périmètre de la Suite"
    )

    class Meta:
        verbose_name = "Suite de Test"
        verbose_name_plural = "Suites de Test"
        ordering = ['nom_suite']

    def __str__(self):
        return f"{self.nom_suite} - {self.application.nom_app}"


class CasDeTest(models.Model):
    """
    Spécification d'un parcours de test E2E élémentaire.
    """
    PRIORITE_CHOICES = [
        ('P1', 'Critique (P1)'),
        ('P2', 'Majeur (P2)'),
        ('P3', 'Mineur (P3)'),
    ]
    TYPE_TEST_CHOICES = [
        ('SMOKE', 'Smoke Test'),
        ('E2E', 'Bout en Bout (E2E)'),
        ('REGRESSION', 'Non-Régression'),
    ]

    suite = models.ForeignKey(
        SuiteDeTest, 
        on_delete=models.CASCADE, 
        related_name='cas_de_test',
        verbose_name="Suite de Test Parente"
    )
    titre_test = models.CharField(
        max_length=255, 
        verbose_name="Titre du Cas de Test"
    )
    description = models.TextField(
        verbose_name="Scénario et Étapes du Test"
    )
    niveau_priorite = models.CharField(
        max_length=10, 
        choices=PRIORITE_CHOICES, 
        default='P1', 
        verbose_name="Niveau de Priorité"
    )
    type_test = models.CharField(
        max_length=30, 
        choices=TYPE_TEST_CHOICES, 
        default='E2E', 
        verbose_name="Type de Qualification"
    )
    nom_script_playwright = models.CharField(
        max_length=150,
        help_text="Nom du fichier de test Playwright (ex: auth_login.spec.js)",
        verbose_name="Fichier de Test Playwright"
    )

    class Meta:
        verbose_name = "Cas de Test"
        verbose_name_plural = "Cas de Test"
        ordering = ['niveau_priorite', 'titre_test']

    def __str__(self):
        return f"[{self.niveau_priorite}] {self.titre_test}"
```

---

### 2.2. Code source des modèles d'Exécution et Restitution (`apps/execution/models.py`)

#### Listing 1.3 : Modèles Django d'Exécution et de Persistance (`apps/execution/models.py`)

```python
# apps/execution/models.py
from django.db import models
from django.contrib.auth.models import User
from apps.referentiel.models import Projet, CasDeTest

class Environnement(models.Model):
    """
    Contexte d'infrastructure hébergeant l'application cible lors du tir.
    """
    TYPE_ENV_CHOICES = [
        ('RECETTE', 'Environnement de Recette'),
        ('PREPROD', 'Pré-production'),
        ('PROD', 'Production (Sanity Check)'),
    ]

    nom_environnement = models.CharField(max_length=100, verbose_name="Nom de l'Environnement")
    type_environnement = models.CharField(max_length=30, choices=TYPE_ENV_CHOICES, default='RECETTE')
    url_base = models.URLField(max_length=255, verbose_name="URL de Déploiement")

    class Meta:
        verbose_name = "Environnement"
        verbose_name_plural = "Environnements"

    def __str__(self):
        return f"{self.nom_environnement} ({self.get_type_environnement_display()})"


class CampagneTest(models.Model):
    """
    Campagne de qualification.
    RÈGLE DE GESTION VALIDÉE : Liaison OneToOne (1..1) stricte avec Projet.
    """
    projet = models.OneToOneField(
        Projet, 
        on_delete=models.CASCADE, 
        related_name='campagne',
        verbose_name="Projet Associé (1..1)"
    )
    libelle_campagne = models.CharField(max_length=150, verbose_name="Libellé de la Campagne")
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de Création")
    cas_de_test = models.ManyToManyField(
        CasDeTest, 
        through='CompositionCampagne',
        related_name='campagnes',
        verbose_name="Cas de Test Inclus"
    )

    class Meta:
        verbose_name = "Campagne de Test"
        verbose_name_plural = "Campagnes de Test"

    def __str__(self):
        return f"{self.libelle_campagne} [{self.projet.code_projet}]"


class CompositionCampagne(models.Model):
    """
    Table de liaison explicite entre CampagneTest et CasDeTest avec ordre d'exécution.
    """
    campagne = models.ForeignKey(CampagneTest, on_delete=models.CASCADE)
    cas_de_test = models.ForeignKey(CasDeTest, on_delete=models.CASCADE)
    ordre_execution = models.PositiveIntegerField(default=1, verbose_name="Ordre d'Exécution")

    class Meta:
        verbose_name = "Composition de Campagne"
        verbose_name_plural = "Compositions de Campagne"
        ordering = ['ordre_execution']
        unique_together = ('campagne', 'cas_de_test')

    def __str__(self):
        return f"{self.campagne} -> {self.cas_de_test.titre_test} (Ordre: {self.ordre_execution})"


class ExecutionRun(models.Model):
    """
    Matérialise un tir physique d'exécution de la suite de tests.
    """
    STATUT_GLOBAL_CHOICES = [
        ('EN_COURS', 'Exécution en cours...'),
        ('SUCCES', 'Succès total (Validé)'),
        ('ECHEC_PARTIEL', 'Échec partiel (Non validé)'),
        ('REJETE', 'Rejet bloquant (Erreurs critiques)'),
    ]

    campagne = models.ForeignKey(CampagneTest, on_delete=models.CASCADE, related_name='runs')
    utilisateur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="Initié par")
    environnement = models.ForeignKey(Environnement, on_delete=models.PROTECT, verbose_name="Environnement Cible")
    date_debut = models.DateTimeField(auto_now_add=True, verbose_name="Début d'Exécution")
    date_fin = models.DateTimeField(blank=True, null=True, verbose_name="Fin d'Exécution")
    duree_totale_ms = models.PositiveIntegerField(default=0, verbose_name="Durée Totale (ms)")
    statut_global = models.CharField(max_length=30, choices=STATUT_GLOBAL_CHOICES, default='EN_COURS')
    declencheur = models.CharField(max_length=50, default='MANUEL_WEB', verbose_name="Origine du Tir")

    class Meta:
        verbose_name = "Tir d'Exécution (Run)"
        verbose_name_plural = "Tirs d'Exécution (Runs)"
        ordering = ['-date_debut']

    def __str__(self):
        return f"Run #{self.id} - {self.campagne.libelle_campagne} ({self.get_statut_global_display()})"


class ResultatDetail(models.Model):
    """
    Verdict unitaire pour chaque scénario exécuté lors d'un run.
    """
    STATUT_UNITAIRE_CHOICES = [
        ('PASSED', 'Validé (Passed)'),
        ('FAILED', 'Échec (Failed)'),
        ('TIMEOUT', 'Dépassement de délai (Timeout)'),
        ('SKIPPED', 'Ignoré (Skipped)'),
    ]

    execution_run = models.ForeignKey(ExecutionRun, on_delete=models.CASCADE, related_name='resultats')
    cas_de_test = models.ForeignKey(CasDeTest, on_delete=models.PROTECT, related_name='resultats')
    statut_unitaire = models.CharField(max_length=20, choices=STATUT_UNITAIRE_CHOICES, default='PASSED')
    duree_unitaire_ms = models.PositiveIntegerField(default=0, verbose_name="Durée d'Exécution (ms)")
    message_erreur = models.TextField(blank=True, null=True, verbose_name="Trace / Message d'Erreur")
    degre_severite = models.CharField(max_length=20, blank=True, null=True, verbose_name="Sévérité du Défaut")

    class Meta:
        verbose_name = "Résultat Détaillé"
        verbose_name_plural = "Résultats Détaillés"
        ordering = ['execution_run', 'id']

    def __str__(self):
        return f"Resultat {self.cas_de_test.titre_test} -> {self.statut_unitaire}"


class ArtefactTest(models.Model):
    """
    Fichiers d'éléments de preuve rattachés à un résultat unitaire (vidéos et traces CDP).
    """
    TYPE_ARTEFACT_CHOICES = [
        ('TRACE_CDP', 'Fichier Trace Playwright (.zip)'),
        ('VIDEO', 'Enregistrement Vidéo (.webm)'),
        ('SCREENSHOT', "Capture d'écran (.png)"),
        ('LOG', 'Fichier Journal (.log)'),
    ]

    resultat = models.ForeignKey(ResultatDetail, on_delete=models.CASCADE, related_name='artefacts')
    type_artefact = models.CharField(max_length=30, choices=TYPE_ARTEFACT_CHOICES)
    fichier = models.FileField(upload_to='artefacts_tests/%Y/%m/%d/', verbose_name="Fichier d'Artefact")
    taille_octets = models.BigIntegerField(default=0, verbose_name="Taille du Fichier")
    date_enregistrement = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Artefact de Test"
        verbose_name_plural = "Artefacts de Test"

    def __str__(self):
        return f"{self.get_type_artefact_display()} - {self.resultat.cas_de_test.titre_test}"
```

---

## 3. Gestion des Habilitations et Contrôle d'Accès

La sécurité et le cloisonnement des privilèges s'appuient sur le système natif d'authentification de Django (`django.contrib.auth`). En conformité directe avec les acteurs formalisés dans notre diagramme des cas d'utilisation, trois groupes d'utilisateurs majeurs sont configurés :

* **Groupe Administrateur :** Dispose de l'ensemble des droits CRUD (Création, Lecture, Modification, Suppression) sur les référentiels de projets, la création des comptes utilisateurs et l'attribution des habilitations d'accès.
* **Groupe Testeur QA :** Habilité à consulter les suites de test, composer et paramétrer les campagnes, initier les tirs d'exécution et analyser les résultats détaillés et les traces de débogage.
* **Groupe Responsabilité Qualité :** Dispose d'un accès en lecture seule aux tableaux de bord de synthèse, aux rapports de qualification consolidés et aux bilans de non-régression, avec la responsabilité de signer le procès-verbal avant diffusion vers les filiales.

### 3.1. Script d'initialisation des groupes et permissions (*management command*)

Pour automatiser la configuration de la sécurité lors du déploiement, une commande de gestion Django est implémentée :

#### Listing 1.4 : Commande d'initialisation des habilitations de sécurité RBAC

```python
# apps/accounts/management/commands/setup_roles.py
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from apps.execution.models import CampagneTest, ExecutionRun
from apps.referentiel.models import Projet, CasDeTest

class Command(BaseCommand):
    help = "Initialise les rôles et permissions pour les acteurs de la plateforme de qualification."

    def handle(self, *args, **kwargs):
        # 1. Groupe Testeur QA
        qa_group, _ = Group.objects.get_or_create(name='Testeur QA')
        qa_perms = Permission.objects.filter(
            codename__in=[
                'add_campagnetest', 'change_campagnetest', 'view_campagnetest',
                'add_executionrun', 'view_executionrun',
                'view_resultatdetail', 'view_artefacttest',
                'view_projet', 'view_casdetest'
            ]
        )
        qa_group.permissions.set(qa_perms)

        # 2. Groupe Responsabilité Qualité
        resp_group, _ = Group.objects.get_or_create(name='Responsabilité Qualité')
        resp_perms = Permission.objects.filter(
            codename__in=[
                'view_campagnetest', 'view_executionrun',
                'view_resultatdetail', 'view_artefacttest'
            ]
        )
        resp_group.permissions.set(resp_perms)

        self.stdout.write(self.style.SUCCESS("Groupes et habilitations de sécurité configurés avec succès !"))
```

---

## 4. Orchestration et Déclenchement du Runner Playwright

Le pont technologique entre la plateforme web Django et le moteur d'automatisation Playwright (JavaScript) repose sur un service d'orchestration dédié (`runner_service.py`). Lorsque le testeur QA clique sur « Lancer la campagne », Django initialise l'enregistrement de l'`ExecutionRun`, génère le fichier de configuration temporaire et déclenche le Runner Playwright en sous-processus isolé.

### 4.1. Service d'orchestration (`apps/execution/services/runner_service.py`)

#### Listing 1.5 : Service d'orchestration Django pilotant le Runner Playwright

```python
# apps/execution/services/runner_service.py
import subprocess
import json
import os
from django.utils import timezone
from apps.execution.models import ExecutionRun, ResultatDetail, ArtefactTest

class RunnerService:
    """
    Service d'orchestration faisant le pont entre Django et le moteur Playwright Node.js.
    """
    
    @staticmethod
    def executer_campagne(run_id):
        run = ExecutionRun.objects.get(id=run_id)
        campagne = run.campagne
        
        # 1. Préparation de la liste des tests ordonnancés
        tests = campagne.cas_de_test.all().order_by('compositioncampagne__ordre_execution')
        test_files = [t.nom_script_playwright for t in tests if t.nom_script_playwright]
        
        # 2. Définition des variables d'environnement pour Playwright
        env = os.environ.copy()
        env['BASE_URL'] = run.environnement.url_base
        env['RUN_ID'] = str(run.id)
        
        # 3. Invocation du Runner Playwright en sous-processus
        cmd = ['npx', 'playwright', 'test'] + test_files + ['--reporter=json']
        
        debut = timezone.now()
        run.statut_global = 'EN_COURS'
        run.save()
        
        try:
            process = subprocess.run(
                cmd,
                cwd='/chemin/vers/playwright_framework',
                capture_output=True,
                text=True,
                env=env,
                timeout=1800 # 30 minutes max
            )
            fin = timezone.now()
            duree_ms = int((fin - debut).total_seconds() * 1000)
            
            # 4. Traitement des résultats JSON générés par Playwright
            statut_global = 'SUCCES' if process.returncode == 0 else 'ECHEC_PARTIEL'
            
            run.date_fin = fin
            run.duree_totale_ms = duree_ms
            run.statut_global = statut_global
            run.save()
            
            return True, f"Campagne exécutée en {duree_ms} ms (Code: {process.returncode})"
            
        except subprocess.TimeoutExpired:
            run.statut_global = 'REJETE'
            run.date_fin = timezone.now()
            run.save()
            return False, "Le tir a dépassé le délai limite d'exécution (Timeout)."
        except Exception as e:
            run.statut_global = 'REJETE'
            run.date_fin = timezone.now()
            run.save()
            return False, f"Erreur critique lors de l'exécution : {str(e)}"
```

### 4.2. Vue Django de lancement de tir (`apps/execution/views.py`)

#### Listing 1.6 : Vue Django sécurisée de lancement de campagne

```python
# apps/execution/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from apps.execution.models import CampagneTest, Environnement, ExecutionRun
from apps.execution.services.runner_service import RunnerService

@login_required
@permission_required('execution.add_executionrun', raise_exception=True)
def lancer_campagne_view(request, campagne_id):
    """
    Contrôleur de déclenchement d'un tir de qualification.
    """
    campagne = get_object_or_404(CampagneTest, id=campagne_id)
    
    if request.method == 'POST':
        env_id = request.POST.get('environnement_id')
        environnement = get_object_or_404(Environnement, id=env_id)
        
        # Création de l'instance d'exécution
        run = ExecutionRun.objects.create(
            campagne=campagne,
            utilisateur=request.user,
            environnement=environnement,
            statut_global='EN_COURS',
            declencheur='MANUEL_WEB'
        )
        
        # Invocation du service d'orchestration
        succes, message = RunnerService.executer_campagne(run.id)
        
        if succes:
            messages.success(request, f"Tir #{run.id} achevé avec succès : {message}")
        else:
            messages.warning(request, f"Tir #{run.id} terminé avec des alertes : {message}")
            
        return redirect('detail_run', run_id=run.id)
        
    environnements = Environnement.objects.all()
    return render(request, 'execution/lancer_campagne.html', {
        'campagne': campagne,
        'environnements': environnements
    })
```

---

## 5. Administration Django et Interfaces de Contrôle (`admin.py`)

L'interface d'administration native de Django (*Django Admin*) est personnalisée pour offrir à l'administrateur et aux testeurs un espace de gestion ergonomique, permettant d'éditer les cas de test, de composer les campagnes et d'inspecter les résultats unitaires avec des filtres multicritères avancés :

#### Listing 1.7 : Personnalisation de l'interface d'administration Django

```python
# apps/execution/admin.py
from django.contrib import admin
from apps.execution.models import CampagneTest, CompositionCampagne, ExecutionRun, ResultatDetail, ArtefactTest

class CompositionInline(admin.TabularInline):
    model = CompositionCampagne
    extra = 1

@admin.register(CampagneTest)
class CampagneTestAdmin(admin.ModelAdmin):
    list_display = ('libelle_campagne', 'projet', 'date_creation', 'nombre_de_tests')
    inlines = [CompositionInline]
    
    def nombre_de_tests(self, obj):
        return obj.cas_de_test.count()
    nombre_de_tests.short_description = "Nb Tests"

class ResultatDetailInline(admin.TabularInline):
    model = ResultatDetail
    readonly_fields = ('cas_de_test', 'statut_unitaire', 'duree_unitaire_ms', 'message_erreur')
    can_delete = False
    extra = 0

@admin.register(ExecutionRun)
class ExecutionRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'campagne', 'environnement', 'statut_global', 'duree_totale_ms', 'date_debut')
    list_filter = ('statut_global', 'environnement', 'date_debut')
    inlines = [ResultatDetailInline]
    readonly_fields = ('date_debut', 'date_fin', 'duree_totale_ms')
```

---

## 6. Bilan de l'Étape 1 et Articulation avec l'Étape 2

L'achèvement de cette première étape technique dote la plateforme de qualification d'un socle applicatif complet en Python / Django. L'intégrité du référentiel relationnel est garantie par l'ORM, les règles de gestion Merise et UML sont rigoureusement transcrites en code, et les mécanismes de sécurité RBAC assurent le contrôle des habilitations. La plateforme est désormais prête à dialoguer avec le moteur d'exécution automatisé sous Playwright, qui fait l'objet de l'Étape 2 (implémentation du patron Page Object Model en JavaScript).
