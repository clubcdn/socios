from django.contrib import admin

from .models import Cliente


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("rut_formateado", "nombre", "direccion", "ciudad", "creado")
    search_fields = ("rut", "nombre", "direccion", "ciudad")
    list_filter = ("ciudad",)
    readonly_fields = ("creado", "actualizado")

    @admin.display(description="RUT", ordering="rut")
    def rut_formateado(self, obj):
        return obj.rut_formateado
