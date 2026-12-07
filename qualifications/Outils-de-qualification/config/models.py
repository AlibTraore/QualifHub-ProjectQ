from django.db import models, transaction
from django.db.models import Case, When, IntegerField
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User


#REFERENCIEL
class Projet(models.Model):
    """
    Représente un projet informatique (ex: projet bancaire Mediasoft Lafayette).
    """
    code_projet = models.CharField(
        max_length=20,
        unique=True,
        verbose_name="Code Projet",
        help_text="Ex: PRJ-01"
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
    Application cible soumise aux tests de qualification.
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
        blank=True,
        default="",
        verbose_name="URL par défaut (optionnel)",
        help_text="Les URLs par palier sont portées par les Environnements de l'application."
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
    Playlist / regroupement libre de cas de test pour une application
    (ex: Suite Auth, Smoke Matinal, Non-Régression Virement).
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
        verbose_name="Description"
    )
    cas_inclus = models.ManyToManyField(
        'CasDeTest',
        through='CompositionSuite',
        related_name='suites_playlist',
        blank=True,
        verbose_name="Cas de Test Inclus (Playlist)"
    )

    class Meta:
        verbose_name = "Suite de Test"
        verbose_name_plural = "Suites de Test"
        ordering = ['nom_suite']

    def get_cas_ordonnes(self):
        """
        Retourne les cas de test de cette suite dans l'ordre défini par CompositionSuite.
        """
        return (
            self.cas_inclus.select_related('application', 'prerequis')
            .order_by('compositions_suite__ordre_execution', 'compositions_suite__id')
        )

    def synchroniser_cas(self, cas_ids):
        """
        Met à jour la composition ordonnée (CompositionSuite) de cette suite
        à partir d'une liste ordonnée d'identifiants CasDeTest de la même application.
        """
        ids_nettoyes = []
        vus = set()
        for cid in cas_ids:
            try:
                cid_int = int(cid)
            except (TypeError, ValueError):
                continue
            if cid_int not in vus:
                vus.add(cid_int)
                ids_nettoyes.append(cid_int)

        valides = set(
            CasDeTest.objects.filter(
                id__in=ids_nettoyes,
                application_id=self.application_id,
            ).values_list('id', flat=True)
        )
        ids_ordonnes = [cid for cid in ids_nettoyes if cid in valides]

        with transaction.atomic():
            self.compositions.exclude(cas_de_test_id__in=ids_ordonnes).delete()
            existantes = {
                comp.cas_de_test_id: comp
                for comp in self.compositions.all()
            }
            for position, cid in enumerate(ids_ordonnes, start=1):
                if cid in existantes:
                    comp = existantes[cid]
                    if comp.ordre_execution != position:
                        comp.ordre_execution = position
                        comp.save(update_fields=['ordre_execution'])
                else:
                    CompositionSuite.objects.create(
                        suite=self,
                        cas_de_test_id=cid,
                        ordre_execution=position,
                    )

    def __str__(self):
        return f"{self.nom_suite} - {self.application.nom_app}"


