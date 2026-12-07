from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission, User


def ensure_roles_and_demo_users() -> dict:
    """
    Crée les groupes RBAC (Testeur QA, Responsabilité Qualité) et les comptes
    de démonstration par défaut s'ils n'existent pas encore.
    """
    qa_group, _ = Group.objects.get_or_create(name="Testeur QA")
    qa_perms = Permission.objects.filter(
        codename__in=[
            "view_projet",
            "view_applicationcible",
            "view_environnement",
            "add_suitedetest", "change_suitedetest", "view_suitedetest",
            "add_compositionsuite", "change_compositionsuite", "delete_compositionsuite", "view_compositionsuite",
            "add_casdetest", "change_casdetest", "view_casdetest",
            "add_etapetest", "change_etapetest", "view_etapetest",
            "add_campagnetest", "change_campagnetest", "view_campagnetest",
            "add_executionrun", "view_executionrun",
            "view_resultatdetail", "view_resultatetape", "view_artefacttest",
            "view_erreurs_execution",     
        ]
    )
    qa_group.permissions.set(qa_perms)

    resp_group, _ = Group.objects.get_or_create(name="Responsabilité Qualité")
    resp_perms = Permission.objects.filter(
        codename__in=[
            "view_projet",
            "view_applicationcible",
            "view_environnement",
            "view_suitedetest",
            "view_compositionsuite",
            "view_casdetest",
            "view_etapetest",
            "view_campagnetest",
            "view_executionrun",
            "view_resultatdetail",
            "view_resultatetape",
            "view_artefacttest",
            "view_erreurs_execution",
        ]
    )
    resp_group.permissions.set(resp_perms)

    dev_group, _ = Group.objects.get_or_create(name="Développeur")    
    dev_perms = Permission.objects.filter(
        codename__in=[
            "view_projet",
            "view_applicationcible",
            "view_environnement",
            "view_executionrun",
            "view_resultatdetail",
            "view_resultatetape",
            "view_artefacttest",
            "view_erreurs_execution",
        ]
    )
    dev_group.permissions.set(dev_perms)


    created_users = []

    admin_user, created = User.objects.get_or_create(
        username="admin",
        defaults={
            "email": "admin@mediasoft.ci",
            "first_name": "Administrateur",
            "last_name": "Qualification",
            "is_staff": True,
            "is_superuser": True,
        },
    )
    if created:
        admin_user.set_password("admin123")
        admin_user.save()
        created_users.append("admin")

    qa_user, created = User.objects.get_or_create(
        username="testeur",
        defaults={
            "email": "testeur.qa@mediasoft.ci",
            "first_name": "Testeur",
            "last_name": "QA",
            "is_staff": False,
        },
    )
    if created:
        qa_user.set_password("testeur123")
        qa_user.save()
        created_users.append("testeur")
    qa_user.groups.add(qa_group)

    resp_user, created = User.objects.get_or_create(
        username="qualite",
        defaults={
            "email": "responsable.qualite@mediasoft.ci",
            "first_name": "Responsable",
            "last_name": "Qualité",
            "is_staff": False,
        },
    )
    if created:
        resp_user.set_password("qualite123")
        resp_user.save()
        created_users.append("qualite")
    resp_user.groups.add(resp_group)

    dev_user, created = User.objects.get_or_create(
        username="developpeur",
        defaults={
            "email": "developpeur.qualite@mediasoft.ci",
            "first_name": "developpeur",
            "last_name": "developpeur",
            "is_staff": False,
        },
    )
    if created:
        dev_user.set_password("developpeur123")
        dev_user.save()
        created_users.append("developpeur")
    dev_user.groups.add(dev_group)

    return {
        "groups": ["Testeur QA", "Responsabilité Qualité","Développeur"],
        "created_users": created_users,
    }


class Command(BaseCommand):
    help = "Initialise les rôles RBAC (Testeur QA, Responsabilité Qualité,Développeur) et les comptes par défaut."

    def handle(self, *args, **kwargs):
        result = ensure_roles_and_demo_users()
        self.stdout.write(
            self.style.SUCCESS(
                f"Groupes configurés : {', '.join(result['groups'])}"
            )
        )
        if result["created_users"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Comptes créés : {', '.join(result['created_users'])}"
                )
            )
        else:
            self.stdout.write("Tous les comptes de démonstration existent déjà.")
