import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from clientes.rut import formatear, validar_rut


def edad_en(nacimiento, fecha):
    return fecha.year - nacimiento.year - ((fecha.month, fecha.day) < (nacimiento.month, nacimiento.day))


class RamaDeportiva(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "rama deportiva"
        verbose_name_plural = "ramas deportivas"

    def __str__(self):
        return self.nombre


class Solicitud(models.Model):
    class Tipo(models.TextChoices):
        PRIMERA = "primera", "Primera postulación"
        REINCORPORACION = "reincorporacion", "Reincorporación"

    class Estado(models.TextChoices):
        RECIBIDA = "recibida", "Recibida"
        PRIMERA_LECTURA = "primera_lectura", "Leída en 1ª lectura"
        SEGUNDA_LECTURA = "segunda_lectura", "Leída en 2ª lectura"
        DEVUELTA = "devuelta", "Devuelta al postulante"
        ACEPTADA = "aceptada", "Aceptada por el Directorio"
        INSCRITA = "inscrita", "Inscrita oficialmente"
        RECHAZADA = "rechazada", "Rechazada"

    EN_CURSO = [Estado.RECIBIDA, Estado.PRIMERA_LECTURA, Estado.SEGUNDA_LECTURA, Estado.DEVUELTA, Estado.ACEPTADA]
    # Etapas en que Secretaría revisa: se pueden subir documentos y devolver al postulante.
    EN_REVISION = [Estado.RECIBIDA, Estado.PRIMERA_LECTURA, Estado.SEGUNDA_LECTURA]

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    tipo = models.CharField("Tipo", max_length=20, choices=Tipo.choices, default=Tipo.PRIMERA)
    fecha = models.DateField("Fecha", default=timezone.localdate)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.RECIBIDA)

    domicilio = models.CharField("Domicilio particular", max_length=200)
    comuna = models.CharField("Comuna", max_length=80)
    ciudad = models.CharField("Ciudad", max_length=80)
    ramas = models.ManyToManyField(RamaDeportiva, verbose_name="Ramas deportivas que integrarán")

    patrocinante1 = models.CharField("Socio patrocinante 1", max_length=120)
    patrocinante2 = models.CharField("Socio patrocinante 2", max_length=120)
    observaciones_patrocinantes = models.TextField("Observaciones socios patrocinantes", blank=True)

    declaracion = models.BooleanField("Declaro que la información entregada es fidedigna y acepto todos los términos del CDN")

    # Informe de Secretaría
    fecha_primera_lectura = models.DateField("Leído en 1ª lectura", null=True, blank=True)
    fecha_segunda_lectura = models.DateField("Leído en 2ª lectura", null=True, blank=True)
    fecha_aceptacion = models.DateField("Aceptada por el Directorio", null=True, blank=True)
    fecha_inscripcion = models.DateField("Inscrito oficialmente", null=True, blank=True)
    fecha_pago_cuota = models.DateField("Fecha pago cuota incorporación", null=True, blank=True)
    visto_bueno = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="V°B° Secretario General",
                                    null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    observaciones_secretaria = models.TextField("Observaciones de Secretaría", blank=True)
    documentacion_conforme = models.DateField("Documentación conforme", null=True, blank=True)
    documentacion_revisada_por = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Documentación revisada por",
                                                   null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    observaciones_devolucion = models.TextField("Qué debe corregir o completar el postulante", blank=True)
    estado_antes_devolucion = models.CharField(max_length=20, choices=Estado.choices, blank=True)
    motivo_rechazo = models.TextField("Motivo de rechazo", blank=True)

    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]
        verbose_name = "solicitud de incorporación"
        verbose_name_plural = "solicitudes de incorporación"
        permissions = [
            ("ver_solicitudes", "Ver todas las solicitudes y el registro de socios"),
            ("revisar_solicitudes", "Secretaría: revisar documentación, devolver, registrar lecturas e inscribir"),
            ("resolver_solicitudes", "Directorio: aceptar o rechazar solicitudes"),
            ("registrar_pago", "Tesorería: registrar el pago de la cuota de incorporación"),
        ]

    def __str__(self):
        return f"N° {self.numero} · {self.postulante.nombre if self.postulante else ''}"

    @property
    def numero(self):
        return f"{self.fecha.year}-{self.pk:05d}" if self.pk else ""

    @property
    def postulante(self):
        return self.integrantes.filter(parentesco=Integrante.Parentesco.POSTULANTE).first()

    @property
    def conyuge(self):
        return self.integrantes.filter(parentesco=Integrante.Parentesco.CONYUGE).first()

    @property
    def hijos(self):
        return self.integrantes.filter(parentesco=Integrante.Parentesco.HIJO)

    @property
    def en_curso(self):
        return self.estado in self.EN_CURSO

    @property
    def en_revision(self):
        return self.estado in self.EN_REVISION

    @property
    def admite_documentos(self):
        """El postulante puede subir documentos mientras Secretaría no los da por conformes."""
        return (self.en_revision and not self.documentacion_conforme) or self.estado == self.Estado.DEVUELTA

    @property
    def situacion_documentos(self):
        if self.estado == self.Estado.DEVUELTA:
            return "Devuelta al postulante"
        if self.documentacion_conforme:
            return "Conforme"
        return "Por revisar" if self.en_curso else ""

    def documentos_pendientes(self):
        """Lista de (integrante, tipo) que aún no tienen archivo."""
        pendientes = []
        for i in self.integrantes.prefetch_related("documentos"):
            tiene = {d.tipo for d in i.documentos.all()}
            pendientes += [(i, t) for t in i.documentos_requeridos() if t not in tiene]
        return pendientes

    def impedimentos_inscripcion(self):
        """Lo que falta para poder inscribir oficialmente. Vacío = se puede."""
        faltas = []
        if self.estado != self.Estado.ACEPTADA:
            faltas.append("Que el Directorio acepte la solicitud (después de la 2ª lectura).")
        if not self.fecha_pago_cuota:
            faltas.append("Registrar la fecha de pago de la cuota de incorporación.")
        n = len(self.documentos_pendientes())
        if n:
            faltas.append(f"Faltan {n} documento(s) del grupo familiar.")
        return faltas

    def destinatarios(self):
        """Correos del postulante y del cónyuge, sin repetir."""
        correos = [i.email for i in self.integrantes.exclude(parentesco=Integrante.Parentesco.HIJO) if i.email]
        return list(dict.fromkeys(correos))

    def registrar(self, accion, usuario=None, detalle=""):
        return self.eventos.create(accion=accion, usuario=usuario, detalle=detalle)


