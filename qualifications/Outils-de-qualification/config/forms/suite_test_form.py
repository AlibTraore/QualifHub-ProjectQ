from django import forms
from config.models import SuiteDeTest, CasDeTest


class SuiteDeTestForm(forms.ModelForm):
    cas_inclus = forms.ModelMultipleChoiceField(
        queryset=CasDeTest.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
        label="Cas de test inclus (Playlist)",
    )
    cas_ordre = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = SuiteDeTest
        fields = ["nom_suite", "description"]
        widgets = {
            "nom_suite": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Intitulé de la suite (ex: Smoke Matinal, Non-Régression Virement)"
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Périmètre fonctionnel de cette playlist"
            }),
        }

    def __init__(self, *args, active_application=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.active_application = active_application

        if active_application:
            self.fields["cas_inclus"].queryset = (
                CasDeTest.objects.filter(application=active_application)
                .select_related("prerequis")
                .order_by("ordre", "id")
            )
        else:
            self.fields["cas_inclus"].queryset = CasDeTest.objects.none()

        if self.instance.pk and not self.is_bound:
            ordered_ids = list(
                self.instance.compositions.order_by("ordre_execution", "id")
                .values_list("cas_de_test_id", flat=True)
            )
            self.fields["cas_inclus"].initial = ordered_ids
            self.fields["cas_ordre"].initial = ",".join(str(i) for i in ordered_ids)

    def get_ordered_cas_ids(self):
        selected_ids = list(self.cleaned_data.get("cas_inclus").values_list("id", flat=True))
        selected_set = set(selected_ids)
        raw_ordre = (self.cleaned_data.get("cas_ordre") or "").strip()

        ordered = []
        if raw_ordre:
            for token in raw_ordre.split(","):
                token = token.strip()
                if token.isdigit():
                    cid = int(token)
                    if cid in selected_set and cid not in ordered:
                        ordered.append(cid)

        for cid in selected_ids:
            if cid not in ordered:
                ordered.append(cid)
        return ordered
