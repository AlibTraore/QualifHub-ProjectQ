from django.http import HttpRequest
from django.shortcuts import redirect
from django.contrib import messages
from config.models import Projet, ApplicationCible


def set_active_projet(request: HttpRequest, projet: Projet) -> None:
    """Enregistre le projet actif en session et réinitialise l'application active."""
    request.session["active_projet_id"] = projet.id
    request.session.pop("active_app_id", None)


def set_active_application(request: HttpRequest, application: ApplicationCible) -> None:
    """Enregistre l'application active et son projet parent en session."""
    request.session["active_app_id"] = application.id
    request.session["active_projet_id"] = application.projet_id


def clear_workspace_context(request: HttpRequest) -> None:
    """Réinitialise le contexte projet/application (retour au Hub des Projets)."""
    request.session.pop("active_projet_id", None)
    request.session.pop("active_app_id", None)


def get_active_context(request: HttpRequest) -> tuple[Projet | None, ApplicationCible | None]:
    """
    Retourne (active_projet, active_application) depuis la session.
    Nettoie automatiquement les références orphelines si l'objet a été supprimé.
    """
    active_projet = None
    active_application = None

    app_id = request.session.get("active_app_id")
    if app_id:
        active_application = (
            ApplicationCible.objects.select_related("projet").filter(id=app_id).first()
        )
        if active_application:
            active_projet = active_application.projet
            request.session["active_projet_id"] = active_projet.id
            return active_projet, active_application
        request.session.pop("active_app_id", None)

    projet_id = request.session.get("active_projet_id")
    if projet_id:
        active_projet = Projet.objects.filter(id=projet_id).first()
        if not active_projet:
            request.session.pop("active_projet_id", None)

    return active_projet, None


def require_active_application(request: HttpRequest):
    """
    Garde-fou pour toutes les vues du Niveau 4 (Workspace Application).
    Retourne (active_projet, active_application, None) si une application est active,
    sinon (active_projet, None, redirect_response).
    """
    active_projet, active_application = get_active_context(request)
    if active_application:
        return active_projet, active_application, None

    messages.info(request, "Veuillez d'abord sélectionner une application cible.")
    if active_projet:
        return active_projet, None, redirect("detail_projet", id=active_projet.id)
    return None, None, redirect("liste_projets")


def get_user_role_label(user) -> str:
    """Retourne le libellé métier du rôle de l'utilisateur connecté."""
    if not user or not user.is_authenticated:
        return "Visiteur"
    if user.is_superuser:
        return "Administrateur"
    groups = list(user.groups.values_list("name", flat=True))
    if "Testeur QA" in groups:
        return "Testeur QA"
    if "Responsabilité Qualité" in groups:
        return "Responsabilité Qualité"
    return groups[0] if groups else "Opérateur QA"


def workspace_context(request: HttpRequest) -> dict:
    """
    Injecte le contexte Workspace (Style Supabase) dans tous les gabarits :
    active_projet, active_application, nav_level, switchers et rôle utilisateur.
    """
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {
            "active_projet": None,
            "active_application": None,
            "nav_level": "auth",
            "all_projets_nav": Projet.objects.none(),
            "projet_applications_nav": ApplicationCible.objects.none(),
            "user_role_label": "Visiteur",
        }

    active_projet, active_application = get_active_context(request)

    if active_application:
        nav_level = "application"
    elif active_projet:
        nav_level = "projet"
    else:
        nav_level = "projets"

    all_projets_nav = Projet.objects.all().order_by("code_projet")
    projet_applications_nav = (
        ApplicationCible.objects.filter(projet=active_projet).order_by("nom_app")
        if active_projet
        else ApplicationCible.objects.none()
    )

    return {
        "active_projet": active_projet,
        "active_application": active_application,
        "nav_level": nav_level,
        "all_projets_nav": all_projets_nav,
        "projet_applications_nav": projet_applications_nav,
        "user_role_label": get_user_role_label(request.user),
    }
