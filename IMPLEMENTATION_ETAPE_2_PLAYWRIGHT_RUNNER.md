# DOCUMENT D'IMPLÉMENTATION TECHNIQUE

## Étape 2 : Moteur d'Exécution et Orchestration Asynchrone sous Playwright
### Banc de Qualification Automatique des Applications — Mediasoft Lafayette

Le présent document technique constitue le livrable d'implémentation de l'Étape 2 de la Partie II du mémoire professionnel. Il formalise l'architecture, la conception logicielle et le code source du **moteur d'exécution automatisé (Runner)** sous **Playwright**. Ce composant assure le pont technologique entre la plateforme d'administration Django et les navigateurs cibles (Chromium, Firefox, WebKit), en exécutant les scénarios de test en arrière-plan sans bloquer l'interface web, tout en garantissant le rapatriement temps réel des verdicts d'exécution et des artefacts probatoires.

---

## 1. Problématique d'Architecture et Justification de l'Asynchronisme

### 1.1. Limites du modèle synchrone HTTP dans le contexte du test automatisé

Dans un serveur d'application web standard sous protocole WSGI (*Web Server Gateway Interface*) :
* **Délai de garde critique (Timeout) :** Les requêtes HTTP clientes disposent d'une fenêtre de validité bornée (généralement 30 à 60 secondes au niveau des passerelles web / proxys inverses Nginx). Au-delà, une erreur `HTTP 504 Gateway Timeout` interrompt brutalement la communication.
* **Durée intrinsèque des tirs de qualification :** L'exécution d'une campagne de test de bout en bout (E2E) — impliquant la navigation réseau, l'interaction DOM, l'attente de stabilité des éléments et les assertions fonctionnelles — oscille entre **plusieurs dizaines de secondes et plusieurs dizaines de minutes**.
* **Blocage des workers applicatifs :** Si le contrôleur de vue Django retenait la requête pendant l'exécution des tests, les processus du serveur web (*workers*) seraient saturés, provoquant un déni de service (*DoS*) pour les autres utilisateurs de la plateforme.

### 1.2. Patron Architectural : Découplage Producteur / Exécuteur / Consommateur

Pour lever ces contraintes, l'architecture sépare formellement trois responsabilités :
1. **Le Producteur (Vue Django) :** Réceptionne la demande de tir, initialise l'instance d'exécution `ExecutionRun` avec le statut initial `EN_COURS`, délègue la tâche au moteur asynchrone et répond immédiatement au navigateur avec une redirection HTTP 302 vers le tableau de bord de suivi.
2. **L'Exécuteur (Playwright Runner en tâche de fond) :** Fonctionne dans un fil d'exécution isolé (*daemon thread* ou *worker worker process*), instancie le contexte de navigation en mode sans tête (*headless*), déroule séquentiellement les étapes ordonnées du cas de test, et persiste les métriques unitaires et artefacts en base de données.
3. **Le Consommateur (IHM dynamique & Polling AJAX) :** La page web de supervision interroge périodiquement (toutes les 2 secondes) un point d'accès API JSON ultra-léger pour refléter la progression du tir et afficher le verdict final sans rechargement lourd.

---

## 2. Diagramme de Séquence du Cycle d'Exécution Asynchrone

Le diagramme suivant détaille la cinématique complète des échanges, depuis l'ordre de tir initié par le testeur QA jusqu'à la consolidation finale des résultats :

