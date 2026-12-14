#!/bin/bash
# Instala la tarea diaria de Dia en este Mac.
#     ./mac/instalar_mac.sh          # todos los dias a las 20:00
#     ./mac/instalar_mac.sh 9 30     # todos los dias a las 9:30
#     ./mac/instalar_mac.sh quitar   # desinstalar
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
ETIQUETA="es.precios.dia"
PLIST="$HOME/Library/LaunchAgents/$ETIQUETA.plist"
LOG="$HOME/Library/Logs/precios-dia.log"

launchctl bootout "gui/$(id -u)/$ETIQUETA" 2>/dev/null || true
if [ "${1:-}" = "quitar" ]; then
  rm -f "$PLIST"; echo "Tarea quitada."; exit 0
fi

case "$REPO" in
  "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Downloads"*)
    echo "AVISO: macOS no deja a las tareas automaticas usar Escritorio, Documentos ni Descargas."
    echo "Clona el repo en otra carpeta, por ejemplo ~/precios-bot, y ejecuta este script desde alli."
    exit 1;;
esac

HORA="${1:-20}"; MIN="${2:-0}"
chmod +x "$REPO/mac/actualizar_dia.sh"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$ETIQUETA</string>
  <key>ProgramArguments</key>
  <array><string>$REPO/mac/actualizar_dia.sh</string></array>
  <!-- Cada dia a esta hora. Si el Mac estaba dormido, macOS lo lanza al despertar. -->
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>$HORA</integer><key>Minute</key><integer>$MIN</integer></dict>
  <!-- Tambien al iniciar sesion (por si el Mac estaba apagado); si ya se hizo hoy, no hace nada. -->
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PL
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Instalado: Dia se actualizara cada dia a las $HORA:$(printf %02d "$MIN")."
echo "Registro: $LOG   (para verlo: tail -f \"$LOG\")"
echo "Para lanzarlo ahora mismo: launchctl kickstart gui/$(id -u)/$ETIQUETA"
