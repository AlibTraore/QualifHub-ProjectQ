import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.contrib import messages
from config.models import (
    CampagneTest,
    CasDeTest,
    SuiteDeTest,
    ExecutionRun,
    ResultatEtape,
    ResultatDetail,
)
from config.forms import CampagneTestForm
from config.services.runner_service import PlaywrightRunnerService
from config.services.prerequis_service import analyser_prerequis
from config.context_processors import (
    require_active_application,
    set_active_application,
)


def _build_campagne_form_context(active_application, form, campagne=None):
    all_cas = list(
        CasDeTest.objects.filter(application=active_application)
        .select_related("prerequis")
        .order_by("ordre", "id")
    )
    if form.is_bound:
        selected_ids = {int(x) for x in form.data.getlist("cas_de_test") if str(x).isdigit()}
    elif campagne and campagne.pk:
        selected_ids = set(campagne.cas_de_test.values_list("id", flat=True))
    else:
        selected_ids = set()

    suites = (
        SuiteDeTest.objects.filter(application=active_application)
        .prefetch_related("compositions")
    )
    suite_cas_map = {
        str(s.id): [comp.cas_de_test_id for comp in s.compositions.all()]
        for s in suites
    }
    cas_prerequis_map = {
        str(c.id): {
            "id": c.id,
            "titre": c.titre_test,
            "prerequis_id": c.prerequis_id,
            "prerequis_titre": c.prerequis.titre_test if c.prerequis_id else None,
        }
        for c in all_cas
    }

    return {
        "form": form,
        "cas_catalogue": all_cas,
        "selected_ids": selected_ids,
        "suite_cas_map_json": json.dumps(suite_cas_map),
        "cas_prerequis_json": json.dumps(cas_prerequis_map, ensure_ascii=False),
    }


