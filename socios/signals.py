from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Documento


@receiver(post_delete, sender=Documento)
def borrar_archivo(sender, instance, **kwargs):
    """Al borrar un documento (o el integrante al que pertenece) se borra también el archivo."""
    if instance.archivo:
        instance.archivo.delete(save=False)
