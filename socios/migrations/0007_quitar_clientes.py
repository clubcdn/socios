from django.db import migrations


def quitar_clientes(apps, schema_editor):
    """Elimina los restos de la antigua pantalla de clientes: su tabla, sus permisos y su registro de migraciones."""
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.filter(app_label="clientes").delete()  # borra también sus permisos
    with schema_editor.connection.cursor() as c:
        c.execute("DROP TABLE IF EXISTS clientes_cliente")
        c.execute("DELETE FROM django_migrations WHERE app = 'clientes'")


class Migration(migrations.Migration):
    dependencies = [
        ("socios", "0006_roles_y_devolucion"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(quitar_clientes, migrations.RunPython.noop)]