class CasDeTest(models.Model):
    """
    Scénario ou parcours de test rattaché directement au catalogue d'une Application Cible.
    Peut être inclus dans zéro, une ou plusieurs Suites de Test (Playlists).
    """
    CHOIX_PRIORITE = [
        ('P1', 'Critique '),
        ('P2', 'Majeur '),
        ('P3', 'Mineur '),
    ]

    CHOIX_TYPE_TEST = [
        ('SMOKE', 'Smoke Test'),
        ('E2E', 'Bout en Bout'),
        ('REGRESSION', 'Non-Régression'),
    ]

    application = models.ForeignKey(
        ApplicationCible,
        on_delete=models.CASCADE,
        related_name='cas_de_test',
        verbose_name="Application Cible",
        null=True,
        blank=False
    )
    suite = models.ForeignKey(
        SuiteDeTest,
        on_delete=models.SET_NULL,
        related_name='cas_de_test',
        verbose_name="Suite d'origine (legacy)",
        null=True,
        blank=True
    )
    prerequis = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='dependants',
        verbose_name="Cas Pré-requis (E2E)"
    )
    titre_test = models.CharField(
        max_length=255,
        verbose_name="Titre du Cas de Test"
    )
    description = models.TextField(
        verbose_name="description"
    )
    niveau_priorite = models.CharField(
        max_length=10,
        choices=CHOIX_PRIORITE,
        default='P1',
        verbose_name="Niveau de Priorité"
    )
    type_test = models.CharField(
        max_length=30,
        choices=CHOIX_TYPE_TEST,
        default='E2E',
        verbose_name="Type de Qualification"
    )
    ordre = models.PositiveIntegerField(
        default=1,
        verbose_name="Ordre d'exécution"
    )

    class Meta:
        verbose_name = "Cas de Test"
        verbose_name_plural = "Cas de Test"
        ordering = ['ordre', 'id']

    def clean(self):
        super().clean()
        if self.prerequis_id:
            if self.pk and self.prerequis_id == self.pk:
                raise ValidationError({"prerequis": "Un cas de test ne peut pas être son propre pré-requis."})
            if self.application_id and self.prerequis.application_id and self.prerequis.application_id != self.application_id:
                raise ValidationError({"prerequis": "Le cas pré-requis doit appartenir à la même application cible."})
            # Détection de cycle (A -> B -> ... -> A)
            courant = self.prerequis
            vus = {self.pk} if self.pk else set()
            while courant is not None:
                if courant.pk in vus:
                    raise ValidationError({"prerequis": "Dépendance circulaire détectée dans la chaîne des pré-requis."})
                vus.add(courant.pk)
                courant = courant.prerequis

    def get_chaine_prerequis(self):
        """
        Retourne la liste ordonnée des pré-requis en amont (du plus ancien au pré-requis direct),
        avec garde anti-cycle.
        """
        chaine = []
        vus = {self.pk} if self.pk else set()
        courant = self.prerequis
        while courant is not None and courant.pk not in vus:
            vus.add(courant.pk)
            chaine.append(courant)
            courant = courant.prerequis
        chaine.reverse()
        return chaine

    def save(self, *args, **kwargs):
        if not self.application_id and self.suite_id and self.suite:
            self.application_id = self.suite.application_id
        super().save(*args, **kwargs)

    def __str__(self):
        try:
            app_nom = self.application.nom_app if self.application_id else self.suite.application.nom_app
            return f"#{self.ordre} - [{app_nom}] {self.titre_test}"
        except Exception:
            return f"#{self.ordre} - {self.titre_test}"


class CompositionSuite(models.Model):
    """
    Table de liaison ordonnée entre une SuiteDeTest (Playlist) et ses CasDeTest.
    """
    suite = models.ForeignKey(
        SuiteDeTest,
        on_delete=models.CASCADE,
        related_name='compositions',
        verbose_name="Suite de Test"
    )
    cas_de_test = models.ForeignKey(
        CasDeTest,
        on_delete=models.CASCADE,
        related_name='compositions_suite',
        verbose_name="Cas de Test"
    )
    ordre_execution = models.PositiveIntegerField(
        default=1,
        verbose_name="Ordre d'exécution dans la suite"
    )

    class Meta:
        verbose_name = "Composition de Suite"
        verbose_name_plural = "Compositions de Suites"
        ordering = ['ordre_execution', 'id']
        unique_together = ('suite', 'cas_de_test')

    def __str__(self):
        return f"{self.suite.nom_suite} · #{self.ordre_execution} {self.cas_de_test.titre_test}"


