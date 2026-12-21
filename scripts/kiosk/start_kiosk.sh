#!/usr/bin/env bash
# Piano LED Visualizer — arranque del kiosco táctil.
#
# Espera a que el visualizador responda en PLV_URL y después lanza Chromium a
# pantalla completa dentro de cage (compositor Wayland de kiosco). Lo ejecuta
# plv-kiosk.service como el usuario del kiosco en tty1.
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: start_kiosk.sh [--dry-run] [--help]

Espera a que la interfaz táctil responda y abre Chromium a pantalla completa
dentro de cage.

Opciones:
  --dry-run   Muestra el comando final en lugar de ejecutarlo (no escribe nada).
  --help      Muestra esta ayuda.

Variables de entorno:
  PLV_URL       Dirección de la interfaz táctil (por defecto http://localhost/touch)
  PLV_WAIT_MAX  Segundos máximos de espera antes de abrir igualmente (por defecto 180;
                0 = no esperar)
  PLV_BROWSER   Navegador (por defecto el primero que exista de chromium-browser, chromium)
EOF
}

DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --dry-run|--dry-run=true) DRY_RUN=1 ;;
    --dry-run=false) DRY_RUN=0 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opción desconocida: $arg" >&2; usage >&2; exit 2 ;;
  esac
done

URL="${PLV_URL:-http://localhost/touch}"
WAIT_MAX="${PLV_WAIT_MAX:-180}"
BROWSER="${PLV_BROWSER:-}"
HOME_DIR="${HOME:-/tmp}"
DATA_DIR="$HOME_DIR/.config/plv-kiosk-chromium"
CURSOR_DIR="$HOME_DIR/.local/share/plv-kiosk/icons"

if [ -z "$BROWSER" ]; then
  for candidate in chromium-browser chromium; do
    if command -v "$candidate" >/dev/null 2>&1; then
      BROWSER="$candidate"
      break
    fi
  done
fi
if [ -z "$BROWSER" ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    BROWSER="chromium-browser"
  else
    echo "No se encuentra Chromium (chromium-browser ni chromium). Ejecuta install_kiosk.sh." >&2
    exit 1
  fi
fi

# --- 1. Esperar al visualizador (arranque en frío) --------------------------
waited=0
while [ "$waited" -lt "$WAIT_MAX" ]; do
  if curl -fsS -o /dev/null "$URL" 2>/dev/null; then
    break
  fi
  sleep 2
  waited=$((waited + 2))
done
if [ "$WAIT_MAX" -gt 0 ] && [ "$waited" -ge "$WAIT_MAX" ]; then
  echo "El visualizador no respondió en ${WAIT_MAX}s; se abre el navegador igualmente." >&2
fi

# --- 2. Cursor invisible ----------------------------------------------------
# cage no dibuja cursor mientras el asiento no tenga ningún dispositivo puntero
# (la pantalla oficial de 7" sólo es táctil). Si alguien conecta un ratón, este
# tema de cursores transparente (XCURSOR_PATH/XCURSOR_THEME) lo mantiene oculto.
make_blank_cursor_theme() {
  local theme="$CURSOR_DIR/plv-blank"
  if [ ! -s "$theme/cursors/left_ptr" ]; then
    mkdir -p "$theme/cursors"
    # Fichero Xcursor de 1x1 píxel totalmente transparente (68 bytes, little-endian):
    # cabecera "Xcur" + tamaño 16 + versión 1.0 + 1 entrada de índice
    # (tipo imagen 0xfffd0002, tamaño nominal 24, posición 28) + imagen
    # (cabecera 36, tipo, 24, versión 1, ancho 1, alto 1, hot 0,0, retardo 0) + 1 píxel ARGB 0.
    printf 'Xcur\020\000\000\000\000\000\001\000\001\000\000\000' > "$theme/cursors/left_ptr"
    printf '\002\000\375\377\030\000\000\000\034\000\000\000' >> "$theme/cursors/left_ptr"
    printf '\044\000\000\000\002\000\375\377\030\000\000\000\001\000\000\000' >> "$theme/cursors/left_ptr"
    printf '\001\000\000\000\001\000\000\000\000\000\000\000\000\000\000\000' >> "$theme/cursors/left_ptr"
    printf '\000\000\000\000\000\000\000\000' >> "$theme/cursors/left_ptr"
    printf '[Icon Theme]\nName=plv-blank\n' > "$theme/index.theme"
  fi
  local name
  for name in default arrow top_left_arrow pointer hand1 hand2 text xterm watch wait \
              progress left_ptr_watch crosshair cross grab grabbing move fleur all-scroll \
              not-allowed help question_arrow context-menu cell copy alias no-drop \
              col-resize row-resize ew-resize ns-resize nesw-resize nwse-resize \
              e-resize w-resize n-resize s-resize ne-resize nw-resize se-resize sw-resize \
              sb_h_double_arrow sb_v_double_arrow zoom-in zoom-out vertical-text; do
    [ -e "$theme/cursors/$name" ] || ln -s left_ptr "$theme/cursors/$name"
  done
  # wlroots busca el tema "default" si nadie le da nombre: que también sea el transparente.
  [ -e "$CURSOR_DIR/default" ] || ln -s plv-blank "$CURSOR_DIR/default"
}

# Chromium marca la sesión como "cerrada con error" tras un corte de luz y
# mostraría la burbuja de "restaurar páginas": se marca como cierre limpio.
mark_clean_exit() {
  local prefs="$DATA_DIR/Default/Preferences" tmp
  [ -f "$prefs" ] || return 0
  tmp="$prefs.plv-tmp"
  sed -e 's/"exited_cleanly":false/"exited_cleanly":true/' \
      -e 's/"exit_type":"Crashed"/"exit_type":"Normal"/' "$prefs" > "$tmp"
  cat "$tmp" > "$prefs"
  rm -f "$tmp"
}

FLAGS=(
  --kiosk
  --noerrdialogs
  --disable-infobars
  --disable-session-crashed-bubble
  --disable-features=TranslateUI
  --overscroll-history-navigation=0
  --check-for-update-interval=31536000
  "--user-data-dir=$DATA_DIR"
  --ozone-platform=wayland
  --no-first-run
  --password-store=basic
)
CMD=(cage -- "$BROWSER" "${FLAGS[@]}" "$URL")

if [ "$DRY_RUN" -eq 1 ]; then
  echo "XCURSOR_PATH=$CURSOR_DIR XCURSOR_THEME=plv-blank"
  echo "${CMD[*]}"
  exit 0
fi

make_blank_cursor_theme
mark_clean_exit
export XCURSOR_PATH="$CURSOR_DIR"
export XCURSOR_THEME=plv-blank
exec "${CMD[@]}"
