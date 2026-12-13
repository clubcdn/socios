from django.db import migrations, models


def separar(apps, schema_editor):
    """Reparte el 'nombre completo' guardado: las dos últimas palabras pasan a apellidos."""
    Integrante = apps.get_model("socios", "Integrante")
    for i in Integrante.objects.all():
        partes = i.nombre.split()
        corte = len(partes) - 2 if len(partes) > 2 else max(len(partes) - 1, 1)
        i.nombres, i.apellidos = " ".join(partes[:corte]), " ".join(partes[corte:])
        i.save(update_fields=["nombres", "apellidos"])


def unir(apps, schema_editor):
    Integrante = apps.get_model("socios", "Integrante")
    for i in Integrante.objects.all():
        i.nombre = f"{i.nombres} {i.apellidos}".strip()
        i.save(update_fields=["nombre"])


class Migration(migrations.Migration):
    dependencies = [("socios", "0003_fecha_local")]

    operations = [
        migrations.AddField("integrante", "nombres", models.CharField("Nombre", max_length=80, default=""), preserve_default=False),
        migrations.AddField("integrante", "apellidos", models.CharField("Apellidos", max_length=80, default=""), preserve_default=False),
        migrations.RunPython(separar, unir),
        migrations.RemoveField("integrante", "nombre"),
        migrations.RemoveField("integrante", "estudiante_universitario"),
    ]