class EtapeTest(models.Model):
    """
    Étape élémentaire d'un cas de test, traduisible en action Playwright.
    """
    ACTIONS = [
        ("GOTO", "Accéder à une URL"),
        ("CLICK", "Cliquer"),
        ("FILL", "Saisir du texte"),
        ("VIRTUAL_KEYBOARD", "Saisir via clavier virtuel"),
        ("SELECT", "Sélectionner une option"),
        ("CHECK", "Cocher"),
        ("UNCHECK", "Décocher"),
        ("PRESS", "Appuyer sur une touche"),
        ("ASSERT_TEXT", "Vérifier un texte"),
        ("ASSERT_VALUE", "Vérifier une valeur"),
        ("ASSERT_VISIBLE", "Vérifier la visibilité"),
        ("ASSERT_URL", "Vérifier l'URL"),
        ("SCREENSHOT", "Prendre une capture"),
        ("WAIT", "Attendre"),
    ]

    cas_test = models.ForeignKey(
        CasDeTest,
        on_delete=models.CASCADE,
        related_name="etapes"
    )

    ordre = models.PositiveIntegerField(
        default=1
    )

    action = models.CharField(
        max_length=30,
        choices=ACTIONS
    )

    cible = models.CharField(
        max_length=500,
        blank=True,
        help_text="Locator Playwright : CSS, XPath, texte, etc."
    )

    valeur = models.TextField(
        blank=True,
        help_text="Donnée à saisir ou valeur à vérifier."
    )

    resultat_attendu = models.TextField(
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    class Meta:
        verbose_name = "Étape de Test"
        verbose_name_plural = "Étapes de Test"
        ordering = ["cas_test", "ordre", "id"]

    def __str__(self):
        return (
            f"{self.cas_test.titre_test} - "
            f"Étape {self.ordre} - "
            f"{self.get_action_display()}"
        )


#TESTEXECUTION

class Environnement(models.Model):
    """
    Environnement hébergeant une Application Cible lors des tests (Recette, Préprod, Prod).
    """
    CHOIX_TYPE_ENV = [
        ('RECETTE', 'Recette'),
        ('PREPROD', 'Pré-production'),
        ('PROD', 'Production '),
    ]
    application = models.ForeignKey(
        ApplicationCible,
        on_delete=models.CASCADE,
        related_name='environnements',
        verbose_name="Application Cible",
        null=True,
        blank=False
    )

    nom_environnement = models.CharField(
        max_length=100,
        verbose_name="Nom de l'Environnement"
    )
    type_environnement = models.CharField(
        max_length=30,
        choices=CHOIX_TYPE_ENV,
        default='RECETTE'
    )
    url_base = models.URLField(
        max_length=255,
        verbose_name="URL de Déploiement"
    )

    class Meta:
        verbose_name = "Environnement"
        verbose_name_plural = "Environnements"

    @property
    def projet(self):
        return self.application.projet if self.application_id else None

    def __str__(self):
        return f"{self.nom_environnement} ({self.get_type_environnement_display()})"


class CampagneTest(models.Model):
    """
    Campagne de qualification rattachée directement à une Application Cible.
    Elle rassemble les cas de test de cette application à exécuter sur l'un de ses environnements.
    """
    CHOIX_STATUT_CAMPAGNE = [
        ('PLANIFIEE', 'Planifiée'),
        ('EN_COURS', 'Exécution en cours...'),
        ('SUCCES', 'Succès total'),
        ('ECHEC_PARTIEL', 'Échec partiel'),
        ('REJETE', 'Rejet bloquant'),
        ('ANNULEE', 'Annulée'),
    ]

    application = models.ForeignKey(
        ApplicationCible,
        on_delete=models.CASCADE,
        related_name="campagnes",
        verbose_name="Application Cible",
        null=True,
        blank=False
    )
    libelle_campagne = models.CharField(
        max_length=150,
        verbose_name="Libellé de la Campagne"
    )
    environnement = models.ForeignKey(
        Environnement,
        on_delete=models.CASCADE,
        related_name="campagnes",
        verbose_name="Environnement Cible",
        null=True,
        blank=False
    )
    suite_de_test = models.ForeignKey(
        SuiteDeTest,
        on_delete=models.CASCADE,
        related_name="campagnes",
        verbose_name="Suite de Test",
        null=True,
        blank=True
    )
    cas_de_test = models.ManyToManyField(
        CasDeTest,
        blank=True,
        related_name="campagnes",
        verbose_name="Cas de Test Inclus",
    )
    statut_campagne = models.CharField(
        max_length=20,
        choices=CHOIX_STATUT_CAMPAGNE,
        default='PLANIFIEE',
        verbose_name="Statut de la Campagne"
    )
    description = models.TextField(
        blank=True,
        verbose_name="Description de la Campagne"
    )
    date_creation = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Date de Création"
    )

    class Meta:
        verbose_name = "Campagne de Test"
        verbose_name_plural = "Campagnes de Test"
        ordering = ['-date_creation']

    @property
    def projet(self):
        return self.application.projet if self.application_id else None

    def get_cas_de_test(self):
        """
        Retourne le QuerySet des cas de test à exécuter :
        union des cas de la suite (playlist ordonnée CompositionSuite) et des cas
        spécifiquement sélectionnés, sans doublons, en respectant l'ordre de la playlist
        puis l'ordre catalogue des cas additionnels.
        """
        ordered_ids = []
        seen = set()

        if self.suite_de_test_id:
            suite_ids = list(
                CompositionSuite.objects.filter(suite_id=self.suite_de_test_id)
                .order_by('ordre_execution', 'id')
                .values_list('cas_de_test_id', flat=True)
            )
            for cid in suite_ids:
                if cid not in seen:
                    seen.add(cid)
                    ordered_ids.append(cid)

        extra_ids = list(
            self.cas_de_test.order_by('ordre', 'id').values_list('id', flat=True)
        )
        for cid in extra_ids:
            if cid not in seen:
                seen.add(cid)
                ordered_ids.append(cid)

        if not ordered_ids:
            return CasDeTest.objects.none()

        preservation_ordre = Case(
            *[When(id=cid, then=pos) for pos, cid in enumerate(ordered_ids)],
            output_field=IntegerField(),
        )
        return CasDeTest.objects.filter(id__in=ordered_ids).order_by(preservation_ordre)

    def __str__(self):
        app_nom = self.application.nom_app if self.application else "Sans Application"
        return f"{self.libelle_campagne} [{app_nom}] ({self.get_statut_campagne_display()})"


