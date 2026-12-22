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
  PLV_ROTATE    Giro de la pantalla en grados, en sentido horario: 0, 90, 180 o 270
                (por defecto 0). Se pasa a cage como -r repetido (cada -r gira 90°).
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
ROTATE="${PLV_ROTATE:-0}"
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
# Plazo real: ni un curl colgado puede alargar la espera más allá de WAIT_MAX.
deadline=$((SECONDS + WAIT_MAX))

# Una consulta a la interfaz, cortada a los 3 s (o al plazo) aunque curl no
# respete su propio --max-time.
probe() {
  curl -fsS --max-time 3 -o /dev/null "$URL" >/dev/null 2>&1 &
  local pid=$! limit=$((SECONDS + 4))
  while kill -0 "$pid" 2>/dev/null; do
    if [ "$SECONDS" -ge "$limit" ] || [ "$SECONDS" -ge "$deadline" ]; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
      return 1
    fi
    sleep 0.2
  done
  wait "$pid"
}

up=0
while [ "$SECONDS" -lt "$deadline" ]; do
  if probe; then
    up=1
    break
  fi
  if [ $((SECONDS + 2)) -ge "$deadline" ]; then
    break
  fi
  sleep 2
done
if [ "$WAIT_MAX" -gt 0 ] && [ "$up" -eq 0 ]; then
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
  mv -f "$tmp" "$prefs"
}

# Giro de la pantalla: cage (0.1.x, el de Bookworm) gira 90° en sentido horario
# por cada -r, hasta tres veces. Un valor no válido no impide arrancar.
ROTATE_ARGS=()
case "$ROTATE" in
  ''|0) ;;
  90) ROTATE_ARGS=(-r) ;;
  180) ROTATE_ARGS=(-r -r) ;;
  270) ROTATE_ARGS=(-r -r -r) ;;
  *) echo "PLV_ROTATE=$ROTATE no es válido (usa 0, 90, 180 o 270); la pantalla no se gira." >&2 ;;
esac

FLAGS=(
  --kiosk
  --force-dark-mode
  --noerrdialogs
  --disable-infobars
  --disable-session-crashed-bubble
  --hide-crash-restore-bubble
  --disable-features=Translate,TranslateUI
  --overscroll-history-navigation=0
  --check-for-update-interval=31536000
  "--user-data-dir=$DATA_DIR"
  --ozone-platform=wayland
  --no-first-run
  --no-default-browser-check
  --password-store=basic
)
CMD=(cage ${ROTATE_ARGS[@]+"${ROTATE_ARGS[@]}"} -- "$BROWSER" "${FLAGS[@]}" "$URL")

if [ "$DRY_RUN" -eq 1 ]; then
  echo "XCURSOR_PATH=$CURSOR_DIR XCURSOR_THEME=plv-blank"
  echo "${CMD[*]}"
  exit 0
fi

make_blank_cursor_theme
mark_clean_exit
export XCURSOR_PATH="$CURSOR_DIR"
export XCURSOR_THEME=plv-blank

# --- 3. Animación de arranque mientras carga Chromium ----------------------
# Sólo si install_splash.sh la ha instalado. Va en segundo plano: si falla, el
# kiosco arranca igual (con la pantalla en negro esos segundos).
SPLASH_DIR="${PLV_SPLASH:-/usr/share/plymouth/themes/piano-led}"
SPLASH_VIEWER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/splash/show_splash.py"
if [ -f "$SPLASH_DIR/luz-27.png" ] && [ -f "$SPLASH_VIEWER" ] && [ -x /usr/bin/python3 ]; then
  GDK_BACKEND=wayland WAYLAND_DISPLAY=wayland-0 NO_AT_BRIDGE=1 \
    /usr/bin/python3 "$SPLASH_VIEWER" "$SPLASH_DIR" 60 &
fi

exec "${CMD[@]}"
