#!/bin/bash
# Inicia la aplicación y la mantiene al día con GitHub.
# En Mac: doble clic en este archivo (o en la Terminal: ./iniciar.command).
# Para detenerla: Control + C, o cerrar la ventana de la Terminal.

cd "$(dirname "$0")" || exit 1
INTERVALO="${INTERVALO:-60}"   # segundos entre cada revisión de GitHub
PUERTO="${PUERTO:-8000}"

echo "== Club Deportivo Nacional · registro de socios =="

if [ ! -d .venv ]; then
  echo "Creando el entorno de Python (solo la primera vez)..."
  python3 -m venv .venv || { echo "No se pudo crear el entorno: revise que Python 3 esté instalado."; read -r; exit 1; }
fi
# shellcheck disable=SC1091
source .venv/bin/activate

preparar() {
  pip install -q -r requirements.txt && python manage.py migrate --noinput
}

echo "Buscando cambios en GitHub..."
git pull --ff-only -q || echo "Aviso: no se pudo descargar desde GitHub; se usa la versión que ya tiene."
preparar || { echo "Hubo un error al preparar la aplicación (ver mensaje arriba)."; read -r; exit 1; }

# Revisa GitHub cada INTERVALO segundos. Si hay cambios, los descarga y actualiza la base de datos;
# el servidor recarga el código por sí solo.
(
  while sleep "$INTERVALO"; do
    git fetch -q origin 2>/dev/null || continue
    [ "$(git rev-parse HEAD)" = "$(git rev-parse '@{u}' 2>/dev/null)" ] && continue
    echo ""
    echo ">> Hay cambios nuevos en GitHub. Actualizando..."
    if git pull --ff-only -q && preparar; then
      echo ">> Actualizado: $(git log -1 --format=%s). Recargue la página en el navegador."
    else
      echo ">> No se pudo actualizar automáticamente (ver mensaje arriba)."
    fi
  done
) &
REVISOR=$!
trap 'kill "$REVISOR" 2>/dev/null' EXIT

# Abre el navegador cuando el servidor está listo (solo en Mac).
if command -v open >/dev/null; then
  (sleep 3; open "http://127.0.0.1:$PUERTO/") &
fi

echo ""
echo "Aplicación en http://127.0.0.1:$PUERTO/  (deje esta ventana abierta; Control + C para detener)"
python manage.py runserver "$PUERTO"
