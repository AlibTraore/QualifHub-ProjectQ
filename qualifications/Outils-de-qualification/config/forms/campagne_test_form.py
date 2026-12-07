from django import forms
from config.models import CampagneTest, Environnement, SuiteDeTest, CasDeTest


class CampagneTestForm(forms.ModelForm):
    class Meta:
        model = CampagneTest
        fields = ["libelle_campagne", "environnement", "suite_de_test", "cas_de_test", "statut_campagne", "description"]
        widgets = {
            "libelle_campagne": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Libellé (ex: Campagne Recette Virement Q4)"
            }),
            "environnement": forms.Select(attrs={"class": "form-select"}),
            "suite_de_test": forms.Select(attrs={"class": "form-select"}),
            "cas_de_test": forms.CheckboxSelectMultiple(),
            "statut_campagne": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Objectifs et périmètre de la campagne"
            }),
        }

    def __init__(self, *args, active_application=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["environnement"].empty_label = "--- Sélectionnez un environnement ---"
        self.fields["suite_de_test"].empty_label = "--- Aucune (sélection à la carte uniquement) ---"
        self.fields["suite_de_test"].required = False
        self.fields["cas_de_test"].required = False

        if active_application:
            envs_qs = Environnement.objects.filter(application=active_application)
            self.fields["environnement"].queryset = envs_qs
            if not self.instance.pk and envs_qs.count() == 1:
                self.fields["environnement"].initial = envs_qs.first()
            self.fields["suite_de_test"].queryset = (
                SuiteDeTest.objects.filter(application=active_application)
                .prefetch_related("compositions")
                .order_by("nom_suite")
            )
            self.fields["cas_de_test"].queryset = (
                CasDeTest.objects.filter(application=active_application)
                .select_related("prerequis")
                .order_by("ordre", "id")
            )
        else:
            self.fields["environnement"].queryset = Environnement.objects.none()
            self.fields["suite_de_test"].queryset = SuiteDeTest.objects.none()
            self.fields["cas_de_test"].queryset = CasDeTest.objects.none()
