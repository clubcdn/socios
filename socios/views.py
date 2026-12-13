from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Max, Q, Value
from django.db.models.functions import Concat, Replace
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from clientes.rut import limpiar

from . import roles
from .forms import (ConyugeForm, DevolucionForm, DocumentoForm, HijosFormSet, LecturaForm, ObservacionesForm,
                    PagoForm, PostulanteForm, RechazoForm, SolicitudForm, guardar_documento)
from .models import Documento, Integrante, Socio, Solicitud

P = Integrante.Parentesco
E = Solicitud.Estado


def requiere(permiso):
    """Exige haber ingresado y tener el permiso del rol; si no, 403."""
    def deco(vista):
        @wraps(vista)
        def envoltura(request, *a, **kw):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not roles.puede(request.user, permiso):
                raise PermissionDenied
            return vista(request, *a, **kw)
        return envoltura
    return deco


def _por_rut(q):
    """Ids de solicitudes con un integrante cuyo RUT contiene lo buscado (con o sin puntos/guion)."""
    plano = limpiar(q)
    if not plano:
        return Integrante.objects.none().values("solicitud")
    return (Integrante.objects.annotate(plano=Replace("rut", Value("-"), Value("")))
            .filter(plano__icontains=plano).values("solicitud"))


def _por_nombre(q):
    """Ids de solicitudes con un integrante cuyo nombre y apellidos contienen lo buscado."""
    return (Integrante.objects.annotate(completo=Concat("nombres", Value(" "), "apellidos"))
            .filter(completo__icontains=q).values("solicitud"))


def _correo(request, s, plantilla, asunto, usuario=None):
    """Envía un correo al postulante (y cónyuge) y lo deja en el historial. Devuelve si se envió."""
    para = s.destinatarios()
    if not para:
        return False
    texto = render_to_string(f"socios/correos/{plantilla}.txt", {
        "s": s, "enlace": request.build_absolute_uri(reverse("socios:seguimiento", args=[s.token])),
        "instrucciones_pago": settings.CDN_INSTRUCCIONES_PAGO,
    })
    try:
        send_mail(f"Club Deportivo Nacional · Solicitud N° {s.numero} · {asunto}", texto, None, para)
    except Exception:
        s.registrar(f"No se pudo enviar el correo: {asunto}", usuario, ", ".join(para))
        return False
    s.registrar(f"Correo enviado: {asunto}", usuario, ", ".join(para))
    return True


def _avisar_correo(request, enviado, texto):
    if enviado:
        messages.success(request, f"{texto} Se envió el correo al postulante.")
    else:
        messages.warning(request, f"{texto} No se pudo enviar el correo: revise el email del postulante y la configuración de correo.")


def inicio(request):
    return render(request, "socios/inicio.html")


# ---------- Postulante ----------

def _ruts_ocupados(ruts, excluir=None):
    """RUTs que ya están en otra solicitud en curso o en un socio activo."""
    qs = Integrante.objects.filter(rut__in=ruts).filter(
        Q(solicitud__estado__in=Solicitud.EN_CURSO) | Q(solicitud__socio__activo=True))
    if excluir:
        qs = qs.exclude(solicitud=excluir)
    return set(qs.values_list("rut", flat=True))


