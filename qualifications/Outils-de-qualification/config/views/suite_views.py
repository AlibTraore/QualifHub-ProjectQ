import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpRequest, HttpResponse
from django.db.models import Count, Prefetch
from django.contrib import messages
from config.models import SuiteDeTest, CasDeTest, CompositionSuite
from config.forms import SuiteDeTestForm
from config.services.prerequis_service import analyser_prerequis
from config.context_processors import require_active_application


def _build_suite_form_context(active_application, form, suite=None):
    all_cas = list(
        CasDeTest.objects.filter(application=active_application)
        .select_related("prerequis")
        .order_by("ordre", "id")
    )
    cas_by_id = {c.id: c for c in all_cas}

    if form.is_bound:
        raw_selected = form.data.getlist("cas_inclus")
        selected_ids = [int(x) for x in raw_selected if str(x).isdigit() and int(x) in cas_by_id]
        raw_ordre = (form.data.get("cas_ordre") or "").strip()
        ordered_selected = []
        if raw_ordre:
            for tok in raw_ordre.split(","):
                tok = tok.strip()
                if tok.isdigit() and int(tok) in selected_ids and int(tok) not in ordered_selected:
                    ordered_selected.append(int(tok))
        for cid in selected_ids:
            if cid not in ordered_selected:
                ordered_selected.append(cid)
    elif suite and suite.pk:
        ordered_selected = list(
            suite.compositions.order_by("ordre_execution", "id")
            .values_list("cas_de_test_id", flat=True)
        )
    else:
        ordered_selected = []

    selected_set = set(ordered_selected)
    ordered_cas_list = [cas_by_id[cid] for cid in ordered_selected if cid in cas_by_id]
    ordered_cas_list += [c for c in all_cas if c.id not in selected_set]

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
        "cas_catalogue": ordered_cas_list,
        "selected_ids": selected_set,
        "cas_prerequis_json": json.dumps(cas_prerequis_map, ensure_ascii=False),
    }


@login_required
@permission_required("config.view_suitedetest", raise_exception=True)
def liste_suites(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    compositions_prefetch = Prefetch(
        "compositions",
        queryset=CompositionSuite.objects.select_related("cas_de_test__prerequis").order_by(
            "ordre_execution", "id"
        ),
    )
    suites = list(
        SuiteDeTest.objects.filter(application=active_application)
        .annotate(nb_cas=Count("cas_inclus", distinct=True))
        .prefetch_related(compositions_prefetch)
        .order_by("nom_suite")
    )

    for suite in suites:
        cas_ordonnes = [comp.cas_de_test for comp in suite.compositions.all()]
        suite.cas_playlist = cas_ordonnes
        suite.analyse_prerequis = analyser_prerequis(cas_ordonnes)

    return render(request, "suites.html", {"suites": suites})


@login_required
@permission_required("config.add_suitedetest", raise_exception=True)
def creer_suite(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    if request.method == "POST":
        form = SuiteDeTestForm(request.POST, active_application=active_application)
        if form.is_valid():
            suite = form.save(commit=False)
            suite.application = active_application
            suite.save()

            ordered_ids = form.get_ordered_cas_ids()
            cas_map = CasDeTest.objects.filter(
                id__in=ordered_ids, application=active_application
            ).select_related("prerequis").in_bulk()
            cas_selection = [cas_map[cid] for cid in ordered_ids if cid in cas_map]
            analyse = analyser_prerequis(cas_selection)

            inclure_prerequis = request.POST.get("inclure_prerequis") == "1"
            if inclure_prerequis and analyse["a_des_manquants"]:
                final_ids = [c.id for c in analyse["ordre_complet"]]
                suite.synchroniser_cas(final_ids)
                nb_ajoutes = len(analyse["manquants"])
                messages.success(
                    request,
                    f"Suite « {suite.nom_suite} » créée ({len(final_ids)} cas, dont {nb_ajoutes} pré-requis ajouté(s) en amont).",
                )
            else:
                suite.synchroniser_cas(ordered_ids)
                if analyse["a_des_manquants"]:
                    noms = ", ".join(c.titre_test for c in analyse["manquants"])
                    messages.warning(
                        request,
                        f"Suite « {suite.nom_suite} » créée, mais pré-requis manquant(s) : {noms}.",
                    )
                else:
                    messages.success(request, f"Suite « {suite.nom_suite} » créée ({len(ordered_ids)} cas).")

            return redirect("liste_suites")
    else:
        form = SuiteDeTestForm(active_application=active_application)

    ctx = _build_suite_form_context(active_application, form)
    return render(request, "creer_suite.html", ctx)


@login_required
@permission_required("config.change_suitedetest", raise_exception=True)
def modifier_suite(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    suite = get_object_or_404(SuiteDeTest, id=id, application=active_application)
    if request.method == "POST":
        form = SuiteDeTestForm(request.POST, instance=suite, active_application=active_application)
        if form.is_valid():
            suite = form.save(commit=False)
            suite.application = active_application
            suite.save()

            ordered_ids = form.get_ordered_cas_ids()
            cas_map = CasDeTest.objects.filter(
                id__in=ordered_ids, application=active_application
            ).select_related("prerequis").in_bulk()
            cas_selection = [cas_map[cid] for cid in ordered_ids if cid in cas_map]
            analyse = analyser_prerequis(cas_selection)

            inclure_prerequis = request.POST.get("inclure_prerequis") == "1"
            if inclure_prerequis and analyse["a_des_manquants"]:
                final_ids = [c.id for c in analyse["ordre_complet"]]
                suite.synchroniser_cas(final_ids)
                nb_ajoutes = len(analyse["manquants"])
                messages.success(
                    request,
                    f"Suite « {suite.nom_suite} » enregistrée ({len(final_ids)} cas, dont {nb_ajoutes} pré-requis ajouté(s)).",
                )
            else:
                suite.synchroniser_cas(ordered_ids)
                if analyse["a_des_manquants"]:
                    noms = ", ".join(c.titre_test for c in analyse["manquants"])
                    messages.warning(
                        request,
                        f"Suite « {suite.nom_suite} » modifiée, mais pré-requis manquant(s) : {noms}.",
                    )
                else:
                    messages.success(request, "Suite modifiée avec succès.")

            return redirect("liste_suites")
    else:
        form = SuiteDeTestForm(instance=suite, active_application=active_application)

    ctx = _build_suite_form_context(active_application, form, suite=suite)
    return render(request, "creer_suite.html", ctx)


@login_required
@permission_required("config.delete_suitedetest", raise_exception=True)
def supprimer_suite(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    suite = get_object_or_404(SuiteDeTest, id=id, application=active_application)
    suite.delete()
    messages.success(request, "Suite supprimée.")
    return redirect("liste_suites")
