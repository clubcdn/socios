from django.db import migrations

# Lista inicial de ejemplo: la Secretaría la ajusta en /admin/ (Ramas deportivas).
RAMAS = ["Atletismo", "Básquetbol", "Deportes náuticos", "Fútbol", "Natación", "Tenis", "Vóleibol"]


def crear(apps, schema_editor):
    Rama = apps.get_model("socios", "RamaDeportiva")
    for nombre in RAMAS:
        Rama.objects.get_or_create(nombre=nombre)


class Migration(migrations.Migration):
    dependencies = [("socios", "0001_initial")]
    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
