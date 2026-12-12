from django.test import TestCase
from django.urls import reverse

from .models import Cliente
from .rut import digito_verificador, formatear, normalizar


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


class ClienteViewsTests(TestCase):
    url = reverse("clientes:lista")
    datos = {"rut": "12.345.678-5", "nombre": "Juan Pérez", "direccion": "Av. Siempre Viva 742", "ciudad": "Talca"}

    def test_crea_cliente_con_rut_normalizado(self):
        r = self.client.post(self.url, self.datos)
        self.assertRedirects(r, self.url)
        c = Cliente.objects.get()
        self.assertEqual(c.rut, "12345678-5")
        self.assertEqual(c.rut_formateado, "12.345.678-5")

    def test_rechaza_dv_incorrecto(self):
        r = self.client.post(self.url, {**self.datos, "rut": "12.345.678-9"})
        self.assertContains(r, "Dígito verificador incorrecto.")
        self.assertFalse(Cliente.objects.exists())

    def test_rechaza_rut_duplicado_con_otro_formato(self):
        self.client.post(self.url, self.datos)
        r = self.client.post(self.url, {**self.datos, "rut": "123456785"})
        self.assertContains(r, "Ya existe un cliente con este RUT.")
        self.assertEqual(Cliente.objects.count(), 1)

    def test_campos_obligatorios(self):
        r = self.client.post(self.url, {"rut": "", "nombre": "", "direccion": "", "ciudad": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["form"].errors), 4)

    def test_editar_mantiene_su_propio_rut(self):
        c = Cliente.objects.create(rut="12345678-5", nombre="Juan", direccion="Calle 123", ciudad="Talca")
        r = self.client.post(reverse("clientes:editar", args=[c.pk]), {**self.datos, "ciudad": "Curicó"})
        self.assertRedirects(r, self.url)
        c.refresh_from_db()
        self.assertEqual(c.ciudad, "Curicó")

    def test_eliminar_solo_por_post(self):
        c = Cliente.objects.create(rut="12345678-5", nombre="Juan", direccion="Calle 123", ciudad="Talca")
        url = reverse("clientes:eliminar", args=[c.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertFalse(Cliente.objects.exists())

    def test_busqueda_por_rut_y_nombre(self):
        Cliente.objects.create(rut="12345678-5", nombre="Juan Pérez", direccion="Calle 123", ciudad="Talca")
        Cliente.objects.create(rut="11111111-1", nombre="Ana Soto", direccion="Calle 456", ciudad="Arica")
        self.assertEqual(list(self.client.get(self.url, {"q": "12.345.678-5"}).context["clientes"].values_list("nombre", flat=True)), ["Juan Pérez"])
        self.assertEqual(list(self.client.get(self.url, {"q": "soto"}).context["clientes"].values_list("nombre", flat=True)), ["Ana Soto"])
