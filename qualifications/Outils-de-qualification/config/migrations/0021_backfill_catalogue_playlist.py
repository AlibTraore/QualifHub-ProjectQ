from django.db import migrations


def backfill_catalogue_et_playlists(apps, schema_editor):
    CasDeTest = apps.get_model("config", "CasDeTest")
    CompositionSuite = apps.get_model("config", "CompositionSuite")

    for cas in CasDeTest.objects.select_related("suite").all():
        if cas.suite_id:
            if not cas.application_id and cas.suite and cas.suite.application_id:
                cas.application_id = cas.suite.application_id
                cas.save(update_fields=["application"])

            CompositionSuite.objects.get_or_create(
                suite_id=cas.suite_id,
                cas_de_test_id=cas.id,
                defaults={"ordre_execution": cas.ordre or 1},
            )


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("config", "0020_catalogue_playlist_prerequis"),
    ]

    operations = [
        migrations.RunPython(backfill_catalogue_et_playlists, reverse_noop),
    ]
