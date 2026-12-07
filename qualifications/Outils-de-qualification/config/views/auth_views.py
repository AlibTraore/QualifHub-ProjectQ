from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpRequest, HttpResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme

from config.models import Projet, ApplicationCible
from config.context_processors import (
    clear_workspace_context,
    set_active_projet,
    set_active_application,
)
from config.management.commands.setup_roles import ensure_roles_and_demo_users


def login_view(request: HttpRequest) -> HttpResponse:
    """
    Page de connexion autonome (Niveau 1).
    Initialise automatiquement les rôles et comptes par défaut si la table User est vide.
    """
    if request.user.is_authenticated:
        return redirect("liste_projets")

    if not User.objects.exists():
        ensure_roles_and_demo_users()

    next_url = request.POST.get("next") or request.GET.get("next") or ""

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            clear_workspace_context(request)
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}
            ):
                return redirect(next_url)
            return redirect("liste_projets")

        messages.error(request, "Identifiant ou mot de passe incorrect.")

    return render(request, "login.html", {"next": next_url})


def logout_view(request: HttpRequest) -> HttpResponse:
    """Déconnecte l'utilisateur et nettoie le contexte workspace."""
    clear_workspace_context(request)
    logout(request)
    messages.info(request, "Vous avez été déconnecté.")
    return redirect("login")


@login_required
def switch_context_view(request: HttpRequest) -> HttpResponse:
    """
    Permet de basculer rapidement entre projets et applications depuis le Switcher Topbar.
    """
    app_id = request.GET.get("app_id")
    projet_id = request.GET.get("projet_id")

    if app_id:
        app = get_object_or_404(ApplicationCible.objects.select_related("projet"), id=app_id)
        set_active_application(request, app)
        return redirect("workspace_application", id=app.id)

    if projet_id:
        projet = get_object_or_404(Projet, id=projet_id)
        set_active_projet(request, projet)
        return redirect("detail_projet", id=projet.id)

    clear_workspace_context(request)
    return redirect("liste_projets")
