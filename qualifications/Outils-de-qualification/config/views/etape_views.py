import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.db.models import Prefetch
from config.models import EtapeTest, CasDeTest
from config.forms import EtapeTestForm
from config.context_processors import require_active_application


@login_required
@permission_required("config.view_etapetest", raise_exception=True)
def liste_etapes(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    cas_id = request.GET.get("cas_id")
    tous_les_cas = (
        CasDeTest.objects.filter(application=active_application)
        .select_related("prerequis")
        .prefetch_related("suites_playlist")
        .order_by("ordre", "id")
    )

    cas_selectionne = None
    if cas_id:
        try:
            cas_id = int(cas_id)
            cas_selectionne = tous_les_cas.filter(id=cas_id).first()
            if not cas_selectionne:
                cas_id = None
        except (ValueError, TypeError):
            cas_id = None

    etapes_prefetch = Prefetch("etapes", queryset=EtapeTest.objects.order_by("ordre", "id"))
    if cas_id:
        cas_groupes = tous_les_cas.filter(id=cas_id).prefetch_related(etapes_prefetch)
    else:
        cas_groupes = tous_les_cas.prefetch_related(etapes_prefetch)

    return render(request, "etapes.html", {
        "cas_groupes": cas_groupes,
        "tous_les_cas": tous_les_cas,
        "cas_selectionne_id": cas_id,
        "cas_selectionne": cas_selectionne,
    })


@login_required
@permission_required("config.add_etapetest", raise_exception=True)
def creer_etape(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    cas_id = request.GET.get("cas_id")
    if request.method == "POST":
        form = EtapeTestForm(request.POST, active_application=active_application)
        if form.is_valid():
            etape = form.save()
            return redirect(f"/etapes/?cas_id={etape.cas_test_id}")
    else:
        initial = {}
        if cas_id:
            try:
                cas_obj = CasDeTest.objects.get(id=cas_id, application=active_application)
                initial["cas_test"] = cas_obj
                initial["ordre"] = cas_obj.etapes.count() + 1
            except CasDeTest.DoesNotExist:
                pass
        form = EtapeTestForm(initial=initial, active_application=active_application)

    return render(request, "creer_etape.html", {"form": form, "cas_id": cas_id})


@login_required
@permission_required("config.change_etapetest", raise_exception=True)
def modifier_etape(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    etape = get_object_or_404(EtapeTest, id=id, cas_test__application=active_application)
    if request.method == "POST":
        form = EtapeTestForm(request.POST, instance=etape, active_application=active_application)
        if form.is_valid():
            etape = form.save()
            return redirect(f"/etapes/?cas_id={etape.cas_test_id}")
    else:
        form = EtapeTestForm(instance=etape, active_application=active_application)

    return render(request, "creer_etape.html", {"form": form, "cas_id": etape.cas_test_id})


@login_required
@permission_required("config.delete_etapetest", raise_exception=True)
def supprimer_etape(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    etape = get_object_or_404(EtapeTest, id=id, cas_test__application=active_application)
    cas_id = etape.cas_test_id
    etape.delete()
    return redirect(f"/etapes/?cas_id={cas_id}")


@login_required
@permission_required("config.change_etapetest", raise_exception=True)
@require_POST
def reordonner_etapes(request: HttpRequest) -> JsonResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return JsonResponse({"status": "error", "message": "Aucune application active"}, status=400)

    try:
        data = json.loads(request.body)
        ordre_ids = data.get("ordre_ids", [])
        with transaction.atomic():
            for position, etape_id in enumerate(ordre_ids, start=1):
                EtapeTest.objects.filter(
                    id=etape_id, cas_test__application=active_application
                ).update(ordre=position)
        return JsonResponse({"status": "ok", "message": "Ordre des étapes sauvegardé"})
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=400)
