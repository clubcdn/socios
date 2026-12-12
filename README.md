# Ingreso de clientes (Django + PostgreSQL)

Pantalla para registrar clientes con **RUT, nombre, dirección y ciudad**, con listado, búsqueda, edición y eliminación.

- El RUT se valida con su dígito verificador (módulo 11) en el servidor (`clientes/rut.py`) y, además, en el navegador mientras se escribe.
- Se guarda normalizado (`12345678-5`) con restricción `UNIQUE`, así no se duplica aunque se escriba con o sin puntos.
- Se muestra formateado (`12.345.678-5`).
- También queda disponible en el admin de Django (`/admin/`).

## Requisitos

- Python 3.11 o superior
- PostgreSQL 14 o superior (o Docker, con el `docker-compose.yml` incluido)

## Puesta en marcha

```bash
python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Base de datos (elige una opción):

```bash
docker compose up -d               # PostgreSQL 16 con usuario/clave/base "clientes"
```

o, en un PostgreSQL ya instalado:

```sql
CREATE USER clientes WITH PASSWORD 'clientes' CREATEDB;
CREATE DATABASE clientes OWNER clientes;
```

La conexión se configura con variables de entorno (ver `.env.example`). Si no se definen, se usan los valores de desarrollo `clientes/clientes@localhost:5432`.

```bash
python manage.py migrate
python manage.py createsuperuser   # opcional, para /admin/
python manage.py runserver
```

Abrir http://127.0.0.1:8000/

## Pruebas

```bash
python manage.py test
```

## Estructura

```
config/            configuración del proyecto (settings, urls)
clientes/
  models.py        modelo Cliente
  rut.py           limpieza, formato y validación del RUT
  forms.py         formulario con validaciones y mensajes en español
  views.py         listado + alta, edición, eliminación (solo POST)
  templates/       pantalla
  static/          CSS y JS (formato del RUT en vivo, confirmación al eliminar)
  tests.py         pruebas
```

## Producción

Definir `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false` y `DJANGO_ALLOWED_HOSTS`, ejecutar `python manage.py collectstatic` y servir con un servidor WSGI (por ejemplo gunicorn).
