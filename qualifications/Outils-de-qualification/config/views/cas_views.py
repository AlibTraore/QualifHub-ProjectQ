import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.db.models import Max
from django.contrib import messages
from config.models import CasDeTest, SuiteDeTest
from config.forms import CasDeTestForm
from config.context_processors import require_active_application


@login_required
@permission_required("config.view_casdetest", raise_exception=True)
def liste_cas(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    suite_filtre = None
    suite_id = request.GET.get("suite_id")
    cas_qs = (
        CasDeTest.objects.filter(application=active_application)
        .select_related("prerequis", "application")
        .prefetch_related("suites_playlist")
    )

    if suite_id and suite_id.isdigit():
        suite_filtre = SuiteDeTest.objects.filter(
            id=int(suite_id), application=active_application
        ).first()
        if suite_filtre:
            cas_qs = cas_qs.filter(suites_playlist=suite_filtre).order_by(
                "compositions_suite__ordre_execution", "ordre", "id"
            )
        else:
            cas_qs = cas_qs.order_by("ordre", "id")
    else:
        cas_qs = cas_qs.order_by("ordre", "id")

    suites_app = SuiteDeTest.objects.filter(application=active_application).order_by("nom_suite")

    return render(request, "cas_test.html", {
        "cas_list": cas_qs,
        "suites_app": suites_app,
        "suite_filtre": suite_filtre,
    })


@login_required
@permission_required("config.change_casdetest", raise_exception=True)
@require_POST
def reordonner_cas(request: HttpRequest) -> JsonResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return JsonResponse({"status": "error", "message": "Aucune application active"}, status=400)

    try:
        data = json.loads(request.body)
        ordre_ids = data.get("ordre_ids", [])
        with transaction.atomic():
            for position, cas_id in enumerate(ordre_ids, start=1):
                CasDeTest.objects.filter(
                    id=cas_id, application=active_application
                ).update(ordre=position)
        return JsonResponse({"status": "ok", "message": "Ordre mis à jour avec succès"})
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=400)


@login_required
@permission_required("config.add_casdetest", raise_exception=True)
def creer_cas(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    if request.method == "POST":
        form = CasDeTestForm(request.POST, active_application=active_application)
        if form.is_valid():
            cas = form.save(commit=False)
            cas.application = active_application
            max_ordre = (
                CasDeTest.objects.filter(application=active_application)
                .aggregate(m=Max("ordre"))
                .get("m")
                or 0
            )
            cas.ordre = max_ordre + 1
            cas.save()
            form.sync_suites(cas)
            messages.success(request, f"Cas de test « {cas.titre_test} » ajouté au catalogue.")
            return redirect("liste_cas")
    else:
        form = CasDeTestForm(active_application=active_application)

    return render(request, "creer_cas.html", {"form": form})


@login_required
@permission_required("config.change_casdetest", raise_exception=True)
def modifier_cas(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    cas = get_object_or_404(CasDeTest, id=id, application=active_application)
    if request.method == "POST":
        form = CasDeTestForm(request.POST, instance=cas, active_application=active_application)
        if form.is_valid():
            cas = form.save(commit=False)
            cas.application = active_application
            cas.save()
            form.sync_suites(cas)
            messages.success(request, "Cas de test modifié avec succès.")
            return redirect("liste_cas")
    else:
        form = CasDeTestForm(instance=cas, active_application=active_application)

    return render(request, "creer_cas.html", {"form": form})


@login_required
@permission_required("config.delete_casdetest", raise_exception=True)
def supprimer_cas(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    cas = get_object_or_404(CasDeTest, id=id, application=active_application)
    cas.delete()
    messages.success(request, "Cas de test supprimé.")
    return redirect("liste_cas")
