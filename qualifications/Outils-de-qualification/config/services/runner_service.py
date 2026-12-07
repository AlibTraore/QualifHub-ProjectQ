import os
import time
import threading
import traceback
from django.conf import settings
from django.utils import timezone
from django.db import close_old_connections
from django.core.files.base import ContentFile
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Autorise l'ORM Django synchrone même lorsque Playwright active sa boucle asyncio
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

from config.models import ExecutionRun, ResultatDetail, ArtefactTest, EtapeTest,ApplicationCible,ResultatEtape


class PlaywrightRunnerService:
    """
    Service d'orchestration chargé d'exécuter les campagnes de tests E2E
    en arrière-plan via Playwright (API synchrone dans un thread dédié).
    """

    @classmethod
    def lancer_execution_asynchrone(cls, run_id: int):
        """
        Démarre l'exécution du tir de qualification dans un thread démon
        pour ne pas bloquer le cycle requête/réponse HTTP de Django.
        """
        thread = threading.Thread(
            target=cls._executer_run,
            args=(run_id,),
            daemon=True
        )
        thread.start()
        return thread

    @classmethod
    def _executer_run(cls, run_id: int):
        """
        Méthode principale exécutée dans le thread en arrière-plan.
        Parcourt les cas de test de la campagne et pilote Chromium.
        """
        # Garantit une connexion propre à la base de données dans ce nouveau thread
        close_old_connections()

        try:
            run = ExecutionRun.objects.select_related('campagne', 'environnement').get(id=run_id)

        except ExecutionRun.DoesNotExist:
            return

        # Passage du statut en cours
        run.statut_global = 'EN_COURS'
        run.date_debut = timezone.now()
        run.save(update_fields=['statut_global', 'date_debut'])

        url_base = ""
        if run.environnement and hasattr(run.environnement, 'url_base') and run.environnement.url_base:
            url_base = run.environnement.url_base.rstrip('/')

        # Récupération des cas de test via la méthode centralisée (suite + cas spécifiques)
        cas_tests = list(run.campagne.get_cas_de_test().prefetch_related('etapes'))
        print("Cas de test : ", cas_tests)

        

        succes_global = True

        try:
            with sync_playwright() as p:
                headless = getattr(settings, 'PLAYWRIGHT_HEADLESS', False)
                browser = p.chromium.launch(headless=headless, slow_mo=0 if headless else 600)
                for cas in cas_tests:
                    context = browser.new_context(
                        viewport={'width': 1280, 'height': 720},
                        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                        ignore_https_errors=True
                    )
                    page = context.new_page()

                    debut_cas = time.perf_counter()
                    statut_cas = 'PASSED'
                    message_erreur = ''
                    screenshot_bytes = None

                    try:
                        # Récupération ordonnée des étapes du scénario
                        etapes = cas.etapes.all().order_by('ordre')
                        for etape in etapes:
                            # Enregistrer l'etape_test dans la base de données
                            debut_etape = time.perf_counter()
                            statut_etape = 'PASSED'
                            erreur_etape = ''
                            try: 
                                cls._executer_etape(page, etape, url_base)
                                # Afficher dans la console
                                print(f"  [Étape #{etape.ordre} - {etape.action}] : Validée")
                            except Exception as e_etape:
                                statut_etape = 'FAILED'
                                erreur_etape = f"{type(e_etape).__name__}: {str(e_etape)}"
                                print(f"  [Étape #{etape.ordre} - {etape.action}] : Échec -> {erreur_etape}")
                                raise  # On relance l'erreur pour que le cas de test soit marqué FAILED et prenne la capture
                            finally:
                                duree_etape_ms = int((time.perf_counter() - debut_etape) * 1000)
                                # Enregistrement immédiat en base de données
                                ResultatEtape.objects.create(
                                    execution_run=run,
                                    etape_de_test=etape,
                                    statut_etape=statut_etape,
                                    duree_unitaire_ms=duree_etape_ms,
                                    message_erreur=erreur_etape
                                )

                    except Exception as e:
                        statut_cas = 'FAILED'
                        succes_global = False
                        message_erreur = f"{type(e).__name__}: {str(e)}"
                        print(f"\n[PLAYWRIGHT ERREUR - Cas '{cas.titre_test}'] :\n{message_erreur}\n")
                        # Capture immédiate de l'écran au moment de l'échec
                        screenshot_bytes = cls._capturer_artefact_erreur(page)

                    finally:
                        duree_ms = int((time.perf_counter() - debut_cas) * 1000)
                        if statut_cas == 'PASSED':
                            print(f"\n[PLAYWRIGHT SUCCÈS - Cas '{cas.titre_test}'] validé en {duree_ms} ms\n")

                        # 1. Enregistrement du résultat détaillé du cas de test
                        try:
                            resultat = ResultatDetail.objects.create(
                            execution_run=run,
                            cas_de_test=cas,
                            statut_unitaire=statut_cas,
                            duree_unitaire_ms=duree_ms,
                            message_erreur=message_erreur
                        )
                        except Exception as e:
                            print(f"[PLAYWRIGHT ERREUR - Sauvegarde résultat] : {e}")

                        # 2. Sauvegarde de la capture d'écran si le test a échoué
                        if screenshot_bytes:
                            try:
                                fichier_image = ContentFile(
                                    screenshot_bytes,
                                    name=f"erreur_run_{run.id}_cas_{cas.id}.png"
                                )
                                ArtefactTest.objects.create(
                                    projet=run.campagne.projet,
                                    application=cas.application or (run.campagne.application if run.campagne else None),
                                    resultat=resultat,
                                    type_artefact='SCREENSHOT',
                                    fichier=fichier_image

                                )
                                print("Screenshot sauvegardé : ", run.campagne.projet)
                            except Exception as e:
                                print(f"[PLAYWRIGHT ERREUR - Sauvegarde capture] : {e}")

                        context.close()

                browser.close()

            # Mise à jour du statut final du tir
            run.statut_global = 'SUCCES' if succes_global else 'ECHEC_PARTIEL'

        except Exception as e:
            run.statut_global = 'REJETE'
            traceback.print_exc()

        finally:
            run.date_fin = timezone.now()
            if run.date_debut:
                run.duree_totale_ms = int((run.date_fin - run.date_debut).total_seconds() * 1000)
            run.save(update_fields=['statut_global', 'date_fin', 'duree_totale_ms'])
            close_old_connections()

    @classmethod
    def _executer_etape(cls, page, etape: EtapeTest, url_base: str):
        """
        Traduit une instance d'EtapeTest en instruction Playwright concrète.
        """
        action = (etape.action or '').upper().strip()
        cible = (etape.cible or '').strip()
        valeur = (etape.valeur or '').strip()
        attendu = (etape.resultat_attendu or '').strip()

        if action == 'GOTO':
            dest = valeur or cible
            if dest.startswith('http://') or dest.startswith('https://'):
                url_complete = dest
            else:
                url_complete = f"{url_base}/{dest.lstrip('/')}"
            page.goto(url_complete, wait_until='domcontentloaded', timeout=45000)

        elif action == 'CLICK':
            page.locator(cible).click(timeout=10000)

        elif action == 'FILL':
            page.locator(cible).fill(valeur, timeout=10000)

        elif action == 'SELECT':
            page.locator(cible).select_option(valeur, timeout=10000)

        elif action == 'CHECK':
            page.locator(cible).check(timeout=10000)

        elif action == 'UNCHECK':
            page.locator(cible).uncheck(timeout=10000)

        elif action == 'PRESS':
            page.locator(cible).press(valeur)

        elif action == 'WAIT':
            delai_ms = int(valeur) if valeur.isdigit() else 1000
            page.wait_for_timeout(delai_ms)

        elif action == 'ASSERT_TEXT':
            cible_attendue = attendu or valeur
            texte_element = page.locator(cible).inner_text(timeout=10000)
            if cible_attendue not in texte_element:
                raise AssertionError(
                    f"Étape {etape.ordre} (ASSERT_TEXT) : '{cible_attendue}' "
                    f"introuvable dans '{texte_element}' (cible: {cible})"
                )

        elif action == 'ASSERT_VISIBLE':
            try:
                page.locator(cible).wait_for(state='visible', timeout=10000)
            except Exception:
                raise AssertionError(
                    f"Étape {etape.ordre} (ASSERT_VISIBLE) : L'élément '{cible}' "
                    f"n'est pas visible à l'écran."
                )

        elif action == 'ASSERT_URL':
            cible_url = attendu or valeur
            if cible_url not in page.url:
                raise AssertionError(
                    f"Étape {etape.ordre} (ASSERT_URL) : L'URL actuelle '{page.url}' "
                    f"ne contient pas '{cible_url}'."
                )

        elif action == 'SCREENSHOT':
            page.screenshot()

        else:
            raise ValueError(f"Type d'action non reconnu : '{action}'")

    @staticmethod
    def _capturer_artefact_erreur(page):
        """
        Prend une capture d'écran PNG pleine page en mémoire en cas d'échec.
        """
        try:
            return page.screenshot(full_page=True, type='png')
        except Exception:
            return None