def _formulario(request, s=None):
    """Formulario de la solicitud: nueva (s=None) o corrección de una devuelta."""
    datos = request.POST if request.method == "POST" else None
    conyuge = s.conyuge if s else None
    sf = SolicitudForm(datos, instance=s)
    pf = PostulanteForm(datos, prefix="post", instance=s.postulante if s else None)
    cf = ConyugeForm(datos, prefix="cony", instance=conyuge)
    hf = HijosFormSet(datos, prefix="hijos", queryset=s.hijos if s else Integrante.objects.none())
    if s and request.method == "GET":
        sf.initial["declaracion"] = False  # se vuelve a aceptar al corregir

    if datos is None:
        return None, {"sf": sf, "pf": pf, "cf": cf, "hf": hf, "s": s}

    validos = all([sf.is_valid(), pf.is_valid(), cf.is_valid(), hf.is_valid()])
    hijos = borrar = []
    if validos:
        borrar = [f.instance for f in hf.deleted_forms if f.instance.pk]
        hijos = [f for f in hf.forms if f not in hf.deleted_forms and f.has_changed()]
        # Un mismo RUT no puede repetirse en el grupo ni estar en otra solicitud en curso.
        con_conyuge = cf.cleaned_data.get("incluir")
        forms_rut = [pf] + ([cf] if con_conyuge else []) + [f for f in hf.forms if f not in hf.deleted_forms and f.cleaned_data]
        vistos = {}
        for f in forms_rut:
            r = f.cleaned_data["rut"]
            if r in vistos:
                f.add_error("rut", "Este RUT ya está ingresado en otro integrante.")
            vistos[r] = f
        for r in _ruts_ocupados(list(vistos), excluir=s):
            vistos[r].add_error("rut", "Este RUT ya tiene una solicitud en curso o pertenece a un socio activo.")
        validos = not any(f.errors for f in forms_rut)

    if not validos:
        messages.error(request, "Revise los campos marcados en rojo.")
        return None, {"sf": sf, "pf": pf, "cf": cf, "hf": hf, "s": s}

    with transaction.atomic():
        s = sf.save()
        pf.instance.solicitud, pf.instance.parentesco = s, P.POSTULANTE
        pf.save()
        if cf.cleaned_data.get("incluir"):
            cf.instance.solicitud, cf.instance.parentesco = s, P.CONYUGE
            cf.save()
        elif conyuge:
            conyuge.delete()
        for i in borrar:
            i.delete()
        for f in hijos:
            f.instance.solicitud, f.instance.parentesco = s, P.HIJO
            f.instance.estado_civil = Integrante.EstadoCivil.SOLTERO
            f.save()
    return s, None


def nueva_solicitud(request):
    s, ctx = _formulario(request)
    if s is None:
        return render(request, "socios/solicitud_form.html", ctx)
    s.registrar("Solicitud recibida", detalle="Enviada por el postulante.")
    _correo(request, s, "recibida", "recibida")
    messages.success(request, f"Solicitud N° {s.numero} enviada. Ahora suba los documentos del grupo familiar.")
    return redirect("socios:seguimiento", token=s.token)


def corregir_solicitud(request, token):
    s = get_object_or_404(Solicitud, token=token)
    if s.estado != E.DEVUELTA:
        messages.error(request, "La solicitud solo se puede corregir cuando Secretaría la devuelve.")
        return redirect("socios:seguimiento", token=token)
    guardada, ctx = _formulario(request, s)
    if guardada is None:
        return render(request, "socios/solicitud_form.html", ctx)
    s.registrar("Datos corregidos por el postulante")
    messages.success(request, "Cambios guardados. Cuando tenga todo listo, presione «Reenviar a Secretaría».")
    return redirect("socios:seguimiento", token=token)


@require_POST
def reenviar(request, token):
    s = get_object_or_404(Solicitud, token=token)
    if s.estado == E.DEVUELTA:
        s.estado, s.estado_antes_devolucion = s.estado_antes_devolucion or E.RECIBIDA, ""
        s.save()
        s.registrar("Reenviada a Secretaría por el postulante")
        messages.success(request, "Solicitud reenviada. Secretaría revisará nuevamente sus datos y documentos.")
    return redirect("socios:seguimiento", token=token)


def _checklist(solicitud):
    filas = []
    for i in solicitud.integrantes.prefetch_related("documentos"):
        docs = {d.tipo: d for d in i.documentos.all()}
        filas.append({"integrante": i, "docs":
                      [(t, Documento.Tipo(t).label, docs.get(t), False) for t in i.documentos_requeridos()]
                      + [(t, Documento.Tipo(t).label, docs.get(t), True) for t in i.documentos_opcionales()]})
    return filas


