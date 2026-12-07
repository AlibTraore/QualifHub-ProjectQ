from django import forms
from config.models import ApplicationCible


class ApplicationCibleForm(forms.ModelForm):
    class Meta:
        model = ApplicationCible
        fields = ["nom_app", "version_app", "description"]
        widgets = {
            "nom_app": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nom de l'application (ex: Portail Client Web)"
            }),
            "version_app": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Version déployée (ex: 1.0.0)"
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Description fonctionnelle de l'application (optionnel)"
            }),
        }