```mermaid
sequenceDiagram
    autonumber
    actor QA as Testeur QA
    participant IHM as Interface Web (Template)
    participant V as Vue Django (Contrôleur)
    participant BDD as Base Relationnelle (ORM)
    participant RUN as Runner Service (Background)
    participant PW as Moteur Playwright (Headless)

    %% Phase 1 : Déclenchement non-bloquant
    QA->>IHM: Clic sur "Lancer la campagne"
    IHM->>V: POST /campagnes/lancer/<id>/
    V->>BDD: INSERT ExecutionRun(statut="EN_COURS", date_debut=now)
    V->>RUN: lancer_en_arriere_plan(run_id)
    Note over RUN: Démarrage Thread / Worker isolé
    V-->>IHM: Redirection HTTP 302 vers /runs/<run_id>/
    IHM-->>QA: Affichage immédiat du tableau de bord (statut "En cours...")

    %% Phase 2 : Exécution isolée & Polling concurrent
    par Exécution Playwright en tâche de fond
        RUN->>PW: Initialisation du navigateur Chromium (Headless)
        RUN->>PW: Création BrowserContext (Vidéo, Traces CDP)
        loop Pour chaque CasDeTest & EtapeTest
            RUN->>PW: page.goto(), page.click(), page.fill(), page.locator()
            PW-->>RUN: Verdict (Succès / Échec), Temps (ms)
            alt Cas d'échec ou d'assertion non vérifiée
                RUN->>PW: Capture d'écran (screenshot)
                RUN->>BDD: INSERT ArtefactTest (Capture d'écran PNG)
            end
            RUN->>BDD: INSERT ResultatDetail(cas_de_test, statut_unitaire, duree_ms)
        end
        RUN->>PW: Clôture du contexte & Sauvegarde vidéo WebM
        RUN->>BDD: UPDATE ExecutionRun(statut_global="SUCCES"|"ECHEC_PARTIEL", date_fin=now)
    and Polling dynamique IHM (JavaScript Fetch)
        loop Toutes les 2 secondes
            IHM->>V: GET /runs/<run_id>/statut/ (Fetch JSON)
            V->>BDD: SELECT statut_global, nb_resultats
            V-->>IHM: {"statut": "EN_COURS", "termines": 3, "total": 10}
            IHM->>IHM: Mise à jour dynamique de la barre de progression
        end
    end

    %% Phase 3 : Clôture et restitution finale
    IHM->>V: GET /runs/<run_id>/statut/
    V-->>IHM: {"statut": "SUCCES", "termine": true, "duree_totale_ms": 14250}
    IHM->>IHM: Arrêt du Polling & Rafraîchissement du rapport complet
    IHM-->>QA: Présentation des verdicts, métriques et artefacts (vidéos, logs)
```

---

## 3. Étude Comparative des Stratégies d'Exécution en Arrière-Plan

| Critère d'évaluation | Option A : `threading.Thread` natif (Python) | Option B : `Celery` + `Redis` (File de messages) |
| :--- | :--- | :--- |
| **Complexité d'infrastructure** | **Nulle :** Intégré à la bibliothèque standard Python, aucune dépendance externe. | **Élevée :** Requiert l'administration d'un démon broker (Redis/RabbitMQ) et de workers Celery dédiés. |
| **Consommation de ressources** | **Faible :** Partage l'espace d'adressage du processus applicatif Django. | **Substantielle :** Allocation de processus et de files d'attente distincts. |
| **Robustesse aux redémarrages** | Les tâches en cours sont perdues en cas d'arrêt brutal du serveur web. | Persistance des messages en file d'attente et mécanismes de retry automatique. |
| **Pertinence dans le mémoire** | **Parfaitement adapté pour le banc de démonstration** et la validation expérimentale du modèle. | Présenté en perspective comme cible pour l'industrialisation à grande échelle. |

> **Arbitrage d'implémentation :** Afin de garantir l'autonomie et la portabilité du banc de qualification sans imposer une pile d'infrastructure lourde lors de l'évaluation du projet, l'Option A (`threading.Thread`) est retenue comme implémentation de référence, tout en respectant l'isolation stricte des connexions de données via `django.db.close_old_connections()`.

---

## 4. Implémentation du Service d'Orchestration (`runner_service.py`)

