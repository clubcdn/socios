"""Roles del sistema. Cada rol es un grupo de Django con sus permisos.

Se crean (o se corrigen) solos cada vez que se ejecuta `python manage.py migrate`.
A cada persona se le asignan uno o más roles en /admin/ → Usuarios → Grupos.
"""
from django.db.models.signals import post_migrate

VER = "ver_solicitudes"
REVISAR = "revisar_solicitudes"
RESOLVER = "resolver_solicitudes"
PAGO = "registrar_pago"

# Los permisos están declarados en Solicitud.Meta.permissions.

SECRETARIA, DIRECTORIO, TESORERIA = "Secretaría", "Directorio", "Tesorería"

ROLES = {
    SECRETARIA: [VER, REVISAR],
    DIRECTORIO: [VER, RESOLVER],
    TESORERIA: [VER, PAGO],
}


def puede(usuario, permiso):
    return usuario.is_authenticated and usuario.has_perm(f"socios.{permiso}")


def crear_roles(sender, **kwargs):
    from django.contrib.auth.models import Group, Permission

    for nombre, codigos in ROLES.items():
        grupo, _ = Group.objects.get_or_create(name=nombre)
        grupo.permissions.set(Permission.objects.filter(content_type__app_label="socios", codename__in=codigos))


def conectar(app_config):
    post_migrate.connect(crear_roles, sender=app_config, dispatch_uid="socios.crear_roles")
