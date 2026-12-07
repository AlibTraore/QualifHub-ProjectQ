from django import forms
from config.models import EtapeTest, CasDeTest


class EtapeTestForm(forms.ModelForm):
    class Meta:
        model = EtapeTest
        fields = ["cas_test", "ordre", "action", "cible", "valeur", "resultat_attendu", "description"]
        widgets = {
            "cas_test": forms.Select(attrs={"class": "form-select"}),
            "ordre": forms.NumberInput(attrs={
                "class": "form-control",
                "min": 1
            }),
            "action": forms.Select(attrs={"class": "form-select"}),
            "cible": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Locator Playwright (ex: #btn-login, input[name='user'])"
            }),
            "valeur": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Valeur à saisir ou à vérifier"
            }),
            "resultat_attendu": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Comportement attendu après exécution"
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Explication humaine de l'étape"
            }),
        }

    def __init__(self, *args, active_application=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cas_test"].empty_label = "--- Sélectionnez un cas de test ---"
        if active_application:
            self.fields["cas_test"].queryset = (
                CasDeTest.objects.filter(application=active_application)
                .order_by("ordre", "id")
            )
        else:
            self.fields["cas_test"].queryset = CasDeTest.objects.none()