class ExecutionRun(models.Model):
    """
    Représente un tir d'exécution lancé sur une campagne.
    """

    CHOIX_STATUT_GLOBAL = [
        ('EN_COURS', 'Exécution en cours...'),
        ('SUCCES', 'Succès total'),
        ('ECHEC_PARTIEL', 'Échec partiel'),
        ('REJETE', 'Rejet bloquant'),
    ]

    campagne = models.ForeignKey(
        CampagneTest,
        on_delete=models.CASCADE,
        related_name='runs'
    )
    utilisateur = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Initié par"
    )
    environnement = models.ForeignKey(
        Environnement,
        on_delete=models.CASCADE,
        verbose_name="Environnement Cible"
    )

    date_debut = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Début d'Exécution"
    )
    date_fin = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Fin d'Exécution"
    )
    duree_totale_ms = models.PositiveIntegerField(
        default=0,
        verbose_name="Durée Totale (ms)"
    )
    statut_global = models.CharField(
        max_length=30,
        choices=CHOIX_STATUT_GLOBAL,
        default='EN_COURS'
    )
    declencheur = models.CharField(
        max_length=50,
        default='MANUEL_WEB',
        verbose_name="Origine du Tir"
    )

    class Meta:
        verbose_name = "Tir d'Exécution (Run)"
        verbose_name_plural = "Tirs d'Exécution (Runs)"
        ordering = ['-date_debut']
        

    def __str__(self):
        return f"Run #{self.id} - {self.campagne.libelle_campagne} ({self.get_statut_global_display()})"


