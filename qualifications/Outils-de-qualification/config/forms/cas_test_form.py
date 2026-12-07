from django import forms
from django.db.models import Max
from config.models import CasDeTest, SuiteDeTest, CompositionSuite


class CasDeTestForm(forms.ModelForm):
    suites = forms.ModelMultipleChoiceField(
        queryset=SuiteDeTest.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
        label="Suites associées (optionnel)",
    )

    class Meta:
        model = CasDeTest
        fields = ["titre_test", "prerequis", "niveau_priorite", "type_test", "description"]
        widgets = {
            "titre_test": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Titre du cas de test (ex: Connexion réussie utilisateur)"
            }),
            "prerequis": forms.Select(attrs={"class": "form-select"}),
            "niveau_priorite": forms.Select(attrs={"class": "form-select"}),
            "type_test": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Description détaillée et pré-conditions du test"
            }),
        }

    def __init__(self, *args, active_application=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.active_application = active_application
        self.fields["prerequis"].empty_label = "Aucun pré-requis"
        self.fields["prerequis"].required = False

        if active_application:
            cas_qs = CasDeTest.objects.filter(application=active_application).order_by("ordre", "id")
            if self.instance.pk:
                cas_qs = cas_qs.exclude(pk=self.instance.pk)
            self.fields["prerequis"].queryset = cas_qs

            suites_qs = SuiteDeTest.objects.filter(application=active_application).order_by("nom_suite")
            self.fields["suites"].queryset = suites_qs
            if self.instance.pk and not self.is_bound:
                self.fields["suites"].initial = list(
                    self.instance.suites_playlist.values_list("id", flat=True)
                )
        else:
            self.fields["prerequis"].queryset = CasDeTest.objects.none()
            self.fields["suites"].queryset = SuiteDeTest.objects.none()

    def clean_prerequis(self):
        prereq = self.cleaned_data.get("prerequis")
        if not prereq:
            return prereq
        if self.instance.pk and prereq.pk == self.instance.pk:
            raise forms.ValidationError("Un cas de test ne peut pas être son propre pré-requis.")
        if self.active_application and prereq.application_id != self.active_application.id:
            raise forms.ValidationError("Le pré-requis doit appartenir à la même application cible.")
        courant = prereq
        vus = {self.instance.pk} if self.instance.pk else set()
        while courant is not None:
            if courant.pk in vus:
                raise forms.ValidationError("Dépendance circulaire détectée dans la chaîne des pré-requis.")
            vus.add(courant.pk)
            courant = courant.prerequis
        return prereq

    def sync_suites(self, cas: CasDeTest):
        """
        Synchronise l'appartenance de ce cas aux suites (playlists) cochées dans le formulaire.
        """
        selected_suite_ids = set(self.cleaned_data.get("suites").values_list("id", flat=True))
        existing_suite_ids = set(
            CompositionSuite.objects.filter(
                cas_de_test=cas,
                suite__application_id=cas.application_id,
            ).values_list("suite_id", flat=True)
        )

        to_remove = existing_suite_ids - selected_suite_ids
        if to_remove:
            CompositionSuite.objects.filter(cas_de_test=cas, suite_id__in=to_remove).delete()

        to_add = selected_suite_ids - existing_suite_ids
        for suite_id in to_add:
            max_ordre = (
                CompositionSuite.objects.filter(suite_id=suite_id)
                .aggregate(m=Max("ordre_execution"))
                .get("m")
                or 0
            )
            CompositionSuite.objects.create(
                suite_id=suite_id,
                cas_de_test=cas,
                ordre_execution=max_ordre + 1,
            )
