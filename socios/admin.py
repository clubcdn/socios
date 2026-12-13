from django.contrib import admin

from .models import Documento, Evento, Integrante, RamaDeportiva, Socio, Solicitud


@admin.register(RamaDeportiva)
class RamaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activa")
    list_editable = ("activa",)


class IntegranteInline(admin.StackedInline):
    model = Integrante
    extra = 0


class EventoInline(admin.TabularInline):
    model = Evento
    extra = 0
    readonly_fields = ("fecha", "usuario", "accion", "detalle")
    can_delete = False


@admin.register(Solicitud)
class SolicitudAdmin(admin.ModelAdmin):
    list_display = ("numero", "__str__", "tipo", "estado", "fecha")
    list_filter = ("estado", "tipo", "ramas")
    search_fields = ("integrantes__nombres", "integrantes__apellidos", "integrantes__rut")
    inlines = [IntegranteInline, EventoInline]
    readonly_fields = ("token", "creada")


@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ("numero", "__str__", "fecha_ingreso", "activo")
    list_filter = ("activo",)


admin.site.register(Documento)
admin.site.site_header = "Club Deportivo Nacional · Administración"
