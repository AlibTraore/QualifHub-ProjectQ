from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.db.models import ProtectedError, Count
from django.contrib import messages
from config.models import Projet, ApplicationCible, Environnement, CasDeTest, ExecutionRun
from config.forms import ProjetForm
from config.context_processors import (
    clear_workspace_context,
    set_active_projet,
    get_active_context,
)


@login_required
def liste_projets(request: HttpRequest) -> HttpResponse:
    """
    Niveau 2 : Hub des Projets (Grille de cartes style Supabase Organization).
    """
    clear_workspace_context(request)
    projets = Projet.objects.annotate(
        nb_apps=Count("applications", distinct=True),
    ).order_by("code_projet")

    projets_cards = []
    for p in projets:
        nb_envs = Environnement.objects.filter(application__projet=p).count()
        nb_cas = CasDeTest.objects.filter(application__projet=p).count()
        dernier_run = (
            ExecutionRun.objects.filter(campagne__application__projet=p)
            .select_related("campagne", "environnement")
            .order_by("-date_debut")
            .first()
        )
        total_runs = ExecutionRun.objects.filter(campagne__application__projet=p).count()
        succes_runs = ExecutionRun.objects.filter(
            campagne__application__projet=p, statut_global="SUCCES"
        ).count()
        taux_succes = int((succes_runs / total_runs) * 100) if total_runs > 0 else None

        projets_cards.append({
            "projet": p,
            "nb_apps": p.nb_apps,
            "nb_envs": nb_envs,
            "nb_cas": nb_cas,
            "dernier_run": dernier_run,
            "taux_succes": taux_succes,
        })

    total_apps = ApplicationCible.objects.count()
    total_runs_all = ExecutionRun.objects.count()

    return render(request, "projets.html", {
        "projets": projets,
        "projets_cards": projets_cards,
        "total_apps": total_apps,
        "total_runs_all": total_runs_all,
    })


@login_required
def detail_projet(request: HttpRequest, id: int) -> HttpResponse:
    """
    Niveau 3 : Hub du Projet (uniquement les Applications Cibles du projet).
    """
    projet = get_object_or_404(Projet, id=id)
    set_active_projet(request, projet)

    applications = (
        ApplicationCible.objects.filter(projet=projet)
        .annotate(
            nb_envs=Count("environnements", distinct=True),
            nb_suites=Count("suites", distinct=True),
            nb_cas=Count("cas_de_test", distinct=True),
            nb_campagnes=Count("campagnes", distinct=True),
        )
        .order_by("nom_app")
    )

    return render(request, "detail_projet.html", {
        "projet": projet,
        "applications": applications,
    })


@login_required
def creer_projet(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = ProjetForm(request.POST)
        if form.is_valid():
            projet = form.save()
            set_active_projet(request, projet)
            messages.success(request, f"Projet « {projet.nom_projet} » créé. Ajoutez maintenant une application cible.")
            return redirect("detail_projet", id=projet.id)
    else:
        form = ProjetForm()
    return render(request, "creer_projet.html", {"form": form})


@login_required
def modifier_projet(request: HttpRequest, id: int) -> HttpResponse:
    projet = get_object_or_404(Projet, id=id)
    if request.method == "POST":
        form = ProjetForm(request.POST, instance=projet)
        if form.is_valid():
            projet = form.save()
            messages.success(request, "Projet modifié avec succès.")
            return redirect("detail_projet", id=projet.id)
    else:
        form = ProjetForm(instance=projet)
    return render(request, "creer_projet.html", {"form": form})


@login_required
def supprimer_projet(request: HttpRequest, id: int) -> HttpResponse:
    projet = get_object_or_404(Projet, id=id)
    active_projet, _ = get_active_context(request)
    try:
        nom = projet.nom_projet
        if active_projet and active_projet.id == projet.id:
            clear_workspace_context(request)
        projet.delete()
        messages.success(request, f"Le projet '{nom}' a été supprimé avec succès.")
    except ProtectedError:
        messages.error(
            request,
            "Impossible de supprimer ce projet car des dépendances protégées y sont associées.",
        )
    return redirect("liste_projets")