def seguimiento(request, token):
    s = get_object_or_404(Solicitud, token=token)
    return render(request, "socios/seguimiento.html", {
        "s": s, "checklist": _checklist(s), "pendientes": len(s.documentos_pendientes()),
        "puede_subir": s.admite_documentos, "form": DocumentoForm(),
        "instrucciones_pago": settings.CDN_INSTRUCCIONES_PAGO,
    })


def _subir(request, s, volver):
    integrante = get_object_or_404(Integrante, pk=request.POST.get("integrante"), solicitud=s)
    tipo = request.POST.get("tipo")
    if tipo not in integrante.documentos_requeridos() + integrante.documentos_opcionales():
        raise Http404
    form = DocumentoForm(request.POST, request.FILES)
    if form.is_valid():
        guardar_documento(integrante, tipo, form.cleaned_data["archivo"])
        etiqueta = Documento.Tipo(tipo).label
        usuario = request.user if request.user.is_authenticated else None
        s.registrar(f"Documento subido: {etiqueta}", usuario, integrante.nombre)
        if s.documentacion_conforme:
            s.documentacion_conforme, s.documentacion_revisada_por = None, None
            s.save(update_fields=["documentacion_conforme", "documentacion_revisada_por"])
            s.registrar("Documentación vuelve a revisión (documento nuevo)", usuario)
        messages.success(request, f"{etiqueta} de {integrante.nombre} guardado.")
    else:
        messages.error(request, " ".join(form.errors["archivo"]))
    return redirect(volver)


@require_POST
def subir_documento(request, token):
    s = get_object_or_404(Solicitud, token=token)
    if not s.admite_documentos:
        messages.error(request, "En esta etapa ya no se pueden subir documentos.")
        return redirect("socios:seguimiento", token=token)
    return _subir(request, s, reverse("socios:seguimiento", args=[token]))


def _servir(doc):
    return FileResponse(doc.archivo.open("rb"), filename=doc.nombre_original)


def ver_documento(request, token, pk):
    return _servir(get_object_or_404(Documento, pk=pk, integrante__solicitud__token=token))


# ---------- Secretaría, Directorio y Tesorería ----------

def _roles_de(user):
    return {
        "secretaria": roles.puede(user, roles.REVISAR),
        "directorio": roles.puede(user, roles.RESOLVER),
        "tesoreria": roles.puede(user, roles.PAGO),
    }


@requiere(roles.VER)
def bandeja(request):
    estado = request.GET.get("estado", "en_curso")
    q = request.GET.get("q", "").strip()
    qs = Solicitud.objects.prefetch_related("integrantes")
    if estado == "en_curso":
        qs = qs.filter(estado__in=Solicitud.EN_CURSO)
    elif estado in E.values:
        qs = qs.filter(estado=estado)
    if q:
        qs = qs.filter(Q(pk__in=_por_nombre(q)) | Q(pk__in=_por_rut(q))).distinct()
    conteo = {v: Solicitud.objects.filter(estado=v).count() for v in E.values}
    pestanas = [("en_curso", "En curso", sum(conteo[v] for v in Solicitud.EN_CURSO))] + [(v, l, conteo[v]) for v, l in E.choices]
    return render(request, "socios/bandeja.html", {"solicitudes": qs, "estado": estado, "q": q, "pestanas": pestanas})


@requiere(roles.VER)
def detalle(request, pk):
    s = get_object_or_404(Solicitud, pk=pk)
    rol = _roles_de(request.user)
    return render(request, "socios/detalle.html", {
        "s": s, "rol": rol, "checklist": _checklist(s), "form": DocumentoForm(),
        "puede_subir": rol["secretaria"] and s.admite_documentos,
        "pendientes": len(s.documentos_pendientes()),
        "obs": ObservacionesForm(instance=s), "lectura": LecturaForm(), "devolucion": DevolucionForm(),
        "pago": PagoForm(initial={"fecha": s.fecha_pago_cuota} if s.fecha_pago_cuota else None),
        "rechazo": RechazoForm(), "impedimentos": s.impedimentos_inscripcion(),
        "instrucciones_pago": settings.CDN_INSTRUCCIONES_PAGO,
    })


