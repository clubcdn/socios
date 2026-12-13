from django.apps import AppConfig


class SociosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "socios"
    verbose_name = "Registro de socios"

    def ready(self):
        from . import roles, signals  # noqa: F401
        roles.conectar(self)