class Integrante(models.Model):
    class Parentesco(models.TextChoices):
        POSTULANTE = "postulante", "Postulante"
        CONYUGE = "conyuge", "Cónyuge"
        HIJO = "hijo", "Hijo/a"

    class EstadoCivil(models.TextChoices):
        SOLTERO = "soltero", "Soltero/a"
        CASADO = "casado", "Casado/a"
        CONVIVIENTE = "conviviente", "Conviviente civil"
        DIVORCIADO = "divorciado", "Divorciado/a"
        VIUDO = "viudo", "Viudo/a"

    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="integrantes")
    parentesco = models.CharField(max_length=12, choices=Parentesco.choices)
    nombres = models.CharField("Nombre", max_length=80)
    apellidos = models.CharField("Apellidos", max_length=80)
    rut = models.CharField("C.I. (RUT)", max_length=10, validators=[validar_rut])
    fecha_nacimiento = models.DateField("Fecha de nacimiento")
    nacionalidad = models.CharField("Nacionalidad", max_length=50, blank=True)
    estado_civil = models.CharField("Estado civil", max_length=12, choices=EstadoCivil.choices, blank=True)
    profesion = models.CharField("Profesión / actividad", max_length=120, blank=True)
    telefono_fijo = models.CharField("Teléfono fijo", max_length=20, blank=True)
    celular = models.CharField("Teléfono celular", max_length=20, blank=True)
    email = models.EmailField("Email", blank=True)
    deportes = models.CharField("Deportes que practica", max_length=200, blank=True)

    ORDEN = {Parentesco.POSTULANTE: 0, Parentesco.CONYUGE: 1, Parentesco.HIJO: 2}

    class Meta:
        ordering = ["solicitud", "id"]
        constraints = [models.UniqueConstraint(fields=["solicitud", "rut"], name="rut_unico_por_solicitud")]

    def __str__(self):
        return f"{self.nombre} ({self.get_parentesco_display()})"

    @property
    def nombre(self):
        return f"{self.nombres} {self.apellidos}".strip()

    @property
    def rut_formateado(self):
        return formatear(self.rut)

    @property
    def edad(self):
        return edad_en(self.fecha_nacimiento, self.solicitud.fecha if self.solicitud_id else timezone.localdate())

    def documentos_requeridos(self):
        """Según los puntos 2 y 3 de 'Importante' de la solicitud."""
        req = [Documento.Tipo.FOTO, Documento.Tipo.NACIMIENTO]
        if self.edad >= 18:
            req.append(Documento.Tipo.ANTECEDENTES)
        return req

    def documentos_opcionales(self):
        """La matrícula solo corresponde a hijos que estudian en la universidad:
        se puede subir, pero no se exige para inscribir."""
        return [Documento.Tipo.MATRICULA] if self.parentesco == self.Parentesco.HIJO else []


def ruta_documento(instancia, archivo):
    ext = archivo.rsplit(".", 1)[-1].lower() if "." in archivo else "bin"
    return f"documentos/{instancia.integrante.solicitud.token}/{uuid.uuid4().hex}.{ext}"


class Documento(models.Model):
    class Tipo(models.TextChoices):
        FOTO = "foto", "Foto tamaño carné"
        NACIMIENTO = "nacimiento", "Certificado de nacimiento"
        ANTECEDENTES = "antecedentes", "Certificado de antecedentes"
        MATRICULA = "matricula", "Certificado de matrícula"

    integrante = models.ForeignKey(Integrante, on_delete=models.CASCADE, related_name="documentos")
    tipo = models.CharField(max_length=14, choices=Tipo.choices)
    archivo = models.FileField(upload_to=ruta_documento)
    nombre_original = models.CharField(max_length=200)
    subido = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["integrante", "tipo"], name="un_documento_por_tipo")]

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.integrante.nombre}"


class Evento(models.Model):
    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="eventos")
    fecha = models.DateTimeField(auto_now_add=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=120)
    detalle = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]


class Socio(models.Model):
    """Registro de socios: se crea al inscribir oficialmente una solicitud. El grupo familiar
    es el de la solicitud."""
    numero = models.PositiveIntegerField("N° de socio", unique=True)
    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, related_name="socio")
    fecha_ingreso = models.DateField("Fecha de ingreso")
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["-numero"]

    def __str__(self):
        return f"Socio N° {self.numero} · {self.solicitud.postulante.nombre}"
