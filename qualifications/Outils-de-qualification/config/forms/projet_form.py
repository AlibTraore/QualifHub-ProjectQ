from django import forms
from config.models import Projet

class ProjetForm(forms.ModelForm):
    class Meta:
        model = Projet
        fields = ["code_projet", "nom_projet"]
        widgets = {
            "code_projet": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Code du projet (ex: PRJ-01)"
            }),
            "nom_projet": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nom du projet"

            }),  
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['nom_projet'].label_from_instance = lambda obj: obj.nom_projet

