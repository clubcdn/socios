from django import forms
from django.forms import modelformset_factory
from django.utils import timezone

from clientes.rut import formatear, normalizar, validar_rut

from .models import Documento, Integrante, RamaDeportiva, Solicitud, edad_en

TAMANO_MAX = 5 * 1024 * 1024
EXTENSIONES = {"pdf", "jpg", "jpeg", "png"}


class FechaInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kw):
        super().__init__(format="%Y-%m-%d", **kw)


class RutField(forms.CharField):
    def __init__(self, **kw):
        kw.setdefault("label", "C.I. (RUT)")
        kw.setdefault("max_length", 12)
        super().__init__(**kw)
        self.widget.attrs.update({"placeholder": "12.345.678-5", "data-rut": "", "autocomplete": "off"})

    def clean(self, value):
        value = super().clean(value)
        if value:
            validar_rut(value)
            return normalizar(value)
        return value


class ErroresAria:
    """Marca aria-invalid en los campos con error, para resaltarlos."""

    def full_clean(self):
        super().full_clean()
        for nombre in self.errors:
            if nombre in self.fields:
                self.fields[nombre].widget.attrs["aria-invalid"] = "true"


class SolicitudForm(ErroresAria, forms.ModelForm):
    ramas = forms.ModelMultipleChoiceField(
        label="Ramas deportivas que integrarán",
        queryset=RamaDeportiva.objects.filter(activa=True),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Debe inscribirse en al menos una rama deportiva."},
    )

    class Meta:
        model = Solicitud
        fields = ["tipo", "domicilio", "comuna", "ciudad", "ramas", "patrocinante1", "patrocinante2", "declaracion"]
        widgets = {"tipo": forms.RadioSelect}
        labels = {"patrocinante1": "Nombre socio patrocinante 1", "patrocinante2": "Nombre socio patrocinante 2"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["declaracion"].required = True
        self.fields["declaracion"].error_messages["required"] = "Debe aceptar la declaración para enviar la solicitud."
        self.fields["domicilio"].widget.attrs["autocomplete"] = "street-address"
        self.fields["ciudad"].widget.attrs["autocomplete"] = "address-level2"


class IntegranteForm(ErroresAria, forms.ModelForm):
    rut = RutField()

    class Meta:
        model = Integrante
        fields = ["nombres", "apellidos", "rut", "fecha_nacimiento", "nacionalidad", "estado_civil", "profesion",
                  "telefono_fijo", "celular", "email", "deportes"]
        widgets = {"fecha_nacimiento": FechaInput(), "telefono_fijo": forms.TextInput(attrs={"inputmode": "tel"}),
                   "celular": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "+56 9 1234 5678"})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        if self.instance.pk and not self.is_bound:
            self.initial["rut"] = formatear(self.instance.rut)

    def clean_fecha_nacimiento(self):
        f = self.cleaned_data["fecha_nacimiento"]
        if f > timezone.localdate():
            raise forms.ValidationError("La fecha de nacimiento no puede ser futura.")
        if f.year < 1900:
            raise forms.ValidationError("Revise el año de nacimiento.")
        return f


class PostulanteForm(IntegranteForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in ["nacionalidad", "estado_civil", "profesion", "celular", "email"]:
            self.fields[f].required = True

    def clean_fecha_nacimiento(self):
        f = super().clean_fecha_nacimiento()
        if edad_en(f, timezone.localdate()) < 18:
            raise forms.ValidationError("El postulante debe ser mayor de edad.")
        return f


class ConyugeForm(IntegranteForm):
    incluir = forms.BooleanField(label="Incluir cónyuge en la solicitud", required=False)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["incluir"].widget.attrs["data-toggle"] = "conyuge"
        if self.instance.pk:
            self.initial["incluir"] = True

    def full_clean(self):
        # Si no se incluye al cónyuge, el resto de los campos no se valida.
        if self.is_bound and not self.data.get(self.add_prefix("incluir")):
            self._errors = forms.utils.ErrorDict()
            self.cleaned_data = {"incluir": False}
            return
        super().full_clean()

    def clean(self):
        datos = super().clean()
        if datos.get("incluir") is not False:
            for f in ["nacionalidad", "estado_civil", "profesion"]:
                if not datos.get(f):
                    self.add_error(f, "Este campo es obligatorio.")
        return datos


class HijoForm(IntegranteForm):
    class Meta(IntegranteForm.Meta):
        fields = ["nombres", "apellidos", "rut", "fecha_nacimiento", "profesion", "deportes"]
        labels = {"profesion": "Actividad"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["profesion"].widget.attrs["placeholder"] = "Ej. estudiante, trabaja"


HijosFormSet = modelformset_factory(Integrante, form=HijoForm, extra=1, max_num=12, validate_max=True, can_delete=True)


class DocumentoForm(forms.Form):
    archivo = forms.FileField(label="Archivo (PDF, JPG o PNG, máx. 5 MB)")

    def clean_archivo(self):
        a = self.cleaned_data["archivo"]
        ext = a.name.rsplit(".", 1)[-1].lower() if "." in a.name else ""
        if ext not in EXTENSIONES:
            raise forms.ValidationError("Formato no permitido. Use PDF, JPG o PNG.")
        if a.size > TAMANO_MAX:
            raise forms.ValidationError("El archivo supera los 5 MB.")
        return a


def guardar_documento(integrante, tipo, archivo):
    doc = Documento.objects.filter(integrante=integrante, tipo=tipo).first()
    if doc:
        doc.archivo.delete(save=False)
    else:
        doc = Documento(integrante=integrante, tipo=tipo)
    doc.archivo = archivo
    doc.nombre_original = archivo.name[:200]
    doc.save()
    return doc


# ---- Secretaría ----

class LecturaForm(forms.Form):
    fecha = forms.DateField(label="Fecha", widget=FechaInput(), initial=timezone.localdate)


class PagoForm(forms.Form):
    fecha = forms.DateField(label="Fecha pago cuota incorporación", widget=FechaInput(), initial=timezone.localdate)


class ObservacionesForm(forms.ModelForm):
    class Meta:
        model = Solicitud
        fields = ["observaciones_patrocinantes", "observaciones_secretaria"]
        widgets = {"observaciones_patrocinantes": forms.Textarea(attrs={"rows": 4}),
                   "observaciones_secretaria": forms.Textarea(attrs={"rows": 4})}


class DevolucionForm(forms.Form):
    observaciones = forms.CharField(
        label="Qué debe corregir o completar (se envía por correo al postulante)",
        widget=forms.Textarea(attrs={"rows": 4}))


class RechazoForm(forms.Form):
    motivo = forms.CharField(label="Motivo del rechazo (se incluye en el correo al postulante)", widget=forms.Textarea(attrs={"rows": 3}))
