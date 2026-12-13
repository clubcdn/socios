from django.contrib.auth import views as auth
from django.urls import path

from . import views

app_name = "socios"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    # Postulante
    path("solicitud/nueva/", views.nueva_solicitud, name="nueva"),
    path("solicitud/<uuid:token>/", views.seguimiento, name="seguimiento"),
    path("solicitud/<uuid:token>/corregir/", views.corregir_solicitud, name="corregir"),
    path("solicitud/<uuid:token>/reenviar/", views.reenviar, name="reenviar"),
    path("solicitud/<uuid:token>/documentos/", views.subir_documento, name="subir"),
    path("solicitud/<uuid:token>/documentos/<int:pk>/", views.ver_documento, name="documento"),
    # Ingreso de Secretaría, Directorio y Tesorería
    path("ingresar/", auth.LoginView.as_view(template_name="socios/ingresar.html", redirect_authenticated_user=True), name="ingresar"),
    path("salir/", auth.LogoutView.as_view(), name="salir"),
    # Gestión interna
    path("secretaria/", views.bandeja, name="bandeja"),
    path("secretaria/solicitud/<int:pk>/", views.detalle, name="detalle"),
    path("secretaria/solicitud/<int:pk>/documentos/", views.secretaria_subir, name="secretaria_subir"),
    path("secretaria/solicitud/<int:pk>/<slug:nombre>/", views.accion, name="accion"),
    path("secretaria/documentos/<int:pk>/", views.secretaria_documento, name="secretaria_documento"),
    path("secretaria/socios/", views.registro_socios, name="registro"),
]
