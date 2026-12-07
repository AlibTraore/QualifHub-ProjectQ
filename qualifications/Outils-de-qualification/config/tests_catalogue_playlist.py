from django.test import TestCase, Client
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User

from config.models import (
    Projet,
    ApplicationCible,
    Environnement,
    SuiteDeTest,
    CompositionSuite,
    CasDeTest,
    EtapeTest,
    CampagneTest,
)
from config.services.prerequis_service import (
    analyser_prerequis,
    resoudre_ordre_avec_prerequis,
)


class CataloguePlaylistPrerequisTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("qa_admin", "qa@test.local", "secret123")
        self.projet = Projet.objects.create(code_projet="PRJ-TST", nom_projet="Projet Test")
        self.app = ApplicationCible.objects.create(
            projet=self.projet, nom_app="Portail Test", version_app="1.0.0"
        )
        self.other_app = ApplicationCible.objects.create(
            projet=self.projet, nom_app="Autre App", version_app="1.0.0"
        )
        self.env = Environnement.objects.create(
            application=self.app,
            nom_environnement="Recette",
            type_environnement="RECETTE",
            url_base="https://recette.example.local",
        )

        # Cas créés directement dans le catalogue de l'application (sans suite)
        self.cas_auth = CasDeTest.objects.create(
            application=self.app,
            titre_test="Authentification",
            description="Connexion utilisateur",
            niveau_priorite="P1",
            type_test="SMOKE",
            ordre=1,
        )
        self.cas_benef = CasDeTest.objects.create(
            application=self.app,
            prerequis=self.cas_auth,
            titre_test="Ajout Bénéficiaire",
            description="Créer un bénéficiaire",
            niveau_priorite="P2",
            type_test="E2E",
            ordre=2,
        )
        self.cas_virement = CasDeTest.objects.create(
            application=self.app,
            prerequis=self.cas_benef,
            titre_test="Virement SEPA",
            description="Exécuter un virement",
            niveau_priorite="P1",
            type_test="E2E",
            ordre=3,
        )
        EtapeTest.objects.create(
            cas_test=self.cas_auth, ordre=1, action="GOTO", valeur="/login"
        )

        self.client = Client()
        self.client.force_login(self.user)
        # Active le workspace de l'application en session
        self.client.get(reverse("workspace_application", args=[self.app.id]))

    def test_cas_sans_suite_dans_catalogue(self):
        self.assertIsNone(self.cas_auth.suite)
        self.assertEqual(self.cas_auth.application, self.app)
        self.assertEqual(self.app.cas_de_test.count(), 3)

    def test_prerequis_validations(self):
        # Auto-référence interdite
        self.cas_auth.prerequis = self.cas_auth
        with self.assertRaises(ValidationError):
            self.cas_auth.full_clean()

        # Cycle interdit (auth -> virement -> benef -> auth)
        self.cas_auth.prerequis = self.cas_virement
        with self.assertRaises(ValidationError):
            self.cas_auth.full_clean()

        # Pré-requis d'une autre application interdit
        cas_other = CasDeTest.objects.create(
            application=self.other_app,
            titre_test="Cas Autre App",
            description="Desc",
        )
        self.cas_auth.prerequis = cas_other
        with self.assertRaises(ValidationError):
            self.cas_auth.full_clean()

    def test_chaine_et_analyse_prerequis_transitifs(self):
        chaine = self.cas_virement.get_chaine_prerequis()
        self.assertEqual([c.id for c in chaine], [self.cas_auth.id, self.cas_benef.id])

        analyse = analyser_prerequis([self.cas_virement])
        self.assertTrue(analyse["a_des_manquants"])
        self.assertEqual([c.id for c in analyse["manquants"]], [self.cas_auth.id, self.cas_benef.id])
        self.assertEqual(
            [c.id for c in analyse["ordre_complet"]],
            [self.cas_auth.id, self.cas_benef.id, self.cas_virement.id],
        )

        resolu = resoudre_ordre_avec_prerequis([self.cas_virement, self.cas_auth], inclure_manquants=False)
        self.assertEqual([c.id for c in resolu], [self.cas_virement.id, self.cas_auth.id])

    def test_playlist_m2m_et_ordre_independant(self):
        suite_a = SuiteDeTest.objects.create(application=self.app, nom_suite="Suite A")
        suite_b = SuiteDeTest.objects.create(application=self.app, nom_suite="Suite B")

        suite_a.synchroniser_cas([self.cas_auth.id, self.cas_virement.id])
        suite_b.synchroniser_cas([self.cas_virement.id, self.cas_benef.id, self.cas_auth.id])

        self.assertEqual(
            list(suite_a.get_cas_ordonnes().values_list("id", flat=True)),
            [self.cas_auth.id, self.cas_virement.id],
        )
        self.assertEqual(
            list(suite_b.get_cas_ordonnes().values_list("id", flat=True)),
            [self.cas_virement.id, self.cas_benef.id, self.cas_auth.id],
        )
        # Même cas présent dans 2 suites sans duplication
        self.assertEqual(self.cas_virement.suites_playlist.count(), 2)

    def test_campagne_get_cas_de_test_queryset_et_ordre(self):
        suite = SuiteDeTest.objects.create(application=self.app, nom_suite="Playlist Ordre")
        suite.synchroniser_cas([self.cas_benef.id, self.cas_auth.id])

        camp = CampagneTest.objects.create(
            application=self.app,
            libelle_campagne="Campagne Mixte",
            environnement=self.env,
            suite_de_test=suite,
        )
        camp.cas_de_test.add(self.cas_virement, self.cas_auth)

        qs = camp.get_cas_de_test()
        self.assertEqual(qs.count(), 3)
        self.assertEqual(
            list(qs.prefetch_related("etapes").values_list("id", flat=True)),
            [self.cas_benef.id, self.cas_auth.id, self.cas_virement.id],
        )

    def test_vues_creer_suite_avec_inclusion_prerequis(self):
        # Création d'une suite avec uniquement cas_virement + inclure_prerequis=1
        resp = self.client.post(
            reverse("creer_suite"),
            {
                "nom_suite": "Suite Virement Auto",
                "description": "Test auto prereq",
                "cas_inclus": [str(self.cas_virement.id)],
                "cas_ordre": str(self.cas_virement.id),
                "inclure_prerequis": "1",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        suite = SuiteDeTest.objects.get(nom_suite="Suite Virement Auto")
        self.assertEqual(
            list(suite.get_cas_ordonnes().values_list("id", flat=True)),
            [self.cas_auth.id, self.cas_benef.id, self.cas_virement.id],
        )

    def test_vues_catalogue_cas_et_filtrage_suite(self):
        suite = SuiteDeTest.objects.create(application=self.app, nom_suite="Smoke")
        suite.synchroniser_cas([self.cas_auth.id])

        resp_all = self.client.get(reverse("liste_cas"))
        self.assertEqual(resp_all.status_code, 200)
        self.assertContains(resp_all, "Authentification")
        self.assertContains(resp_all, "Virement SEPA")

        resp_filtered = self.client.get(reverse("liste_cas") + f"?suite_id={suite.id}")
        self.assertEqual(resp_filtered.status_code, 200)
        self.assertContains(resp_filtered, "Authentification")
        self.assertNotContains(resp_filtered, "Virement SEPA")

    def test_vue_creer_cas_sans_suite(self):
        resp = self.client.post(
            reverse("creer_cas"),
            {
                "titre_test": "Déconnexion",
                "prerequis": str(self.cas_auth.id),
                "niveau_priorite": "P2",
                "type_test": "SMOKE",
                "description": "Se déconnecter proprement",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        nouveau = CasDeTest.objects.get(titre_test="Déconnexion")
        self.assertEqual(nouveau.application, self.app)
        self.assertEqual(nouveau.prerequis, self.cas_auth)
        self.assertIsNone(nouveau.suite)