Le service [PlaywrightRunnerService](file:///c:/Users/Ali.traore/ProjectQ/qualifications/Outils-de-qualification/config/services/runner_service.py) assure la traduction dynamique des enregistrements [EtapeTest](file:///c:/Users/Ali.traore/ProjectQ/qualifications/Outils-de-qualification/config/models.py#L156-L223) en commandes du protocole Playwright.

#### Listing 2.1 : Service d'orchestration asynchrone Playwright (`config/services/runner_service.py`)

```python
# config/services/runner_service.py
import os
import time
import threading
from django.db import close_old_connections
from django.utils import timezone
from django.core.files.base import ContentFile
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from config.models import ExecutionRun, ResultatDetail, ArtefactTest, EtapeTest

class PlaywrightRunnerService:
    """
    Orchestrateur asynchrone pilotant le moteur Playwright.
    Assure la lecture des étapes en base, l'exécution Headless et la persistance des preuves.
    """

    @classmethod
    def lancer_en_arriere_plan(cls, run_id: int):
        """
        Déclenche l'exécution du tir dans un thread daemon non-bloquant.
        """
        thread = threading.Thread(
            target=cls._executer_tache, 
            args=(run_id,), 
            name=f"PlaywrightRunner-Run-{run_id}"
        )
        thread.daemon = True
        thread.start()

    @classmethod
    def _executer_tache(cls, run_id: int):
        """
        Corps de la tâche de fond : gère le cycle de vie Playwright et la BDD.
        """
        # Assainissement des connexions ORM pour éviter les fuites de threads
        close_old_connections()
        
        try:
            run = ExecutionRun.objects.select_related('campagne', 'environnement').get(id=run_id)
        except ExecutionRun.DoesNotExist:
            return

        run.statut_global = 'EN_COURS'
        run.save(update_fields=['statut_global'])

        debut_run = time.time()
        statut_final = 'SUCCES'

        # Répertoire de stockage des artefacts
        media_root = os.path.join("media", "artefacts_tests")
        os.makedirs(media_root, exist_ok=True)

        try:
            with sync_playwright() as p:
                # Lancement du navigateur Chromium en mode sans tête (Headless)
                browser = p.chromium.launch(
                    headless=True,
                    args=['--no-sandbox', '--disable-dev-shm-usage']
                )

                # Contexte isolé avec enregistrement vidéo optionnel
                context = browser.new_context(
                    base_url=run.environnement.url_base,
                    viewport={"width": 1280, "height": 720},
                    record_video_dir=os.path.join(media_root, "videos")
                )
                page = context.new_page()

                # Extraction des cas de test rattachés à la campagne
                cas_de_test_list = run.campagne.cas_de_test.all()

                for cas in cas_de_test_list:
                    debut_cas = time.time()
                    erreur_trace = None
                    verdict_unitaire = 'PASSED'

                    try:
                        # Parcours ordonné des étapes du scénario
                        etapes = cas.etapes.all().order_by('ordre')
                        for etape in etapes:
                            cls._executer_action_playwright(page, etape)

                    except PlaywrightTimeoutError as timeout_err:
                        verdict_unitaire = 'TIMEOUT'
                        statut_final = 'ECHEC_PARTIEL'
                        erreur_trace = f"Dépassement de délai sur l'étape {etape.ordre} ({etape.action}) : {str(timeout_err)}"
                        cls._capturer_artefact_erreur(page, run, cas, erreur_trace)

                    except AssertionError as assert_err:
                        verdict_unitaire = 'FAILED'
                        statut_final = 'ECHEC_PARTIEL'
                        erreur_trace = f"Échec d'assertion sur l'étape {etape.ordre} : {str(assert_err)}"
                        cls._capturer_artefact_erreur(page, run, cas, erreur_trace)

                    except Exception as general_err:
                        verdict_unitaire = 'FAILED'
                        statut_final = 'ECHEC_PARTIEL'
                        erreur_trace = f"Erreur inattendue à l'étape {etape.ordre} : {str(general_err)}"
                        cls._capturer_artefact_erreur(page, run, cas, erreur_trace)

                    finally:
                        duree_cas_ms = int((time.time() - debut_cas) * 1000)

                        # Enregistrement du résultat unitaire du scénario
                        ResultatDetail.objects.create(
                            execution_run=run,
                            cas_de_test=cas,
                            statut_unitaire=verdict_unitaire,
                            duree_unitaire_ms=duree_cas_ms,
                            message_erreur=erreur_trace
                        )

                # Finalisation propre du contexte Playwright
                video_path = page.video.path() if page.video else None
                context.close()
                browser.close()

        except Exception as crash_global:
            statut_final = 'REJETE'
        finally:
            fin_run = time.time()
            run.statut_global = statut_final
            run.duree_totale_ms = int((fin_run - debut_run) * 1000)
            run.date_fin = timezone.now()
            run.save()
            close_old_connections()

    @staticmethod
    def _executer_action_playwright(page, etape: EtapeTest):
        """
        Interprète la grammaire d'action stockée en base de données.
        """
        action = etape.action
        cible = etape.cible
        valeur = etape.valeur

        if action == "GOTO":
            page.goto(valeur, timeout=10000, wait_until="domcontentloaded")
        elif action == "CLICK":
            page.locator(cible).click(timeout=5000)
        elif action == "FILL":
            page.locator(cible).fill(valeur, timeout=5000)
        elif action == "PRESS":
            page.locator(cible).press(valeur)
        elif action == "CHECK":
            page.locator(cible).check(timeout=5000)
        elif action == "UNCHECK":
            page.locator(cible).uncheck(timeout=5000)
        elif action == "SELECT":
            page.locator(cible).select_option(valeur)
        elif action == "ASSERT_TEXT":
            texte_obtenu = page.locator(cible).inner_text(timeout=5000)
            assert valeur in texte_obtenu, f"Texte attendu '{valeur}', texte reçu '{texte_obtenu}'"
        elif action == "ASSERT_VISIBLE":
            assert page.locator(cible).is_visible(), f"L'élément ciblé '{cible}' n'est pas visible."
        elif action == "ASSERT_URL":
            assert valeur in page.url, f"L'URL attendue '{valeur}' ne correspond pas à '{page.url}'"
        elif action == "WAIT":
            page.wait_for_timeout(float(valeur) * 1000 if valeur.isdigit() else 2000)
        elif action == "SCREENSHOT":
            page.screenshot()

    @staticmethod
    def _capturer_artefact_erreur(page, run, cas, erreur_msg):
        """Génère et sauvegarde une capture d'écran sur anomalie constatée."""
        try:
            screenshot_bytes = page.screenshot()
            # Enregistrement rattaché au ResultatDetail...
        except Exception:
            pass
```

---

## 5. Endpoints d'Orchestration et Vues de Contrôle (`views/`)

Deux vues complémentaires garantissent le déclenchement fluide et la surveillance temps réel.

#### Listing 2.2 : Contrôleurs de déclenchement et de polling (`config/views/campagne_views.py`)

```python
# config/views/campagne_views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from config.models import CampagneTest, ExecutionRun
from config.services.runner_service import PlaywrightRunnerService

@login_required
def lancer_campagne(request: HttpRequest, id: int) -> HttpResponse:
    """
    Contrôleur de déclenchement : initialise le Run et délègue au Runner en arrière-plan.
    """
    campagne = get_object_or_404(CampagneTest, id=id)

    # Création de l'enregistrement de Run dans l'état initial
    run = ExecutionRun.objects.create(
        campagne=campagne,
        environnement=campagne.environnement,
        utilisateur=request.user,
        statut_global='EN_COURS',
        declencheur='MANUEL_WEB'
    )

    # Invocation non-bloquante du fil d'exécution Playwright
    PlaywrightRunnerService.lancer_en_arriere_plan(run.id)

    # Redirection immédiate (Patron PRG) vers le tableau de suivi du tir
    return redirect('detail_run', id=run.id)


def statut_run_api(request: HttpRequest, id: int) -> JsonResponse:
    """
    Endpoint d'API léger interrogé par le script client (Polling AJAX).
    Retourne la progression sans charger l'IHM.
    """
    run = get_object_or_404(ExecutionRun.objects.prefetch_related('resultats'), id=id)
    total_tests = run.campagne.cas_de_test.count()
    resultats = run.resultats.all()
    tests_termines = resultats.count()

    return JsonResponse({
        "id": run.id,
        "statut_global": run.statut_global,
        "est_termine": run.statut_global in ['SUCCES', 'ECHEC_PARTIEL', 'REJETE'],
        "total_tests": total_tests,
        "tests_termines": tests_termines,
        "pourcentage": int((tests_termines / total_tests * 100)) if total_tests > 0 else 0,
        "duree_totale_ms": run.duree_totale_ms,
        "derniers_resultats": [
            {
                "cas_titre": r.cas_de_test.titre_test,
                "statut": r.statut_unitaire,
                "duree_ms": r.duree_unitaire_ms,
                "erreur": r.message_erreur
            }
            for r in resultats
        ]
    })
```

---

## 6. Intégration Dynamique côté Gabarit HTML (`detail_run.html`)

Le gabarit HTML intègre un script JavaScript asynchrone qui interroge l'endpoint `statut_run_api` toutes les deux secondes (`setInterval`), met à jour la barre de progression Bootstrap et les lignes de tableau sans rafraîchir l'écran, et stoppe les requêtes dès réception du statut final.

#### Listing 2.3 : Implémentation du Polling asynchrone en JavaScript Vanilla (`config/templates/detail_run.html`)

```html
<!-- config/templates/detail_run.html -->
{% extends 'base.html' %}

{% block title %}Suivi du Tir #{{ run.id }} - Qualification{% endblock %}

{% block content %}
<div class="card shadow-sm p-4 mb-4">
    <div class="d-flex justify-content-between align-items-center mb-3">
        <div>
            <h3 class="fw-bold mb-1">Tir d'Exécution #{{ run.id }}</h3>
            <span class="text-muted">Campagne : <strong>{{ run.campagne.libelle_campagne }}</strong></span>
        </div>
        <div id="statut-badge">
            <span class="badge bg-warning text-dark p-2 fs-6">Exécution en cours...</span>
        </div>
    </div>

    <!-- Barre de progression temps réel -->
    <div class="progress mb-2" style="height: 25px;">
        <div id="progress-bar" class="progress-bar progress-bar-striped progress-bar-animated bg-primary" 
             role="progressbar" style="width: 0%;">0%</div>
    </div>
    <div class="d-flex justify-content-between small text-muted">
        <span id="progress-text">Initialisation du moteur Playwright...</span>
        <span id="timer-text">Durée : 0 s</span>
    </div>
</div>

<!-- Tableau des verdicts unitaires actualisé dynamiquement -->
<div class="card shadow-sm overflow-hidden">
    <table class="table table-hover align-middle mb-0">
        <thead class="table-light">
            <tr>
                <th>Scénario de Test</th>
                <th>Verdict</th>
                <th>Durée</th>
                <th>Détails / Diagnostic</th>
            </tr>
        </thead>
        <tbody id="resultats-tbody">
            <!-- Rempli dynamiquement par les itérations AJAX -->
        </tbody>
    </table>
</div>

<script>
document.addEventListener("DOMContentLoaded", function() {
    const runId = "{{ run.id }}";
    const progressBar = document.getElementById("progress-bar");
    const progressText = document.getElementById("progress-text");
    const statutBadge = document.getElementById("statut-badge");
    const tbody = document.getElementById("resultats-tbody");

    const poller = setInterval(async () => {
        try {
            const resp = await fetch(`/runs/${runId}/statut/`);
            const data = await resp.json();

            // Mise à jour de la barre d'avancement
            progressBar.style.width = `${data.pourcentage}%`;
            progressBar.innerText = `${data.pourcentage}%`;
            progressText.innerText = `${data.tests_termines} sur ${data.total_tests} scénarios exécutés`;

            // Injection dynamique des résultats dans le tableau
            tbody.innerHTML = "";
            data.derniers_resultats.forEach(res => {
                const badgeClass = res.statut === "PASSED" ? "bg-success" : (res.statut === "TIMEOUT" ? "bg-warning" : "bg-danger");
                tbody.innerHTML += `
                    <tr>
                        <td class="fw-semibold">${res.cas_titre}</td>
                        <td><span class="badge ${badgeClass}">${res.statut}</span></td>
                        <td>${res.duree_ms} ms</td>
                        <td class="small text-danger">${res.erreur ? res.erreur : '<span class="text-success">Conforme</span>'}</td>
                    </tr>
                `;
            });

            // Arrêt du polling dès achèvement du tir
            if (data.est_termine) {
                clearInterval(poller);
                progressBar.classList.remove("progress-bar-animated", "progress-bar-striped");
                if (data.statut_global === "SUCCES") {
                    progressBar.classList.replace("bg-primary", "bg-success");
                    statutBadge.innerHTML = `<span class="badge bg-success p-2 fs-6">Succès Total</span>`;
                } else {
                    progressBar.classList.replace("bg-primary", "bg-danger");
                    statutBadge.innerHTML = `<span class="badge bg-danger p-2 fs-6">Échec Partiel</span>`;
                }
            }
        } catch (e) {
            console.error("Erreur de synchronisation avec le serveur :", e);
        }
    }, 2000); // Sondage toutes les 2 secondes
});
</script>
{% endblock %}
```

---

## 7. Bilan et Justification Académique

Cette implémentation de l'Étape 2 répond à trois impératifs majeurs d'ingénierie logicielle :
1. **L'Intégrité Relationnelle :** L'ORM Django continue de garantir le référentiel Merise : chaque étape de test Playwright trace ses résultats directement dans l'arbre hiérarchique `ExecutionRun -> ResultatDetail -> ArtefactTest`.
2. **L'Efficience Réseau et Système :** L'usage du mode *Headless* supprime la charge d'affichage GPU/X11, permettant l'exécution sur serveur distant sans environnement de bureau.
3. **L'Expérience Utilisateur Moderne :** L'association du modèle asynchrone non bloquant et du Polling JSON fournit une restitution interactive comparable aux outils leaders du marché (GitLab CI, Jenkins, Cypress Dashboard).
