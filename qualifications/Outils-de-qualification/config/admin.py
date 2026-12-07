from django.contrib import admin
from .models import (
    Projet, ApplicationCible, SuiteDeTest, CompositionSuite, CasDeTest, EtapeTest,
    Environnement, CampagneTest,
    ExecutionRun, ResultatDetail, ArtefactTest
)


@admin.register(Projet)
class ProjetAdmin(admin.ModelAdmin):
    list_display = ('code_projet', 'nom_projet', 'date_creation')
    search_fields = ('code_projet', 'nom_projet')


@admin.register(ApplicationCible)
class ApplicationCibleAdmin(admin.ModelAdmin):
    list_display = ('nom_app', 'projet', 'version_app', 'url_base')
    list_filter = ('projet',)
    search_fields = ('nom_app',)


class CompositionSuiteInline(admin.TabularInline):
    model = CompositionSuite
    extra = 1
    ordering = ('ordre_execution', 'id')


@admin.register(SuiteDeTest)
class SuiteDeTestAdmin(admin.ModelAdmin):
    list_display = ('nom_suite', 'application', 'nb_cas_playlist')
    list_filter = ('application',)
    search_fields = ('nom_suite',)
    inlines = [CompositionSuiteInline]

    def nb_cas_playlist(self, obj):
        return obj.cas_inclus.count()
    nb_cas_playlist.short_description = "Cas inclus"


@admin.register(CompositionSuite)
class CompositionSuiteAdmin(admin.ModelAdmin):
    list_display = ('suite', 'ordre_execution', 'cas_de_test')
    list_filter = ('suite__application', 'suite')
    ordering = ('suite', 'ordre_execution', 'id')


@admin.register(EtapeTest)
class EtapeTestAdmin(admin.ModelAdmin):
    list_display = ('cas_test', 'ordre', 'action', 'cible', 'valeur', 'resultat_attendu')
    ordering = ('cas_test__application__nom_app', 'cas_test', 'ordre')
    list_filter = ('cas_test__application', 'cas_test__niveau_priorite', 'action')
    search_fields = ('cas_test__titre_test', 'action', 'cible')


@admin.register(CasDeTest)
class CasDeTestAdmin(admin.ModelAdmin):
    list_display = ('titre_test', 'application', 'prerequis', 'niveau_priorite', 'type_test', 'ordre')
    list_filter = ('niveau_priorite', 'type_test', 'application')
    search_fields = ('titre_test',)


@admin.register(Environnement)
class EnvironnementAdmin(admin.ModelAdmin):
    list_display = ('nom_environnement', 'application', 'type_environnement', 'url_base')
    list_filter = ('type_environnement', 'application')
    search_fields = ('nom_environnement', 'application__nom_app')


@admin.register(CampagneTest)
class CampagneTestAdmin(admin.ModelAdmin):
    list_display = ('libelle_campagne', 'application', 'suite_de_test', 'environnement', 'statut_campagne', 'date_creation', 'nombre_de_tests')
    list_filter = ('statut_campagne', 'suite_de_test', 'environnement', 'application')
    search_fields = ('libelle_campagne', 'application__nom_app', 'application__projet__code_projet')
    filter_horizontal = ('cas_de_test',)

    def nombre_de_tests(self, obj):
        return obj.get_cas_de_test().count()
    nombre_de_tests.short_description = "Nb Tests"


class ResultatDetailInline(admin.TabularInline):
    model = ResultatDetail
    readonly_fields = ('cas_de_test', 'statut_unitaire', 'duree_unitaire_ms', 'message_erreur')
    can_delete = False
    extra = 0


@admin.register(ExecutionRun)
class ExecutionRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'campagne', 'environnement', 'statut_global', 'duree_totale_ms', 'date_debut')
    list_filter = ('statut_global', 'environnement', 'date_debut')
    inlines = [ResultatDetailInline]
    readonly_fields = ('date_debut', 'date_fin', 'duree_totale_ms')


@admin.register(ResultatDetail)
class ResultatDetailAdmin(admin.ModelAdmin):
    list_display = ('cas_de_test', 'execution_run', 'statut_unitaire', 'duree_unitaire_ms', 'message_erreur')
    list_filter = ('statut_unitaire', 'execution_run')


@admin.register(ArtefactTest)
class ArtefactTestAdmin(admin.ModelAdmin):
    list_display = ('type_artefact', 'resultat', 'projet', 'application', 'taille_octets', 'date_enregistrement')
    list_filter = ('type_artefact', 'projet', 'application')
