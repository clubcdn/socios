from django.urls import path

from . import views

app_name = "socios"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    # Postulante
    path("solicitud/nueva/", views.nueva_solicitud, name="nueva"),
    path("solicitud/<uuid:token>/", views.seguimiento, name="seguimiento"),
    path("solicitud/<uuid:token>/documentos/", views.subir_documento, name="subir"),
    path("solicitud/<uuid:token>/documentos/<int:pk>/", views.ver_documento, name="documento"),
    # Secretaría
    path("secretaria/", views.bandeja, name="bandeja"),
    path("secretaria/solicitud/<int:pk>/", views.detalle, name="detalle"),
    path("secretaria/solicitud/<int:pk>/documentos/", views.secretaria_subir, name="secretaria_subir"),
    path("secretaria/solicitud/<int:pk>/<slug:nombre>/", views.accion, name="accion"),
    path("secretaria/documentos/<int:pk>/", views.secretaria_documento, name="secretaria_documento"),
    path("secretaria/socios/", views.registro_socios, name="registro"),
]
