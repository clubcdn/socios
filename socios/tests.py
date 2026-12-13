import shutil
import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from clientes.rut import digito_verificador

from .models import Documento, RamaDeportiva, Socio, Solicitud

MEDIA = tempfile.mkdtemp()


def rut(n):
    return f"{n}-{digito_verificador(str(n))}"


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


@override_settings(MEDIA_ROOT=MEDIA)
class SecretariaTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("secretaria", password="x", is_staff=True)
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        self.s = Solicitud.objects.get()
        self.client.force_login(self.user)

    def accion(self, nombre, **datos):
        return self.client.post(reverse("socios:accion", args=[self.s.pk, nombre]), datos, follow=True)

    def subir_todo(self):
        for i, tipo in self.s.documentos_pendientes():
            Documento.objects.create(integrante=i, tipo=tipo, nombre_original="a.pdf",
                                     archivo=SimpleUploadedFile("a.pdf", b"%PDF"))

    def test_bandeja_requiere_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("socios:bandeja")).status_code, 302)
        self.client.force_login(self.user)
        r = self.client.get(reverse("socios:bandeja"), {"q": "15.000.001"})
        self.assertContains(r, "Pedro Pablo Rojas Soto")

    def test_flujo_completo_hasta_inscripcion(self):
        r = self.accion("inscribir")
        self.assertContains(r, "No se puede inscribir")
        self.accion("primera_lectura", fecha="2000-01-01")  # anterior a la recepción: rechazada
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "recibida")
        self.s.fecha = date(2026, 1, 2)
        self.s.save()
        self.accion("primera_lectura", fecha="2026-01-05")
        self.accion("segunda_lectura", fecha="2026-01-04")  # anterior a la 1ª: rechazada
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "primera_lectura")
        self.accion("segunda_lectura", fecha="2026-01-19")
        r = self.accion("pago", fecha="2026-01-20")  # antes de la aceptación: no corresponde
        self.assertContains(r, "después de que el Directorio acepta")
        mail.outbox.clear()
        self.accion("aceptar", fecha="2026-01-18")  # anterior a la 2ª lectura: rechazada
        self.assertEqual(len(mail.outbox), 0)
        r = self.accion("aceptar", fecha="2026-01-20")
        self.assertContains(r, "Se envió el correo al postulante.")
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ["pedro@example.com", "ana@example.com"])
        self.assertIn("aceptó su solicitud", correo.body)
        self.assertIn(str(self.s.token), correo.body)
        self.accion("pago", fecha="2026-01-21")
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "aceptada")
        self.assertEqual(self.s.impedimentos_inscripcion(), ["Faltan 11 documento(s) del grupo familiar."])
        self.subir_todo()
        r = self.accion("inscribir")
        self.assertContains(r, "Socio N° 1")
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "inscrita")
        self.assertEqual(self.s.visto_bueno, self.user)
        self.assertEqual(Socio.objects.get().numero, 1)
        # Historial: recibida + correo, 1ª y 2ª lectura, aceptada + correo, pago e inscripción.
        self.assertEqual(self.s.eventos.count(), 8)
        r = self.client.get(reverse("socios:registro"), {"q": "rojas"})
        self.assertContains(r, "Ana María Pérez Díaz")

    def test_rechazo_envia_correo_y_libera_los_rut(self):
        mail.outbox.clear()
        r = self.accion("rechazar", motivo="Antecedentes incompletos")
        self.assertContains(r, "Se envió el correo al postulante.")
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "rechazada")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("no aceptó su solicitud", mail.outbox[0].body)
        self.assertIn("Motivo: Antecedentes incompletos", mail.outbox[0].body)
        self.client.logout()
        self.client.post(reverse("socios:nueva"), datos_solicitud())
        self.assertEqual(Solicitud.objects.count(), 2)

    def test_numeros_de_socio_correlativos(self):
        self.s.fecha = date(2026, 1, 2)
        self.s.save()
        self.accion("primera_lectura", fecha="2026-01-05")
        self.accion("segunda_lectura", fecha="2026-01-19")
        self.accion("aceptar", fecha="2026-01-20")
        self.accion("pago", fecha="2026-01-21")
        self.subir_todo()
        Socio.objects.create(numero=41, solicitud=Solicitud.objects.create(
            domicilio="x", comuna="x", ciudad="x", patrocinante1="a", patrocinante2="b", declaracion=True,
            estado="inscrita"), fecha_ingreso=date(2020, 1, 1))
        self.accion("inscribir")
        self.assertEqual(Socio.objects.get(solicitud=self.s).numero, 42)

    def test_no_se_rechaza_una_solicitud_aceptada(self):
        self.s.fecha = date(2026, 1, 2)
        self.s.save()
        self.accion("primera_lectura", fecha="2026-01-05")
        self.accion("segunda_lectura", fecha="2026-01-19")
        self.accion("aceptar", fecha="2026-01-20")
        r = self.accion("rechazar", motivo="x")
        self.assertContains(r, "ya fue aceptada")
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "aceptada")

    @override_settings(EMAIL_BACKEND="no.existe.Backend")
    def test_si_falla_el_correo_igual_se_registra_el_resultado(self):
        r = self.accion("rechazar", motivo="Sin patrocinio válido")
        self.assertContains(r, "No se pudo enviar el correo")
        self.s.refresh_from_db()
        self.assertEqual(self.s.estado, "rechazada")
        self.assertTrue(self.s.eventos.filter(accion__startswith="No se pudo enviar").exists())
