import json
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpRequest, HttpResponse
from django.contrib import messages
from config.models import ExecutionRun, ResultatDetail, ResultatEtape, ArtefactTest
from config.context_processors import require_active_application
from config.services.erreur_service import traduire_erreur_playwright
from django.contrib.auth.decorators import login_required, permission_required


@permission_required("config.view_erreurs_execution", raise_exception=True)
@login_required
def liste_executions(request: HttpRequest) -> HttpResponse:
    """
    Affiche la liste des tirs d'exécution de l'application active uniquement.
    """
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    runs = (
        ExecutionRun.objects.filter(campagne__application=active_application)
        .select_related(
            "campagne",
            "campagne__application",
            "environnement",
            "utilisateur",
        )
        .prefetch_related("resultats")
        .order_by("-date_debut")
    )

    total_runs = runs.count()
    runs_succes = runs.filter(statut_global="SUCCES").count()
    runs_echec = runs.filter(statut_global__in=["ECHEC_PARTIEL", "REJETE"]).count()
    runs_en_cours = runs.filter(statut_global="EN_COURS").count()

    runs_list = list(runs)
    for run in runs_list:
        run.erreur_fr = ""
        if run.statut_global in ("ECHEC_PARTIEL", "REJETE"):
            premier_echec = next(
                (r for r in run.resultats.all() if r.statut_unitaire in ("FAILED", "TIMEOUT") and r.message_erreur),
                None,
            )
            if premier_echec:
                run.erreur_fr = traduire_erreur_playwright(premier_echec.message_erreur)
            elif run.statut_global == "REJETE":
                run.erreur_fr = "Rejet bloquant avant l'exécution des scénarios."

    return render(request, "execution_run.html", {
        "runs": runs_list,
        "total_runs": total_runs,
        "runs_succes": runs_succes,
        "runs_echec": runs_echec,
        "runs_en_cours": runs_en_cours,
    })


@login_required
def liste_erreurs(request: HttpRequest) -> HttpResponse:
    """
    Vue dédiée à l'équipe de test : expose uniquement les erreurs détectées
    lors des tirs d'exécution (cas FAILED/TIMEOUT, étape fautive et rejets système)
    pour l'application active, sans aucune donnée de succès.
    """
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    resultats_err = list(
        ResultatDetail.objects.filter(
            execution_run__campagne__application=active_application,
            statut_unitaire__in=["FAILED", "TIMEOUT"],
        )
        .select_related(
            "execution_run",
            "execution_run__campagne",
            "execution_run__environnement",
            "execution_run__utilisateur",
            "cas_de_test",
        )
        .prefetch_related("artefacts")
        .order_by("-execution_run__date_debut", "-id")
    )

    run_ids = {r.execution_run_id for r in resultats_err}
    etapes_err_qs = (
        ResultatEtape.objects.filter(
            execution_run_id__in=run_ids,
            statut_etape__in=["FAILED", "TIMEOUT"],
        )
        .select_related("etape_de_test")
        .order_by("etape_de_test__ordre", "id")
    )

    etape_fautive_map = {}
    for re_step in etapes_err_qs:
        key = (re_step.execution_run_id, re_step.etape_de_test.cas_test_id)
        if key not in etape_fautive_map:
            etape_fautive_map[key] = re_step

    rejets_systeme = list(
        ExecutionRun.objects.filter(
            campagne__application=active_application,
            statut_global="REJETE",
            resultats__isnull=True,
        )
        .select_related("campagne", "environnement", "utilisateur")
        .order_by("-date_debut")
    )
    for run in rejets_systeme:
        run_ids.add(run.id)

    artefacts_qs = (
        ArtefactTest.objects.filter(resultat__execution_run_id__in=run_ids)
        .select_related("resultat", "resultat__cas_de_test")
        .order_by("-date_enregistrement", "-id")
    )
    artefacts_par_resultat = {}
    artefacts_par_run = {}
    for art in artefacts_qs:
        item = {
            "id": art.id,
            "type": art.type_artefact,
            "type_label": art.get_type_artefact_display(),
            "url": art.fichier.url if art.fichier else "",
            "nom": art.fichier.name.split("/")[-1] if art.fichier else f"artefact_{art.id}",
            "taille_ko": round((art.taille_octets or 0) / 1024, 1),
            "date": art.date_enregistrement.strftime("%d/%m/%Y %H:%M") if art.date_enregistrement else "",
        }
        artefacts_par_resultat.setdefault(art.resultat_id, []).append(item)
        artefacts_par_run.setdefault(art.resultat.execution_run_id, []).append(item)

    erreurs = []
    for res in resultats_err:
        etape_err = etape_fautive_map.get((res.execution_run_id, res.cas_de_test_id))
        artefacts_res = artefacts_par_resultat.get(res.id) or artefacts_par_run.get(res.execution_run_id, [])
        raw_msg = (res.message_erreur or (etape_err.message_erreur if etape_err else "") or "")
        erreurs.append({
            "kind": res.statut_unitaire,
            "run": res.execution_run,
            "resultat": res,
            "cas": res.cas_de_test,
            "etape_err": etape_err,
            "message": traduire_erreur_playwright(raw_msg),
            "artefacts": artefacts_res,
            "nb_artefacts": len(artefacts_res),
            "artefacts_json": json.dumps(artefacts_res, ensure_ascii=False),
        })

    for run in rejets_systeme:
        artefacts_run = artefacts_par_run.get(run.id, [])
        erreurs.append({
            "kind": "REJETE",
            "run": run,
            "resultat": None,
            "cas": None,
            "etape_err": None,
            "message": "Rejet bloquant avant l'exécution des scénarios.",
            "artefacts": artefacts_run,
            "nb_artefacts": len(artefacts_run),
            "artefacts_json": json.dumps(artefacts_run, ensure_ascii=False),
        })

    erreurs.sort(key=lambda item: item["run"].date_debut, reverse=True)

    nb_failed = sum(1 for e in erreurs if e["kind"] == "FAILED")
    nb_timeout = sum(1 for e in erreurs if e["kind"] == "TIMEOUT")
    nb_rejets = sum(1 for e in erreurs if e["kind"] == "REJETE")

    return render(request, "erreurs.html", {
        "erreurs": erreurs,
        "nb_erreurs": len(erreurs),
        "nb_runs_impactes": len(run_ids),
        "nb_failed": nb_failed,
        "nb_timeout": nb_timeout,
        "nb_rejets": nb_rejets,
    })


@login_required
def supprimer_execution(request: HttpRequest, id: int) -> HttpResponse:
    """
    Supprime un tir d'exécution et ses résultats associés.
    """
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    run = get_object_or_404(ExecutionRun, id=id, campagne__application=active_application)
    run.delete()
    messages.success(request, f"Rapport #{id} supprimé.")
    return redirect("execution_run")
