from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.contrib import messages
from config.models import Environnement
from config.forms import EnvironnementForm
from config.context_processors import require_active_application


@login_required
def liste_environnements(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    environnements = Environnement.objects.filter(application=active_application).order_by(
        "type_environnement", "nom_environnement"
    )
    return render(request, "environnements.html", {"environnements": environnements})


@login_required
def creer_environnement(request: HttpRequest) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    if request.method == "POST":
        form = EnvironnementForm(request.POST)
        if form.is_valid():
            env = form.save(commit=False)
            env.application = active_application
            env.save()
            messages.success(request, f"Environnement « {env.nom_environnement} » créé pour {active_application.nom_app}.")
            return redirect("liste_environnements")
    else:
        form = EnvironnementForm()

    return render(request, "creer_environnement.html", {"form": form})


@login_required
def modifier_environnement(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    environnement = get_object_or_404(Environnement, id=id, application=active_application)
    if request.method == "POST":
        form = EnvironnementForm(request.POST, instance=environnement)
        if form.is_valid():
            form.save()
            messages.success(request, "Environnement modifié avec succès.")
            return redirect("liste_environnements")
    else:
        form = EnvironnementForm(instance=environnement)

    return render(request, "creer_environnement.html", {"form": form})


@login_required
def supprimer_environnement(request: HttpRequest, id: int) -> HttpResponse:
    _, active_application, redirect_resp = require_active_application(request)
    if redirect_resp:
        return redirect_resp

    environnement = get_object_or_404(Environnement, id=id, application=active_application)
    environnement.delete()
    messages.success(request, "Environnement supprimé.")
    return redirect("liste_environnements")