class ResultatDetail(models.Model):
    """
    Verdict unitaire pour chaque scénario de test d'un run.
    """
    STATUT_UNITAIRE_CHOICES = [
        ('PASSED', 'Validé '),
        ('FAILED', 'Échec '),
        ('TIMEOUT', 'Dépassement de délai '),
        ('SKIPPED', 'Ignoré '),
    ]

    execution_run = models.ForeignKey(
        ExecutionRun,
        on_delete=models.CASCADE,
        related_name='resultats'
    )
    cas_de_test = models.ForeignKey(
        CasDeTest,
        on_delete=models.CASCADE,
        related_name='resultats'
    )
    statut_unitaire = models.CharField(
        max_length=20,
        choices=STATUT_UNITAIRE_CHOICES,
        default='PASSED'
    )
    duree_unitaire_ms = models.PositiveIntegerField(
        default=0,
        verbose_name="Durée d'Exécution (ms)"
    )
    message_erreur = models.TextField(
        blank=True,
        null=True,
        verbose_name="Trace / Message d'Erreur"
    )
    degre_severite = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name="Sévérité du Défaut"
    )

    class Meta:
        verbose_name = "Résultat Détaillé"
        verbose_name_plural = "Résultats Détaillés"
        ordering = ['execution_run', 'id']
        permissions = [
            ("view_erreurs_execution", "Peut consulter la page des erreurs d'exécution"),
        ]

    def __str__(self):
        return f"Resultat {self.cas_de_test.titre_test} -> {self.statut_unitaire}"


class ResultatEtape(models.Model):
    STATUT_ETAPE = [
        ('PASSED', 'Validé '),
        ('FAILED', 'Échec '),
        ('TIMEOUT', 'Dépassement de délai '),
        ('SKIPPED', 'Ignoré '),
    ]
    execution_run = models.ForeignKey(
        ExecutionRun,
        on_delete=models.CASCADE,
        related_name='resultats_etapes'
    )
    etape_de_test = models.ForeignKey(
        EtapeTest,
        on_delete=models.CASCADE,
        related_name='resultats'
    )
    statut_etape = models.CharField(
        max_length=20,
        choices=STATUT_ETAPE,
        default='PASSED'
    )
    duree_unitaire_ms = models.PositiveIntegerField(
        default=0,
        verbose_name="Durée d'Exécution (ms)"
    )
    message_erreur = models.TextField(
        blank=True,
        null=True,
        verbose_name="Trace / Message d'Erreur"
    )
    degre_severite = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name="Sévérité du Défaut"
    )

    class Meta:
        verbose_name = "Résultat Détaillé"
        verbose_name_plural = "Résultats Détaillés"
        ordering = ['execution_run', 'id']

    def __str__(self):
        try:
            return f"Résultat Étape #{self.etape_de_test.ordre} ({self.etape_de_test.get_action_display()}) -> {self.statut_etape}"
        except Exception:
            return f"Résultat Étape #{self.id} -> {self.statut_etape}"
    
class ArtefactTest(models.Model):
    """
    Éléments de preuve d'un test (trace Playwright, vidéo, capture, logs).
    """
    TYPE_ARTEFACT_CHOICES = [
        ('TRACE_CDP', 'Fichier Trace Playwright (.zip)'),
        ('VIDEO', 'Enregistrement Vidéo (.webm)'),
        ('SCREENSHOT', "Capture d'écran (.png)"),
        ('LOG', 'Fichier Journal (.log)'),
    ]
    projet = models.ForeignKey(
        Projet,
        on_delete=models.CASCADE,
        related_name='artefacts',
        verbose_name="Projet",
        null=True,
        blank=True
    )
    application = models.ForeignKey(
        ApplicationCible,
        on_delete=models.CASCADE,
        related_name='artefacts',
        verbose_name="Application Cible",
        null=True,
        blank=True
    )
    
    resultat = models.ForeignKey(
        ResultatDetail,
        on_delete=models.CASCADE,
        related_name='artefacts'
    )
    type_artefact = models.CharField(
        max_length=30,
        choices=TYPE_ARTEFACT_CHOICES
    )
    fichier = models.FileField(
        upload_to='artefacts_tests/%Y/%m/%d/',
        verbose_name="Fichier d'Artefact"
    )
    taille_octets = models.BigIntegerField(
        default=0,
        verbose_name="Taille du Fichier"
    )
    date_enregistrement = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        verbose_name = "Artefact de Test"
        verbose_name_plural = "Artefacts de Test"

    def __str__(self):
        return f"{self.get_type_artefact_display()} - {self.resultat.cas_de_test.titre_test}"
