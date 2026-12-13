import shutil
import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .rut import digito_verificador, formatear, normalizar

from . import roles
from .models import Documento, RamaDeportiva, Socio, Solicitud

MEDIA = tempfile.mkdtemp()


def rut(n):
    return f"{n}-{digito_verificador(str(n))}"


class RutTests(TestCase):
    def test_digito_verificador(self):
        self.assertEqual(digito_verificador("12345678"), "5")
        self.assertEqual(digito_verificador("11111111"), "1")
        self.assertEqual(digito_verificador("76543210"), "3")
        self.assertEqual(digito_verificador("10000013"), "K")

    def test_normalizar_y_formatear(self):
        self.assertEqual(normalizar("12.345.678-5"), "12345678-5")
        self.assertEqual(normalizar("10.000.013-k"), "10000013-K")
        self.assertEqual(formatear("12345678-5"), "12.345.678-5")
        self.assertEqual(formatear("7654321-6"), "7.654.321-6")


def datos_solicitud(**extra):
    """Formulario completo con datos ficticios: postulante, cónyuge y dos hijos."""
    rama = RamaDeportiva.objects.get(nombre="Tenis")
    d = {
        "tipo": "primera", "domicilio": "Pasaje Los Aromos 123", "comuna": "Ñuñoa", "ciudad": "Santiago",
        "ramas": [rama.pk], "patrocinante1": "Socio Uno", "patrocinante2": "Socio Dos", "declaracion": "on",
        "post-nombres": "Pedro Pablo", "post-apellidos": "Rojas Soto", "post-rut": rut(15000001), "post-fecha_nacimiento": "1980-05-10",
        "post-nacionalidad": "Chilena", "post-estado_civil": "casado", "post-profesion": "Contador",
        "post-celular": "+56 9 5555 0001", "post-email": "pedro@example.com", "post-deportes": "Tenis",
        "cony-incluir": "on", "cony-nombres": "Ana María", "cony-apellidos": "Pérez Díaz", "cony-rut": rut(15000002),
        "cony-fecha_nacimiento": "1982-08-20", "cony-nacionalidad": "Chilena", "cony-estado_civil": "casado",
        "cony-profesion": "Profesora", "cony-email": "ana@example.com",
        "hijos-TOTAL_FORMS": "3", "hijos-INITIAL_FORMS": "0", "hijos-MIN_NUM_FORMS": "0", "hijos-MAX_NUM_FORMS": "12",
        "hijos-0-nombres": "Tomás", "hijos-0-apellidos": "Rojas Pérez", "hijos-0-rut": rut(22000001), "hijos-0-fecha_nacimiento": "2004-03-01",
        "hijos-0-profesion": "Estudiante",
        "hijos-1-nombres": "Laura", "hijos-1-apellidos": "Rojas Pérez", "hijos-1-rut": rut(24000001), "hijos-1-fecha_nacimiento": "2012-11-15",
        "hijos-1-profesion": "Estudiante básica",
    }
    d.update(extra)
    return d


