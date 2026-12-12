from django import forms

from .models import Cliente
from .rut import formatear, normalizar, validar_rut

CIUDADES = [
    "Santiago", "Valparaíso", "Viña del Mar", "Concepción", "La Serena", "Coquimbo",
    "Antofagasta", "Temuco", "Rancagua", "Talca", "Arica", "Iquique", "Puerto Montt",
    "Chillán", "Los Ángeles", "Calama", "Copiapó", "Osorno", "Valdivia", "Punta Arenas",
    "Quilpué", "Curicó", "Ovalle", "Coyhaique",
]


class ClienteForm(forms.ModelForm):
    # El campo admite puntos al escribir (12.345.678-5), por eso es más largo que el del modelo.
    rut = forms.CharField(label="RUT", max_length=12)

    class Meta:
        model = Cliente
        fields = ["rut", "nombre", "direccion", "ciudad"]
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Nombre o razón social", "autocomplete": "name"}),
            "direccion": forms.TextInput(attrs={"placeholder": "Calle, número, depto.", "autocomplete": "street-address"}),
            "ciudad": forms.TextInput(attrs={"placeholder": "Ej. Santiago", "list": "ciudades", "autocomplete": "address-level2"}),
        }
        error_messages = {
            "rut": {"unique": "Ya existe un cliente con este RUT."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rut"].widget.attrs.update({"placeholder": "12.345.678-5", "autocomplete": "off", "data-rut": ""})
        if self.instance.pk and not self.is_bound:
            self.initial["rut"] = formatear(self.instance.rut)

    def full_clean(self):
        super().full_clean()
        # Marca los campos con error para que el CSS los resalte (y los lectores de pantalla lo anuncien).
        for nombre in self.errors:
            if nombre in self.fields:
                self.fields[nombre].widget.attrs["aria-invalid"] = "true"

    def clean_rut(self):
        valor = self.cleaned_data["rut"]
        validar_rut(valor)
        rut = normalizar(valor)
        existe = Cliente.objects.filter(rut=rut).exclude(pk=self.instance.pk).exists()
        if existe:
            raise forms.ValidationError("Ya existe un cliente con este RUT.")
        return rut

    def _limpiar_texto(self, campo, minimo, mensaje):
        valor = " ".join(self.cleaned_data[campo].split())
        if len(valor) < minimo:
            raise forms.ValidationError(mensaje)
        return valor

    def clean_nombre(self):
        return self._limpiar_texto("nombre", 3, "Ingrese el nombre (mínimo 3 caracteres).")

    def clean_direccion(self):
        return self._limpiar_texto("direccion", 5, "Ingrese la dirección completa.")

    def clean_ciudad(self):
        return self._limpiar_texto("ciudad", 2, "Ingrese la ciudad.")
