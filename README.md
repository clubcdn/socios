# Registro de socios · Club Deportivo Nacional (Django + PostgreSQL)

Aplicación para el proceso de **incorporación de socios** del CDN, basada en la *Solicitud de incorporación* en papel.

## El proceso

1. **El postulante envía la solicitud** (`/solicitud/nueva/`) con sus datos, los de su cónyuge y los de sus hijos solteros, domicilio, ramas deportivas, dos socios patrocinantes y la declaración.
2. **Sube los documentos** desde su enlace personal de seguimiento (se le envía por correo). Lo que se exige a cada integrante se calcula solo:
   - foto tamaño carné y certificado de nacimiento: todos;
   - certificado de antecedentes: mayores de 18 años;
   - certificado de matrícula: opcional, para hijos estudiantes universitarios.
3. **El Directorio lee la solicitud** en dos sesiones. Secretaría (`/secretaria/`, requiere usuario *staff*) registra la **1ª y 2ª lectura** y las observaciones de los patrocinantes y las suyas.
4. **El Directorio comunica el resultado por correo** (al postulante y, si lo indicó, a su cónyuge):
   - **Aceptar** (después de la 2ª lectura): envía el correo de aceptación con las instrucciones de pago (`CDN_INSTRUCCIONES_PAGO`).
   - **Rechazar** (antes de aceptar): envía el correo con el motivo indicado.
   Si el correo no se puede enviar, el resultado igual se registra y queda el aviso en pantalla y en el historial.
5. Una vez aceptada, Secretaría registra la **fecha de pago de la cuota de incorporación** e **inscribe oficialmente** (exige también todos los documentos). Se asigna el **N° de socio** correlativo y queda el V°B° del usuario que inscribe.

Cada paso queda en el **historial** de la solicitud. El **registro de socios** (`/secretaria/socios/`) lista los socios con su grupo familiar y ramas.

### Validaciones

- RUT con dígito verificador (módulo 11) en el servidor y mientras se escribe.
- Un RUT no puede repetirse dentro del grupo familiar ni estar en otra solicitud en curso o en un socio activo.
- Postulante mayor de edad; fechas de nacimiento no futuras.
- Al menos una rama deportiva, dos patrocinantes y aceptar la declaración.
- Las lecturas deben estar entre la recepción de la solicitud y hoy; la 2ª no puede ser anterior a la 1ª, y la aceptación no puede ser anterior a la 2ª.
- Documentos: PDF, JPG o PNG de hasta 5 MB. **No se publican**: solo los ve Secretaría o quien tenga el enlace de esa solicitud.

## Puesta en marcha

```bash
python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d               # PostgreSQL 16 (o use uno propio, ver .env.example)
python manage.py migrate
python manage.py createsuperuser   # usuario de Secretaría
python manage.py runserver
```

- Postulación: http://127.0.0.1:8000/
- Secretaría: http://127.0.0.1:8000/secretaria/ (entrar con el usuario creado)
- Administración (ramas deportivas, usuarios): http://127.0.0.1:8000/admin/

Para que otra persona de Secretaría pueda entrar, créele un usuario en `/admin/` y marque **Es staff**.

Las **ramas deportivas** se cargan con una lista inicial de ejemplo; ajústelas en `/admin/` → Ramas deportivas.

Los textos de los correos están en `socios/templates/socios/correos/`. En desarrollo los correos se muestran en la consola. Para enviarlos de verdad, configure `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` y las variables `EMAIL_*` (ver `.env.example`).

## Pruebas

```bash
python manage.py test
```

## Estructura

```
config/       configuración (settings lee variables de entorno)
socios/       registro de socios: modelos, formularios, vistas, plantillas, pruebas
clientes/     pantalla de ingreso de clientes (primera versión) y utilidades de RUT (clientes/rut.py)
```

## Producción

Definir `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_MEDIA_ROOT` (carpeta persistente para los documentos) y el correo SMTP; ejecutar `python manage.py collectstatic` y servir con un servidor WSGI (por ejemplo gunicorn) detrás de HTTPS.