@login_required
@permission_required("config.view_campagnetest", raise_exception=True)
def liste_campagnes(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    campagnes = (
        CampagneTest.objects.filter(application=active_application)
        .select_related("environnement", "application", "suite_de_test")
        .prefetch_related("cas_de_test")
        .order_by("-date_creation")
    )
    return render(request, "campagnes.html", {"campagnes": campagnes})


@login_required
@permission_required("config.add_campagnetest", raise_exception=True)
def creer_campagne(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    if request.method == "POST":
        form = CampagneTestForm(request.POST, active_application=active_application)
        if form.is_valid():
            campagne = form.save(commit=False)
            campagne.application = active_application
            campagne.save()
            form.save_m2m()

            analyse = analyser_prerequis(campagne.get_cas_de_test().select_related("prerequis"))
            if request.POST.get("inclure_prerequis") == "1" and analyse["a_des_manquants"]:
                campagne.cas_de_test.add(*analyse["manquants"])
                messages.success(
                    request,
                    f"Campagne « {campagne.libelle_campagne} » créée avec {len(analyse['manquants'])} pré-requis inclus automatiquement.",
                )
            elif analyse["a_des_manquants"]:
                noms = ", ".join(c.titre_test for c in analyse["manquants"])
                messages.warning(
                    request,
                    f"Campagne « {campagne.libelle_campagne} » créée, mais pré-requis manquant(s) : {noms}.",
                )
            else:
                messages.success(request, f"Campagne « {campagne.libelle_campagne} » créée.")
            return redirect("liste_campagnes")
    else:
        form = CampagneTestForm(active_application=active_application)

    ctx = _build_campagne_form_context(active_application, form)
    return render(request, "creer_campagne.html", ctx)


@login_required
@permission_required("config.change_campagnetest", raise_exception=True)
def modifier_campagne(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    campagne = get_object_or_404(CampagneTest, id=id, application=active_application)
    if request.method == "POST":
        form = CampagneTestForm(request.POST, instance=campagne, active_application=active_application)
        if form.is_valid():
            camp = form.save(commit=False)
            camp.application = active_application
            camp.save()
            form.save_m2m()

            analyse = analyser_prerequis(camp.get_cas_de_test().select_related("prerequis"))
            if request.POST.get("inclure_prerequis") == "1" and analyse["a_des_manquants"]:
                camp.cas_de_test.add(*analyse["manquants"])
                messages.success(
                    request,
                    f"Campagne modifiée avec {len(analyse['manquants'])} pré-requis inclus automatiquement.",
                )
            elif analyse["a_des_manquants"]:
                noms = ", ".join(c.titre_test for c in analyse["manquants"])
                messages.warning(
                    request,
                    f"Campagne modifiée, mais pré-requis manquant(s) : {noms}.",
                )
            else:
                messages.success(request, "Campagne modifiée avec succès.")
            return redirect("liste_campagnes")
    else:
        form = CampagneTestForm(instance=campagne, active_application=active_application)

    ctx = _build_campagne_form_context(active_application, form, campagne=campagne)
    return render(request, "creer_campagne.html", ctx)


@login_required
@permission_required("config.delete_campagnetest", raise_exception=True)
def supprimer_campagne(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    campagne = get_object_or_404(CampagneTest, id=id, application=active_application)
    campagne.delete()
    messages.success(request, "Campagne supprimée.")
    return redirect("liste_campagnes")


@login_required
@permission_required("config.add_executionrun", raise_exception=True)
def lancer_campagne(request: HttpRequest, id: int) -> HttpResponse:
    """
    Initialise un tir d'exécution (ExecutionRun) et déclenche Playwright en tâche de fond.
    """
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    campagne = get_object_or_404(CampagneTest, id=id, application=active_application)

    run = ExecutionRun.objects.create(
        campagne=campagne,
        environnement=campagne.environnement,
        utilisateur=request.user if request.user.is_authenticated else None,
        statut_global="EN_COURS",
        declencheur="MANUEL_WEB",
    )

    PlaywrightRunnerService.lancer_execution_asynchrone(run.id)
    return redirect("detail_run", id=run.id)


@login_required
def detail_run(request: HttpRequest, id: int) -> HttpResponse:
    """
    Page de suivi en direct du tir d'exécution avec barre de progression et résultats.
    """
    run = get_object_or_404(
        ExecutionRun.objects.select_related(
            "campagne__application__projet",
            "campagne__suite_de_test__application",
            "environnement",
            "utilisateur",
        ).prefetch_related(
            "resultats__cas_de_test",
            "resultats_etapes__etape_de_test__cas_test",
        ),
        id=id,
    )

    if run.campagne and run.campagne.application:
        set_active_application(request, run.campagne.application)

    return render(request, "detail_run.html", {"run": run})


@login_required
def detail_etape_run(request: HttpRequest, id: int) -> HttpResponse:
    """
    Affiche le détail de toutes les étapes exécutées pour un scénario de test d'un tir.
    """
    resultat_cas = get_object_or_404(
        ResultatDetail.objects.select_related(
            "execution_run__campagne__application__projet",
            "cas_de_test__application__projet",
        ),
        id=id,
    )
    app_cible = None
    if resultat_cas.cas_de_test and resultat_cas.cas_de_test.application:
        app_cible = resultat_cas.cas_de_test.application
    elif resultat_cas.execution_run.campagne and resultat_cas.execution_run.campagne.application:
        app_cible = resultat_cas.execution_run.campagne.application
    if app_cible:
        set_active_application(request, app_cible)

    etapes = (
        ResultatEtape.objects.filter(
            execution_run=resultat_cas.execution_run,
            etape_de_test__cas_test=resultat_cas.cas_de_test,
        )
        .select_related("etape_de_test")
        .order_by("etape_de_test__ordre")
    )

    return render(request, "details_etape_run.html", {
        "resultat_cas": resultat_cas,
        "etapes": etapes,
    })


@login_required
def statut_run_api(request: HttpRequest, id: int) -> JsonResponse:
    """
    API JSON interrogée par le client pour actualiser la progression du tir en temps réel.
    """
    run = get_object_or_404(
        ExecutionRun.objects.select_related("campagne__suite_de_test").prefetch_related(
            "resultats__cas_de_test",
            "resultats_etapes__etape_de_test",
        ),
        id=id,
    )
    total = run.campagne.get_cas_de_test().count()
    resultats = run.resultats.all()
    termines = resultats.count()

    etapes_qs = run.resultats_etapes.select_related("etape_de_test").order_by("etape_de_test__ordre")
    etapes_par_cas = {}
    for e in etapes_qs:
        cid = e.etape_de_test.cas_test_id
        if cid not in etapes_par_cas:
            etapes_par_cas[cid] = []
        etapes_par_cas[cid].append({
            "id": e.id,
            "ordre": e.etape_de_test.ordre,
            "action": e.etape_de_test.get_action_display(),
            "statut": e.statut_etape,
        })

    return JsonResponse({
        "id": run.id,
        "statut_global": run.statut_global,
        "statut_label": run.get_statut_global_display(),
        "est_termine": run.statut_global in ["SUCCES", "ECHEC_PARTIEL", "REJETE"],
        "total": total,
        "termines": termines,
        "pourcentage": int((termines / total * 100)) if total > 0 else 0,
        "duree_totale_ms": run.duree_totale_ms,
        "resultats": [
            {
                "id": r.id,
                "cas_id": r.cas_de_test.id,
                "cas": r.cas_de_test.titre_test,
                "statut": r.statut_unitaire,
                "duree_ms": r.duree_unitaire_ms,
                "erreur": r.message_erreur or "",
                "etapes": etapes_par_cas.get(r.cas_de_test.id, []),
            }
            for r in resultats
        ],
    })
