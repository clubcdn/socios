# Registro de socios · Club Deportivo Nacional (Django + PostgreSQL)

Aplicación para el proceso de **incorporación de socios** del CDN, basada en la *Solicitud de incorporación* en papel.

## Roles

| Rol | Cómo entra | Qué hace |
|---|---|---|
| **Postulante** | Sin usuario: con el enlace personal que recibe por correo | Envía la solicitud, sube documentos y, si se la devuelven, corrige y reenvía. |
| **Secretaría** | Usuario y contraseña en `/ingresar/` | Ve todas las solicitudes. Revisa la documentación y la marca **conforme**, o **devuelve** la solicitud al postulante para que corrija o complete. Registra la 1ª y 2ª lectura, las observaciones y la **inscripción oficial** (V°B°). |
| **Directorio** | Usuario y contraseña | Ve todas las solicitudes en modo consulta. **Acepta o rechaza**. |
| **Tesorería** | Usuario y contraseña | Ve todas las solicitudes en modo consulta. **Registra el pago** de la cuota de incorporación. |
| **Administrador** | Superusuario (`createsuperuser`), también en `/admin/` | Puede todo; crea usuarios y les asigna roles, y edita las ramas deportivas. |

Los roles se crean solos con `python manage.py migrate`. Para dar acceso a una persona: `/admin/` → **Usuarios** → **Añadir usuario**, y en **Grupos** elegir uno o más roles (Secretaría, Directorio, Tesorería). No hace falta marcar "Es staff": esa casilla solo da acceso a `/admin/`.

## El proceso

1. **El postulante envía la solicitud** (`/solicitud/nueva/`) con sus datos, los de su cónyuge y los de sus hijos solteros, domicilio, ramas deportivas, dos socios patrocinantes y la declaración.
2. **Sube los documentos** desde su enlace personal de seguimiento (se le envía por correo):
   - foto tamaño carné y certificado de nacimiento: todos;
   - certificado de antecedentes: mayores de 18 años;
   - certificado de matrícula: opcional, para hijos estudiantes universitarios.
3. **Secretaría revisa la documentación.** Si falta o hay que corregir algo, **devuelve** la solicitud indicando qué; el postulante recibe un correo, corrige datos o documentos desde su enlace y la **reenvía** (vuelve a la etapa en que estaba). Cuando está todo, la marca **conforme**; desde ahí el postulante ya no cambia documentos.
4. **El Directorio lee la solicitud** en dos sesiones; Secretaría registra la **1ª y 2ª lectura**.
5. **El Directorio acepta** (después de la 2ª lectura y con la documentación conforme) **o rechaza** (en cualquier momento antes de aceptar). En ambos casos se envía un correo al postulante y, si lo indicó, a su cónyuge: la aceptación con las instrucciones de pago (`CDN_INSTRUCCIONES_PAGO`), el rechazo con el motivo. Si el correo no se puede enviar, el resultado igual se registra y se avisa.
6. **Tesorería registra el pago** de la cuota de incorporación.
7. **Secretaría inscribe oficialmente**: se asigna el **N° de socio** correlativo y queda su V°B°.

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
- Ingreso de Secretaría, Directorio y Tesorería: http://127.0.0.1:8000/ingresar/
- Administración (ramas deportivas, usuarios): http://127.0.0.1:8000/admin/

Las **ramas deportivas** se cargan con una lista inicial de ejemplo; ajústelas en `/admin/` → Ramas deportivas.

Los textos de los correos están en `socios/templates/socios/correos/`. En desarrollo los correos se muestran en la consola. Para enviarlos de verdad, configure `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` y las variables `EMAIL_*` (ver `.env.example`).

### Uso diario (Mac): `iniciar.command`

Después de la primera instalación, basta con **doble clic en `iniciar.command`** (en Finder, dentro de la carpeta del proyecto). El script:

1. crea el entorno `.venv` si no existe,
2. descarga los cambios de GitHub, instala dependencias y aplica las migraciones,
3. inicia la aplicación y abre el navegador,
4. **cada minuto revisa GitHub**: si hay cambios, los descarga y migra solo; el servidor recarga el código y basta con recargar la página.

Para detenerla: Control + C o cerrar la ventana de la Terminal. También se puede ejecutar desde la Terminal con `./iniciar.command`; `INTERVALO=30 ./iniciar.command` cambia la frecuencia de revisión y `PUERTO=8080 ./iniciar.command` el puerto.

## Pruebas

```bash
python manage.py test
```

## Estructura

```
config/       configuración (settings lee variables de entorno)
socios/       registro de socios: modelos, roles, formularios, vistas, plantillas, pruebas
              (socios/rut.py: limpieza, formato y validación del RUT)
```

## Producción

Definir `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_MEDIA_ROOT` (carpeta persistente para los documentos) y el correo SMTP; ejecutar `python manage.py collectstatic` y servir con un servidor WSGI (por ejemplo gunicorn) detrás de HTTPS.
