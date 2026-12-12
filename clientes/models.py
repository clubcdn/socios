from django.db import models

from .rut import formatear, validar_rut


class Cliente(models.Model):
    rut = models.CharField("RUT", max_length=10, unique=True, validators=[validar_rut],
                           help_text="Se guarda sin puntos, con guion: 12345678-5")
    nombre = models.CharField("Nombre", max_length=120)
    direccion = models.CharField("Dirección", max_length=160)
    ciudad = models.CharField("Ciudad", max_length=80)
    creado = models.DateTimeField("Creado", auto_now_add=True)
    actualizado = models.DateTimeField("Actualizado", auto_now=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def __str__(self):
        return f"{self.rut_formateado} · {self.nombre}"

    @property
    def rut_formateado(self):
        return formatear(self.rut)
