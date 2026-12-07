"""
URL configuration for config project.
"""
from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from config.views import (
    auth_views,
    projet_views,
    appication_cible_views,
    suite_views,
    cas_views,
    etape_views,
    environnement_views,
    campagne_views,
    execution_views,
)

urlpatterns = [
    path('admin/', admin.site.urls),

    # Niveau 1 : Authentification & Switcher de contexte
    path('login/', auth_views.login_view, name='login'),
    path('logout/', auth_views.logout_view, name='logout'),
    path('switch-context/', auth_views.switch_context_view, name='switch_context'),

    # Niveau 2 : Hub des Projets (Style Supabase)
    path('', projet_views.liste_projets, name='accueil'),
    path('projets/', projet_views.liste_projets, name='liste_projets'),
    path('projets/creer/', projet_views.creer_projet, name='creer_projet'),
    path('projets/<int:id>/', projet_views.detail_projet, name='detail_projet'),
    path('projets/modifier/<int:id>/', projet_views.modifier_projet, name='modifier_projet'),
    path('projets/supprimer/<int:id>/', projet_views.supprimer_projet, name='supprimer_projet'),

    # Niveau 3 & 4 : Applications Cibles & Workspace Application
    path('applications/', appication_cible_views.liste_applications_cible, name='liste_application_cible'),
    path('applications/creer/', appication_cible_views.creer_application, name='creer_application'),
    path('applications/<int:id>/', appication_cible_views.workspace_application, name='workspace_application'),
    path('applications/modifier/<int:id>/', appication_cible_views.modifier_application, name='modifier_application'),
    path('applications/supprimer/<int:id>/', appication_cible_views.supprimer_application, name='supprimer_application'),

    # Suites, Cas, Étapes, Environnements, Campagnes & Rapports (filtrés par contexte actif)
    path('suites/', suite_views.liste_suites, name='liste_suites'),
    path('suites/creer/', suite_views.creer_suite, name='creer_suite'),
    path('suites/modifier/<int:id>/', suite_views.modifier_suite, name='modifier_suite'),
    path('suites/supprimer/<int:id>/', suite_views.supprimer_suite, name='supprimer_suite'),

    path('cas-tests/', cas_views.liste_cas, name='liste_cas'),
    path('cas-tests/reordonner/', cas_views.reordonner_cas, name='reordonner_cas'),
    path('cas-tests/creer/', cas_views.creer_cas, name='creer_cas'),
    path('cas-tests/modifier/<int:id>/', cas_views.modifier_cas, name='modifier_cas'),
    path('cas-tests/supprimer/<int:id>/', cas_views.supprimer_cas, name='supprimer_cas'),

    path('etapes/', etape_views.liste_etapes, name='liste_etapes'),
    path('etapes/reordonner/', etape_views.reordonner_etapes, name='reordonner_etapes'),
    path('etapes/creer/', etape_views.creer_etape, name='creer_etape'),
    path('etapes/modifier/<int:id>/', etape_views.modifier_etape, name='modifier_etape'),
    path('etapes/supprimer/<int:id>/', etape_views.supprimer_etape, name='supprimer_etape'),

    path('environnements/', environnement_views.liste_environnements, name='liste_environnements'),
    path('environnements/creer/', environnement_views.creer_environnement, name='creer_environnement'),
    path('environnements/modifier/<int:id>/', environnement_views.modifier_environnement, name='modifier_environnement'),
    path('environnements/supprimer/<int:id>/', environnement_views.supprimer_environnement, name='supprimer_environnement'),

    path('campagnes/', campagne_views.liste_campagnes, name='liste_campagnes'),
    path('campagnes/creer/', campagne_views.creer_campagne, name='creer_campagne'),
    path('campagnes/modifier/<int:id>/', campagne_views.modifier_campagne, name='modifier_campagne'),
    path('campagnes/supprimer/<int:id>/', campagne_views.supprimer_campagne, name='supprimer_campagne'),
    path('campagnes/<int:id>/lancer/', campagne_views.lancer_campagne, name='lancer_campagne'),
    path('runs/<int:id>/', campagne_views.detail_run, name='detail_run'),
    path('runs/<int:id>/statut/', campagne_views.statut_run_api, name='statut_run_api'),
    path('runs/<int:id>/details-etape_run/', campagne_views.detail_etape_run, name='detail_etape_run'),

    path('executions/', execution_views.liste_executions, name='execution_run'),
    path('erreurs/', execution_views.liste_erreurs, name='liste_erreurs'),
    path('executions/supprimer/<int:id>/', execution_views.supprimer_execution, name='supprimer_execution'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
