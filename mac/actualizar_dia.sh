#!/bin/bash
# Descarga los precios de Dia desde este Mac y los sube al repo.
# Lo lanza macOS cada dia (ver instalar_mac.sh). Tambien se puede ejecutar a mano:
#     ./mac/actualizar_dia.sh
# Usa una carpeta del repo SOLO para esto: antes de subir la deja igual que GitHub.
set -uo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
HOY="$(date -u +%F)"
echo "=== $(date) · Dia ==="

# Ya hecho hoy? (macOS lo lanza tambien al despertar o al iniciar sesion)
if grep -q "\"updated\":\"$HOY\"" data/dia.json 2>/dev/null && [ "${1:-}" != "--forzar" ]; then
  echo "Dia ya esta actualizado hoy; no hago nada."
  exit 0
fi

# Comprueba que hay internet (por si el Mac acaba de despertar)
for i in 1 2 3 4 5 6; do
  curl -s -o /dev/null --max-time 10 https://github.com && break
  echo "Sin conexion; espero 30 s"; sleep 30
done

RAMA="$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')"
RAMA="${RAMA:-main}"
git fetch -q origin && git reset -q --hard "origin/$RAMA" || { echo "git fetch fallo"; exit 1; }

# Entorno de Python propio (solo la primera vez tarda)
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || { echo "No encuentro python3"; exit 1; }
fi
.venv/bin/pip install -q -r requirements.txt || { echo "pip fallo"; exit 1; }

.venv/bin/python scraper_dia.py || { echo "scraper_dia.py fallo; no subo nada"; exit 1; }
cp data/dia.json /tmp/precios_dia_nuevo.json

# Subir. Si GitHub Actions ha subido algo mientras tanto, se reintenta sobre lo ultimo.
for intento in 1 2 3; do
  git fetch -q origin && git reset -q --hard "origin/$RAMA"
  mkdir -p data && cp /tmp/precios_dia_nuevo.json data/dia.json
  .venv/bin/python merge.py
  git add data/dia.json products.json
  git -c user.name="price-bot" -c user.email="price-bot@users.noreply.github.com" \
      commit -q -m "Precios Dia $HOY" || { echo "Sin cambios"; exit 0; }
  if git push -q origin "HEAD:$RAMA"; then
    echo "Subido."
    exit 0
  fi
  echo "push rechazado; reintento ($intento)"; sleep 20
done
echo "No se pudo subir"; exit 1
