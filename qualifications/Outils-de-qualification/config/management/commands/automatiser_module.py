import json
import os
import sys
from django.core.management.base import BaseCommand, CommandError
from config.models import (
    Projet,
    ApplicationCible,
    Environnement,
    SuiteDeTest,
    CompositionSuite,
    CasDeTest,
    EtapeTest,
    CampagneTest,
    ExecutionRun,
)
from config.services.runner_service import PlaywrightRunnerService


class Command(BaseCommand):
    help = "Automatise la création et l'exécution d'un module de test dans ProjectQ à partir d'un fichier JSON de spécification."

    def add_arguments(self, parser):
        parser.add_argument(
            "--spec",
            type=str,
            required=True,
            help="Chemin vers le fichier JSON décrivant le module, la suite, le cas et les étapes.",
        )
        parser.add_argument(
            "--run",
            action="store_true",
            help="Déclenche immédiatement l'exécution Playwright de la campagne créée.",
        )

    def handle(self, *args, **options):
        spec_path = options["spec"]
        should_run = options["run"]

        if not os.path.exists(spec_path):
            raise CommandError(f"Le fichier de spécification '{spec_path}' est introuvable.")

        with open(spec_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.stdout.write(self.style.NOTICE("--- Début de l'automatisation du module ---"))

        # 1. Projet
        proj_data = data.get("projet", {})
        code_projet = proj_data.get("code", "PRJ-AUTO")
        nom_projet = proj_data.get("nom", "Projet Automatisé")
        projet, _ = Projet.objects.get_or_create(
            code_projet=code_projet,
            defaults={"nom_projet": nom_projet}
        )
        projet.nom_projet = nom_projet
        projet.save()
        self.stdout.write(self.style.SUCCESS(f"[Projet] : {projet}"))

        # 2. Application Cible
        app_data = data.get("application", {})
        app, _ = ApplicationCible.objects.get_or_create(
            projet=projet,
            nom_app=app_data.get("nom", "Application Web"),
            defaults={
                "version_app": app_data.get("version", "1.0.0"),
                "url_base": app_data.get("url_base", ""),
                "description": app_data.get("description", "")
            }
        )
        self.stdout.write(self.style.SUCCESS(f"[Application Cible] : {app}"))

        # 3. Environnement (rattaché à l'Application Cible)
        env_data = data.get("environnement", {})
        env, _ = Environnement.objects.get_or_create(
            application=app,
            nom_environnement=env_data.get("nom", "Recette"),
            defaults={
                "type_environnement": env_data.get("type", "RECETTE"),
                "url_base": env_data.get("url_base", app.url_base)
            }
        )
        self.stdout.write(self.style.SUCCESS(f"[Environnement] : {env}"))

        # 4. Suite de Test
        suite_data = data.get("suite", {})
        suite, _ = SuiteDeTest.objects.get_or_create(
            application=app,
            nom_suite=suite_data.get("nom", "Suite Fonctionnelle"),
            defaults={"description": suite_data.get("description", "")}
        )
        self.stdout.write(self.style.SUCCESS(f"[Suite de Test] : {suite}"))

        # 5. Cas de Test (rattaché directement à l'Application + inclus dans la Suite Playlist)
        cas_data = data.get("cas_de_test", {})
        cas, _ = CasDeTest.objects.get_or_create(
            application=app,
            titre_test=cas_data.get("titre", "Parcours Principal"),
            defaults={
                "suite": suite,
                "description": cas_data.get("description", ""),
                "niveau_priorite": cas_data.get("priorite", "P1"),
                "type_test": cas_data.get("type", "E2E"),
                "ordre": cas_data.get("ordre", 1)
            }
        )
        CompositionSuite.objects.get_or_create(
            suite=suite,
            cas_de_test=cas,
            defaults={"ordre_execution": cas.ordre or 1},
        )
        self.stdout.write(self.style.SUCCESS(f"[Cas de Test] : {cas}"))

        # 6. Étapes de Test
        etapes_data = data.get("etapes", [])
        for step in etapes_data:
            etape, created = EtapeTest.objects.get_or_create(
                cas_test=cas,
                ordre=step["ordre"],
                defaults={
                    "action": step["action"],
                    "cible": step.get("cible", ""),
                    "valeur": step.get("valeur", ""),
                    "resultat_attendu": step.get("attendu", ""),
                    "description": step.get("description", "")
                }
            )
            if not created:
                etape.action = step["action"]
                etape.cible = step.get("cible", "")
                etape.valeur = step.get("valeur", "")
                etape.resultat_attendu = step.get("attendu", "")
                etape.description = step.get("description", "")
                etape.save()
            self.stdout.write(f"  -> Étape #{etape.ordre} [{etape.action}] sur '{etape.cible}'")

        # 7. Campagne de Test (rattachée à l'Application Cible)
        camp_data = data.get("campagne", {})
        campagne, _ = CampagneTest.objects.get_or_create(
            application=app,
            libelle_campagne=camp_data.get("libelle", f"Campagne {app.nom_app}"),
            defaults={
                "environnement": env,
                "suite_de_test": suite,
                "statut_campagne": "PLANIFIEE",
                "description": camp_data.get("description", "")
            }
        )
        campagne.environnement = env
        campagne.suite_de_test = suite
        campagne.save()
        campagne.cas_de_test.add(cas)
        self.stdout.write(self.style.SUCCESS(f"[Campagne de Test] : {campagne}"))

        # 8. Exécution Playwright immédiate si demandé
        if should_run:
            self.stdout.write(self.style.NOTICE("\nLancement immédiat du tir d'exécution Playwright..."))
            run = ExecutionRun.objects.create(
                campagne=campagne,
                environnement=env,
                statut_global="PLANIFIEE"
            )
            PlaywrightRunnerService._executer_run(run.id)
            run.refresh_from_db()
            if run.statut_global == "SUCCES":
                self.stdout.write(self.style.SUCCESS(f"\nVerdict final : SUCCÈS (validé en {run.duree_totale_ms} ms)"))
            else:
                self.stdout.write(self.style.ERROR(f"\nVerdict final : {run.statut_global}"))

        self.stdout.write(self.style.SUCCESS("\nModule automatisé avec succès !"))