@require_POST
@requiere(roles.REVISAR)
def secretaria_subir(request, pk):
    s = get_object_or_404(Solicitud, pk=pk)
    if not s.admite_documentos:
        messages.error(request, "En esta etapa ya no se pueden subir documentos.")
        return redirect("socios:detalle", pk=pk)
    return _subir(request, s, reverse("socios:detalle", args=[pk]))


@requiere(roles.VER)
def secretaria_documento(request, pk):
    return _servir(get_object_or_404(Documento, pk=pk))


# Qué rol puede ejecutar cada acción sobre una solicitud.
PERMISO_ACCION = {
    "observaciones": roles.REVISAR,
    "conforme": roles.REVISAR,
    "devolver": roles.REVISAR,
    "primera_lectura": roles.REVISAR,
    "segunda_lectura": roles.REVISAR,
    "inscribir": roles.REVISAR,
    "aceptar": roles.RESOLVER,
    "rechazar": roles.RESOLVER,
    "pago": roles.PAGO,
}


@require_POST
def accion(request, pk, nombre):
    if nombre not in PERMISO_ACCION:
        raise Http404
    return requiere(PERMISO_ACCION[nombre])(_accion)(request, pk, nombre)


def _accion(request, pk, nombre):
    s = get_object_or_404(Solicitud, pk=pk)
    volver = redirect("socios:detalle", pk=pk)
    u = request.user

    if nombre == "observaciones":
        f = ObservacionesForm(request.POST, instance=s)
        if f.is_valid():
            f.save()
            s.registrar("Observaciones actualizadas", u)
            messages.success(request, "Observaciones guardadas.")
        return volver

    if not s.en_curso:
        messages.error(request, "La solicitud ya fue resuelta.")
        return volver

    if nombre == "conforme":
        if not s.en_revision:
            messages.error(request, "La documentación se revisa antes de la resolución del Directorio.")
        elif s.documentos_pendientes():
            messages.error(request, "Aún faltan documentos: no se puede dar por conforme.")
        else:
            s.documentacion_conforme, s.documentacion_revisada_por = timezone.localdate(), u
            s.save(update_fields=["documentacion_conforme", "documentacion_revisada_por"])
            s.registrar("Documentación revisada y conforme", u)
            messages.success(request, "Documentación marcada como conforme.")
        return volver

    if nombre == "devolver":
        f = DevolucionForm(request.POST)
        if not s.en_revision:
            messages.error(request, "Solo se puede devolver una solicitud que está en revisión.")
        elif not f.is_valid():
            messages.error(request, "Indique qué debe corregir o completar el postulante.")
        else:
            s.estado_antes_devolucion, s.estado = s.estado, E.DEVUELTA
            s.observaciones_devolucion = f.cleaned_data["observaciones"]
            s.documentacion_conforme, s.documentacion_revisada_por = None, None
            s.save()
            s.registrar("Devuelta al postulante para corregir o completar", u, s.observaciones_devolucion)
            _avisar_correo(request, _correo(request, s, "devuelta", "debe corregir o completar", u),
                           "Solicitud devuelta al postulante.")
        return volver

    if nombre in ("primera_lectura", "segunda_lectura"):
        f = LecturaForm(request.POST)
        if not f.is_valid():
            messages.error(request, "Indique una fecha válida.")
            return volver
        fecha = f.cleaned_data["fecha"]
        if fecha < s.fecha or fecha > timezone.localdate():
            messages.error(request, "La fecha de lectura debe estar entre la recepción de la solicitud y hoy.")
            return volver
        if nombre == "primera_lectura" and s.estado == E.RECIBIDA:
            s.fecha_primera_lectura, s.estado = fecha, E.PRIMERA_LECTURA
        elif nombre == "segunda_lectura" and s.estado == E.PRIMERA_LECTURA:
            if fecha < s.fecha_primera_lectura:
                messages.error(request, "La 2ª lectura no puede ser anterior a la 1ª.")
                return volver
            s.fecha_segunda_lectura, s.estado = fecha, E.SEGUNDA_LECTURA
        else:
            messages.error(request, "Esa lectura no corresponde al estado actual.")
            return volver
        s.save()
        s.registrar(f"{s.get_estado_display()} ({fecha:%d-%m-%Y})", u)
        messages.success(request, s.get_estado_display() + ".")
        return volver

    if nombre == "aceptar":
        f = LecturaForm(request.POST)
        if s.estado != E.SEGUNDA_LECTURA:
            messages.error(request, "El Directorio acepta la solicitud después de la 2ª lectura.")
            return volver
        if not s.documentacion_conforme:
            messages.error(request, "Secretaría aún no confirma que la documentación está conforme.")
            return volver
        if not f.is_valid() or not (s.fecha_segunda_lectura <= f.cleaned_data["fecha"] <= timezone.localdate()):
            messages.error(request, "La fecha de aceptación debe estar entre la 2ª lectura y hoy.")
            return volver
        s.estado, s.fecha_aceptacion = E.ACEPTADA, f.cleaned_data["fecha"]
        s.save()
        s.registrar(f"Aceptada por el Directorio ({s.fecha_aceptacion:%d-%m-%Y})", u)
        _avisar_correo(request, _correo(request, s, "aceptada", "aceptada", u), "Solicitud aceptada.")
        return volver

    if nombre == "rechazar":
        if s.estado == E.ACEPTADA:
            messages.error(request, "La solicitud ya fue aceptada por el Directorio.")
            return volver
        f = RechazoForm(request.POST)
        if f.is_valid():
            s.estado, s.motivo_rechazo = E.RECHAZADA, f.cleaned_data["motivo"]
            s.save()
            s.registrar("Solicitud rechazada", u, s.motivo_rechazo)
            _avisar_correo(request, _correo(request, s, "rechazada", "resultado de la postulación", u), "Solicitud rechazada.")
        else:
            messages.error(request, "Indique el motivo del rechazo.")
        return volver

    if nombre == "pago":
        if s.estado != E.ACEPTADA:
            messages.error(request, "El pago se registra después de que el Directorio acepta la solicitud.")
            return volver
        f = PagoForm(request.POST)
        if f.is_valid():
            s.fecha_pago_cuota = f.cleaned_data["fecha"]
            s.save(update_fields=["fecha_pago_cuota"])
            s.registrar(f"Pago cuota de incorporación ({s.fecha_pago_cuota:%d-%m-%Y})", u)
            messages.success(request, "Pago registrado.")
        return volver

    if nombre == "inscribir":
        faltas = s.impedimentos_inscripcion()
        if faltas:
            messages.error(request, "No se puede inscribir: " + " ".join(faltas))
            return volver
        with transaction.atomic():
            s = Solicitud.objects.select_for_update().get(pk=pk)
            ultimo = Socio.objects.select_for_update().aggregate(m=Max("numero"))["m"] or 0
            hoy = timezone.localdate()
            s.estado, s.fecha_inscripcion, s.visto_bueno = E.INSCRITA, hoy, u
            s.save()
            socio = Socio.objects.create(numero=ultimo + 1, solicitud=s, fecha_ingreso=hoy)
            s.registrar(f"Inscrito oficialmente como socio N° {socio.numero}", u)
        messages.success(request, f"Inscrito oficialmente. Socio N° {socio.numero}.")
        return volver

    raise Http404


@requiere(roles.VER)
def registro_socios(request):
    q = request.GET.get("q", "").strip()
    qs = Socio.objects.select_related("solicitud").prefetch_related("solicitud__integrantes", "solicitud__ramas")
    if q:
        filtro = Q(solicitud__in=_por_nombre(q)) | Q(solicitud__in=_por_rut(q))
        if q.isdigit():
            filtro |= Q(numero=int(q))
        qs = qs.filter(filtro).distinct()
    return render(request, "socios/registro.html", {"socios": qs, "q": q})
