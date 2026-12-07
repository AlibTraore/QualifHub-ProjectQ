from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User

from config.models import (
    Projet,
    ApplicationCible,
    Environnement,
    CasDeTest,
    EtapeTest,
    CampagneTest,
    ExecutionRun,
    ResultatDetail,
    ResultatEtape,
    ArtefactTest,
)
from django.core.files.base import ContentFile


class ListeErreursTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("qa_err", "qa_err@test.local", "secret123")
        self.projet = Projet.objects.create(code_projet="PRJ-ERR", nom_projet="Projet Erreurs")
        self.app = ApplicationCible.objects.create(projet=self.projet, nom_app="App Principale")
        self.other_app = ApplicationCible.objects.create(projet=self.projet, nom_app="Autre App")

        self.env = Environnement.objects.create(
            application=self.app,
            nom_environnement="Recette",
            type_environnement="RECETTE",
            url_base="https://recette.local",
        )
        self.other_env = Environnement.objects.create(
            application=self.other_app,
            nom_environnement="Prod",
            type_environnement="PROD",
            url_base="https://prod.local",
        )

        self.cas_ok = CasDeTest.objects.create(
            application=self.app, titre_test="Cas Succès Invisible", description="OK"
        )
        self.cas_ko = CasDeTest.objects.create(
            application=self.app, titre_test="Cas Paiement KO", description="KO"
        )
        self.etape_ko = EtapeTest.objects.create(
            cas_test=self.cas_ko, ordre=2, action="CLICK", cible="#btn-payer"
        )
        self.cas_other_ko = CasDeTest.objects.create(
            application=self.other_app, titre_test="Erreur Autre App", description="Autre"
        )

        self.camp = CampagneTest.objects.create(
            application=self.app, libelle_campagne="Campagne Recette", environnement=self.env
        )
        self.other_camp = CampagneTest.objects.create(
            application=self.other_app, libelle_campagne="Campagne Autre", environnement=self.other_env
        )

        self.run_ok = ExecutionRun.objects.create(
            campagne=self.camp, environnement=self.env, statut_global="SUCCES"
        )
        ResultatDetail.objects.create(
            execution_run=self.run_ok, cas_de_test=self.cas_ok, statut_unitaire="PASSED"
        )

        self.run_ko = ExecutionRun.objects.create(
            campagne=self.camp, environnement=self.env, statut_global="ECHEC_PARTIEL"
        )
        ResultatDetail.objects.create(
            execution_run=self.run_ko, cas_de_test=self.cas_ok, statut_unitaire="PASSED"
        )
        res_ko = ResultatDetail.objects.create(
            execution_run=self.run_ko,
            cas_de_test=self.cas_ko,
            statut_unitaire="FAILED",
            message_erreur="TimeoutError: #btn-payer introuvable",
        )
        ArtefactTest.objects.create(
            projet=self.projet,
            application=self.app,
            resultat=res_ko,
            type_artefact="SCREENSHOT",
            fichier=ContentFile(b"fake-png-bytes", name="err_payer.png"),
            taille_octets=14,
        )
        ResultatEtape.objects.create(
            execution_run=self.run_ko,
            etape_de_test=self.etape_ko,
            statut_etape="FAILED",
            message_erreur="TimeoutError: #btn-payer introuvable",
        )

        self.run_other = ExecutionRun.objects.create(
            campagne=self.other_camp, environnement=self.other_env, statut_global="ECHEC_PARTIEL"
        )
        ResultatDetail.objects.create(
            execution_run=self.run_other,
            cas_de_test=self.cas_other_ko,
            statut_unitaire="FAILED",
            message_erreur="Erreur hors périmètre",
        )

        self.client = Client()
        self.client.force_login(self.user)
        self.client.get(reverse("workspace_application", args=[self.app.id]))

    def test_liste_erreurs_filtre_uniquement_erreurs_app_active(self):
        resp = self.client.get(reverse("liste_erreurs"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Cas Paiement KO")
        self.assertContains(resp, "#btn-payer")
        self.assertContains(resp, "Délai dépassé")
        self.assertContains(resp, "Artefact (1)")
        self.assertContains(resp, "err_payer")
        self.assertNotContains(resp, "TimeoutError: #btn-payer introuvable")
        self.assertNotContains(resp, "Cas Succès Invisible")
        self.assertNotContains(resp, "Erreur Autre App")
        self.assertEqual(resp.context["nb_erreurs"], 1)
        self.assertEqual(resp.context["nb_failed"], 1)
        self.assertEqual(resp.context["nb_timeout"], 0)