@override_settings(MEDIA_ROOT=MEDIA)
class PostulacionTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def test_envio_completo_crea_grupo_familiar(self):
        r = self.client.post(reverse("socios:nueva"), datos_solicitud())
        s = Solicitud.objects.get()
        self.assertRedirects(r, reverse("socios:seguimiento", args=[s.token]))
        self.assertEqual(s.integrantes.count(), 4)
        self.assertEqual(s.postulante.rut, rut(15000001))
        self.assertEqual(s.conyuge.nombre, "Ana María Pérez Díaz")
        self.assertEqual([h.estado_civil for h in s.hijos], ["soltero", "soltero"])
        self.assertEqual(s.estado, Solicitud.Estado.RECIBIDA)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(str(s.token), mail.outbox[0].body)

    def test_sin_conyuge_ni_hijos(self):
        d = datos_solicitud(**{"hijos-TOTAL_FORMS": "1"})
        d = {k: v for k, v in d.items() if not k.startswith(("cony-", "hijos-0", "hijos-1"))}
        self.client.post(reverse("socios:nueva"), d)
        self.assertEqual(Solicitud.objects.get().integrantes.count(), 1)

    def test_errores_de_validacion(self):
        d = datos_solicitud(**{"post-rut": "15.000.001-0", "ramas": [], "declaracion": "",
                               "hijos-1-rut": rut(15000002)})
        r = self.client.post(reverse("socios:nueva"), d)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Solicitud.objects.exists())
        self.assertContains(r, "Dígito verificador incorrecto.")
        self.assertContains(r, "Debe inscribirse en al menos una rama deportiva.")
        self.assertContains(r, "Debe aceptar la declaración")

    def test_rut_repetido_dentro_del_grupo(self):
        r = self.client.post(reverse("socios:nueva"), datos_solicitud(**{"hijos-1-rut": rut(15000002)}))
        self.assertContains(r, "Este RUT ya está ingresado en otro integrante.")
        self.assertFalse(Solicitud.objects.exists())

    def test_rut_con_solicitud_en_curso(self):
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        r = self.client.post(reverse("socios:nueva"), datos_solicitud())
        self.assertContains(r, "ya tiene una solicitud en curso")
        self.assertEqual(Solicitud.objects.count(), 1)

    def test_postulante_menor_de_edad(self):
        r = self.client.post(reverse("socios:nueva"), datos_solicitud(**{"post-fecha_nacimiento": "2015-01-01"}))
        self.assertContains(r, "El postulante debe ser mayor de edad.")

    def test_documentos_requeridos_segun_edad_y_estudios(self):
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        s = Solicitud.objects.get()
        tipos = {i.nombre: i.documentos_requeridos() for i in s.integrantes.all()}
        self.assertEqual(tipos["Pedro Pablo Rojas Soto"], ["foto", "nacimiento", "antecedentes"])
        self.assertEqual(tipos["Tomás Rojas Pérez"], ["foto", "nacimiento", "antecedentes"])
        self.assertEqual(tipos["Laura Rojas Pérez"], ["foto", "nacimiento"])
        self.assertEqual(len(s.documentos_pendientes()), 3 + 3 + 3 + 2)
        # La matrícula es opcional y solo se ofrece para los hijos.
        self.assertEqual(s.hijos.first().documentos_opcionales(), ["matricula"])
        self.assertEqual(s.postulante.documentos_opcionales(), [])

    def test_nombre_y_apellidos_separados(self):
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        p = Solicitud.objects.get().postulante
        self.assertEqual((p.nombres, p.apellidos, p.nombre), ("Pedro Pablo", "Rojas Soto", "Pedro Pablo Rojas Soto"))
        r = self.client.post(reverse("socios:nueva"), datos_solicitud(**{"post-apellidos": ""}))
        self.assertEqual(r.status_code, 200)
        self.assertIn("apellidos", r.context["pf"].errors)

    def test_subir_documento_con_enlace_y_validar_formato(self):
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        s = Solicitud.objects.get()
        i = s.postulante
        url = reverse("socios:subir", args=[s.token])
        self.client.post(url, {"integrante": i.pk, "tipo": "foto", "archivo": SimpleUploadedFile("foto.png", b"x", "image/png")})
        self.assertTrue(Documento.objects.filter(integrante=i, tipo="foto").exists())
        r = self.client.post(url, {"integrante": i.pk, "tipo": "nacimiento", "archivo": SimpleUploadedFile("x.exe", b"x")}, follow=True)
        self.assertContains(r, "Formato no permitido")
        # El documento solo se entrega con el enlace de esa solicitud.
        doc = Documento.objects.get()
        self.assertEqual(self.client.get(reverse("socios:documento", args=[s.token, doc.pk])).status_code, 200)
        otro = "00000000-0000-0000-0000-000000000000"
        self.assertEqual(self.client.get(reverse("socios:documento", args=[otro, doc.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("socios:secretaria_documento", args=[doc.pk])).status_code, 302)


def usuario(nombre, *roles_):
    u = get_user_model().objects.create_user(nombre, password="x")
    u.groups.set(Group.objects.filter(name__in=roles_))
    return u


@override_settings(MEDIA_ROOT=MEDIA)
class RolesTests(TestCase):
    """Trámite interno: Secretaría revisa y devuelve, Directorio resuelve, Tesorería registra el pago."""

    def setUp(self):
        self.secretaria = usuario("secretaria", roles.SECRETARIA)
        self.directorio = usuario("directorio", roles.DIRECTORIO)
        self.tesoreria = usuario("tesoreria", roles.TESORERIA)
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        self.s = Solicitud.objects.get()
        self.s.fecha = date(2026, 1, 2)
        self.s.save()

    def como(self, u):
        self.client.force_login(u)

    def accion(self, nombre, **datos):
        return self.client.post(reverse("socios:accion", args=[self.s.pk, nombre]), datos, follow=True)

    def subir_todo(self):
        for i, tipo in self.s.documentos_pendientes():
            Documento.objects.create(integrante=i, tipo=tipo, nombre_original="a.pdf",
                                     archivo=SimpleUploadedFile("a.pdf", b"%PDF"))

    def hasta_segunda_lectura(self, conforme=True):
        self.como(self.secretaria)
        if conforme:
            self.subir_todo()
            self.accion("conforme")
        self.accion("primera_lectura", fecha="2026-01-05")
        self.accion("segunda_lectura", fecha="2026-01-19")

    def estado(self):
        self.s.refresh_from_db()
        return self.s.estado

    # --- Roles y permisos ---

    def test_roles_creados_con_sus_permisos(self):
        permisos = {g.name: sorted(g.permissions.values_list("codename", flat=True)) for g in Group.objects.all()}
        self.assertEqual(permisos[roles.SECRETARIA], ["revisar_solicitudes", "ver_solicitudes"])
        self.assertEqual(permisos[roles.DIRECTORIO], ["resolver_solicitudes", "ver_solicitudes"])
        self.assertEqual(permisos[roles.TESORERIA], ["registrar_pago", "ver_solicitudes"])

    def test_todos_los_roles_ven_las_solicitudes(self):
        self.assertRedirects(self.client.get(reverse("socios:bandeja")), reverse("socios:ingresar") + "?next=/secretaria/")
        for u in (self.secretaria, self.directorio, self.tesoreria):
            self.como(u)
            self.assertContains(self.client.get(reverse("socios:bandeja"), {"q": "15.000.001"}), "Pedro Pablo Rojas Soto")
            self.assertEqual(self.client.get(reverse("socios:detalle", args=[self.s.pk])).status_code, 200)
            self.assertEqual(self.client.get(reverse("socios:registro")).status_code, 200)
        self.como(usuario("sin_rol"))
        self.assertEqual(self.client.get(reverse("socios:bandeja")).status_code, 403)

    def test_cada_rol_solo_hace_lo_suyo(self):
        prohibidas = {
            self.directorio: ["conforme", "devolver", "primera_lectura", "observaciones", "inscribir", "pago"],
            self.tesoreria: ["conforme", "devolver", "primera_lectura", "aceptar", "rechazar", "inscribir"],
            self.secretaria: ["aceptar", "rechazar", "pago"],
        }
        for u, acciones in prohibidas.items():
            self.como(u)
            for a in acciones:
                r = self.client.post(reverse("socios:accion", args=[self.s.pk, a]), {"fecha": "2026-01-05", "motivo": "x", "observaciones": "x"})
                self.assertEqual(r.status_code, 403, f"{u.username} no debería poder {a}")
        self.assertEqual(self.estado(), "recibida")
        # El Directorio consulta, pero no ve los botones de Secretaría.
        self.como(self.directorio)
        r = self.client.get(reverse("socios:detalle", args=[self.s.pk]))
        self.assertNotContains(r, "Registrar 1ª lectura")
        self.assertNotContains(r, "Devolver al postulante")
        self.assertContains(r, "Rechazar solicitud")

    # --- Secretaría ---

    def test_conforme_exige_todos_los_documentos(self):
        self.como(self.secretaria)
        r = self.accion("conforme")
        self.assertContains(r, "Aún faltan documentos")
        self.subir_todo()
        self.accion("conforme")
        self.s.refresh_from_db()
        self.assertEqual(self.s.documentacion_revisada_por, self.secretaria)
        self.assertEqual(self.s.situacion_documentos, "Conforme")
        # Ya conforme, el postulante no puede subir más documentos.
        r = self.client.post(reverse("socios:subir", args=[self.s.token]), {
            "integrante": self.s.postulante.pk, "tipo": "foto", "archivo": SimpleUploadedFile("f.png", b"x")}, follow=True)
        self.assertContains(r, "ya no se pueden subir documentos")

    def test_devolver_corregir_y_reenviar(self):
        self.como(self.secretaria)
        self.accion("primera_lectura", fecha="2026-01-05")
        mail.outbox.clear()
        r = self.accion("devolver", observaciones="Falta el certificado de antecedentes del cónyuge.\nCorrija el celular.")
        self.assertContains(r, "Se envió el correo al postulante.")
        self.assertEqual(self.estado(), "devuelta")
        self.assertIn("Falta el certificado de antecedentes del cónyuge.", mail.outbox[0].body)
        self.assertIn(f"/solicitud/{self.s.token}/", mail.outbox[0].body)
        # Mientras está devuelta, Secretaría no registra lecturas.
        self.assertContains(self.accion("segunda_lectura", fecha="2026-01-19"), "no corresponde")

        # El postulante corrige: cambia el celular, quita a un hijo y agrega otro.
        self.client.logout()
        url = reverse("socios:corregir", args=[self.s.token])
        self.assertContains(self.client.get(url), "Falta el certificado de antecedentes del cónyuge.")
        tomas, laura = self.s.hijos.order_by("id")
        d = datos_solicitud(**{
            "post-celular": "+56 9 5555 9999",
            "hijos-TOTAL_FORMS": "3", "hijos-INITIAL_FORMS": "2",
            "hijos-0-id": tomas.pk, "hijos-1-id": laura.pk, "hijos-1-DELETE": "on",
            "hijos-2-nombres": "Diego", "hijos-2-apellidos": "Rojas Pérez", "hijos-2-rut": rut(23000001),
            "hijos-2-fecha_nacimiento": "2008-06-30",
        })
        r = self.client.post(url, d, follow=True)
        self.assertContains(r, "Cambios guardados")
        self.assertEqual(self.s.postulante.celular, "+56 9 5555 9999")
        self.assertEqual(sorted(self.s.hijos.values_list("nombres", flat=True)), ["Diego", "Tomás"])
        self.assertEqual(self.s.integrantes.count(), 4)
        # Reenvía: vuelve a la etapa en que estaba.
        self.client.post(reverse("socios:reenviar", args=[self.s.token]))
        self.assertEqual(self.estado(), "primera_lectura")
        self.assertTrue(self.s.eventos.filter(accion="Reenviada a Secretaría por el postulante").exists())
        # Ya no se puede corregir.
        self.assertRedirects(self.client.get(url), reverse("socios:seguimiento", args=[self.s.token]))

    # --- Directorio ---

    def test_directorio_solo_acepta_con_documentacion_conforme(self):
        self.hasta_segunda_lectura(conforme=False)
        self.como(self.directorio)
        r = self.accion("aceptar", fecha="2026-01-20")
        self.assertContains(r, "aún no confirma que la documentación está conforme")
        self.assertEqual(self.estado(), "segunda_lectura")

    def test_flujo_completo_con_los_tres_roles(self):
        self.hasta_segunda_lectura()
        self.como(self.directorio)
        mail.outbox.clear()
        self.accion("aceptar", fecha="2026-01-18")  # anterior a la 2ª lectura
        self.assertEqual(self.estado(), "segunda_lectura")
        r = self.accion("aceptar", fecha="2026-01-20")
        self.assertContains(r, "Se envió el correo al postulante.")
        self.assertEqual(mail.outbox[0].to, ["pedro@example.com", "ana@example.com"])
        self.assertIn("aceptó su solicitud", mail.outbox[0].body)
        self.assertContains(self.accion("rechazar", motivo="x"), "ya fue aceptada")

        self.como(self.secretaria)
        self.assertContains(self.accion("inscribir"), "No se puede inscribir")
        self.como(self.tesoreria)
        self.assertContains(self.accion("pago", fecha="2026-01-21"), "Pago registrado.")
        self.como(self.secretaria)
        r = self.accion("inscribir")
        self.assertContains(r, "Socio N° 1")
        self.s.refresh_from_db()
        self.assertEqual((self.s.estado, self.s.visto_bueno), ("inscrita", self.secretaria))
        self.assertContains(self.client.get(reverse("socios:registro"), {"q": "rojas"}), "Ana María Pérez Díaz")

    def test_rechazo_envia_correo_y_libera_los_rut(self):
        self.como(self.directorio)
        mail.outbox.clear()
        r = self.accion("rechazar", motivo="Antecedentes incompletos")
        self.assertContains(r, "Se envió el correo al postulante.")
        self.assertEqual(self.estado(), "rechazada")
        self.assertIn("Motivo: Antecedentes incompletos", mail.outbox[0].body)
        self.client.logout()
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        self.assertEqual(Solicitud.objects.count(), 2)

    @override_settings(EMAIL_BACKEND="no.existe.Backend")
    def test_si_falla_el_correo_igual_se_registra_el_resultado(self):
        self.como(self.directorio)
        r = self.accion("rechazar", motivo="Sin patrocinio válido")
        self.assertContains(r, "No se pudo enviar el correo")
        self.assertEqual(self.estado(), "rechazada")

    # --- Tesorería ---

    def test_pago_solo_despues_de_aceptar(self):
        self.como(self.tesoreria)
        self.assertContains(self.accion("pago", fecha="2026-01-21"), "después de que el Directorio acepta")

    def test_numeros_de_socio_correlativos(self):
        self.hasta_segunda_lectura()
        self.como(self.directorio)
        self.accion("aceptar", fecha="2026-01-20")
        self.como(self.tesoreria)
        self.accion("pago", fecha="2026-01-21")
        Socio.objects.create(numero=41, solicitud=Solicitud.objects.create(
            domicilio="x", comuna="x", ciudad="x", patrocinante1="a", patrocinante2="b", declaracion=True,
            estado="inscrita"), fecha_ingreso=date(2020, 1, 1))
        self.como(self.secretaria)
        self.accion("inscribir")
        self.assertEqual(Socio.objects.get(solicitud=self.s).numero, 42)
