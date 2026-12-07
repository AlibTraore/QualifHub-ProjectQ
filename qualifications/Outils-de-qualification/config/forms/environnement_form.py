from django import forms
from config.models import Environnement


class EnvironnementForm(forms.ModelForm):
    class Meta:
        model = Environnement
        fields = ["nom_environnement", "type_environnement", "url_base"]
        widgets = {
            "nom_environnement": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nom (ex: Recette Mediasoft, Préprod Lafayette)"
            }),
            "type_environnement": forms.Select(attrs={"class": "form-select"}),
            "url_base": forms.URLInput(attrs={
                "class": "form-control",
                "placeholder": "https://recette.banque-digitale.mediasoft.ci"
            }),
        }
