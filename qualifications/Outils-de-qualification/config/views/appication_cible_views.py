from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.db.models import ProtectedError
from django.contrib import messages
from config.models import (
    Projet,
    ApplicationCible,
    Environnement,
    SuiteDeTest,
    CasDeTest,
    EtapeTest,
    CampagneTest,
    ExecutionRun,
)
from config.forms import ApplicationCibleForm
from config.context_processors import (
    get_active_context,
    set_active_application,
    set_active_projet,
)


@login_required
def workspace_application(request: HttpRequest, id: int) -> HttpResponse:
    """
    Niveau 4 : Workspace dédié à une Application Cible (Dashboard filtré + Sidebar contextuelle).
    """
    application = get_object_or_404(ApplicationCible.objects.select_related("projet"), id=id)
    set_active_application(request, application)

    environnements = Environnement.objects.filter(application=application).order_by(
        "type_environnement", "nom_environnement"
    )
    suites = SuiteDeTest.objects.filter(application=application).order_by("nom_suite")
    cas_list = (
        CasDeTest.objects.filter(application=application)
        .select_related("prerequis")
        .prefetch_related("suites_playlist")
        .order_by("ordre", "id")
    )
    nb_etapes = EtapeTest.objects.filter(cas_test__application=application).count()
    campagnes = (
        CampagneTest.objects.filter(application=application)
        .select_related("environnement", "suite_de_test")
        .order_by("-date_creation")
    )
    derniers_runs = (
        ExecutionRun.objects.filter(campagne__application=application)
        .select_related("campagne", "environnement", "utilisateur")
        .order_by("-date_debut")[:6]
    )

    return render(request, "workspace_application.html", {
        "application": application,
        "projet": application.projet,
        "environnements": environnements,
        "suites": suites,
        "cas_list": cas_list,
        "nb_etapes": nb_etapes,
        "campagnes": campagnes,
        "derniers_runs": derniers_runs,
    })


@login_required
def liste_applications_cible(request: HttpRequest) -> HttpResponse:
    """Redirige vers le Hub du Projet actif ou le Hub des Projets."""
    active_projet, _ = get_active_context(request)
    if active_projet:
        return redirect("detail_projet", id=active_projet.id)
    return redirect("liste_projets")


@login_required
def creer_application(request: HttpRequest) -> HttpResponse:
    active_projet, _ = get_active_context(request)
    projet_id = request.GET.get("projet_id")
    if projet_id:
        active_projet = Projet.objects.filter(id=projet_id).first() or active_projet
        if active_projet:
            set_active_projet(request, active_projet)

    if not active_projet:
        messages.info(request, "Veuillez d'abord sélectionner un projet pour y créer une application.")
        return redirect("liste_projets")

    if request.method == "POST":
        form = ApplicationCibleForm(request.POST)
        if form.is_valid():
            app = form.save(commit=False)
            app.projet = active_projet
            app.save()
            set_active_application(request, app)
            messages.success(request, f"Application « {app.nom_app} » créée. Ajoutez maintenant un environnement !")
            return redirect("workspace_application", id=app.id)
    else:
        form = ApplicationCibleForm()

    return render(request, "creer_application.html", {"form": form, "projet": active_projet})


@login_required
def modifier_application(request: HttpRequest, id: int) -> HttpResponse:
    application = get_object_or_404(ApplicationCible.objects.select_related("projet"), id=id)
    if request.method == "POST":
        form = ApplicationCibleForm(request.POST, instance=application)
        if form.is_valid():
            app = form.save()
            messages.success(request, "Application cible modifiée avec succès.")
            return redirect("detail_projet", id=app.projet_id)
    else:
        form = ApplicationCibleForm(instance=application)

    return render(request, "creer_application.html", {"form": form, "projet": application.projet})


@login_required
def supprimer_application(request: HttpRequest, id: int) -> HttpResponse:
    application = get_object_or_404(ApplicationCible, id=id)
    projet = application.projet
    _, active_app = get_active_context(request)
    try:
        nom = application.nom_app
        if active_app and active_app.id == application.id:
            set_active_projet(request, projet)
        application.delete()
        messages.success(request, f"L'application '{nom}' a été supprimée avec succès.")
    except ProtectedError:
        messages.error(
            request,
            "Impossible de supprimer cette application car des dépendances protégées y sont associées.",
        )
    return redirect("detail_projet", id=projet.id)
