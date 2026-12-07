from .auth_views import login_view, logout_view, switch_context_view
from .projet_views import liste_projets, detail_projet, creer_projet, modifier_projet, supprimer_projet
from .appication_cible_views import (
    workspace_application,
    liste_applications_cible,
    creer_application,
    modifier_application,
    supprimer_application,
)
from .suite_views import liste_suites, creer_suite, modifier_suite, supprimer_suite
from .cas_views import liste_cas, creer_cas, modifier_cas, supprimer_cas, reordonner_cas
from .etape_views import liste_etapes, creer_etape, modifier_etape, supprimer_etape, reordonner_etapes
from .environnement_views import (
    liste_environnements,
    creer_environnement,
    modifier_environnement,
    supprimer_environnement,
)
from .campagne_views import (
    liste_campagnes,
    creer_campagne,
    modifier_campagne,
    supprimer_campagne,
    lancer_campagne,
    detail_run,
    detail_etape_run,
    statut_run_api,
)
from .execution_views import liste_executions, liste_erreurs, supprimer_execution

__all__ = [
    "login_view", "logout_view", "switch_context_view",
    "liste_projets", "detail_projet", "creer_projet", "modifier_projet", "supprimer_projet",
    "workspace_application", "liste_applications_cible", "creer_application", "modifier_application", "supprimer_application",
    "liste_suites", "creer_suite", "modifier_suite", "supprimer_suite",
    "liste_cas", "creer_cas", "modifier_cas", "supprimer_cas", "reordonner_cas",
    "liste_etapes", "creer_etape", "modifier_etape", "supprimer_etape", "reordonner_etapes",
    "liste_environnements", "creer_environnement", "modifier_environnement", "supprimer_environnement",
    "liste_campagnes", "creer_campagne", "modifier_campagne", "supprimer_campagne",
    "lancer_campagne", "detail_run", "detail_etape_run", "statut_run_api",
    "liste_executions", "liste_erreurs", "supprimer_execution",
]
