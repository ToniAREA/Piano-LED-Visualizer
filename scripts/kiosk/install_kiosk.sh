#!/usr/bin/env bash
# Piano LED Visualizer — instala (o desinstala) el kiosco táctil en la Raspberry Pi.
#
# Qué hace (idempotente: ejecutarlo dos veces no cambia nada la segunda vez):
#   1. apt-get install -y cage chromium-browser curl
#   2. instala systemd/plv-kiosk.service en /etc/systemd/system/ con el usuario y
#      la carpeta del proyecto sustituidos
#   3. desactiva lightdm (el escritorio con inicio automático) si está activado,
#      sin desinstalar nada, para que no se pelee con el kiosco por la pantalla
#   4. pone graphical.target como arranque por defecto
#   5. añade consoleblank=0 a cmdline.txt si no está (la pantalla nunca se apaga)
#   6. activa plv-kiosk.service
# Lo que cambia queda anotado en /etc/plv-kiosk.state para que --uninstall
# deshaga exactamente eso y nada más.
set -euo pipefail
set -f  # sin comodines: las palabras de cmdline.txt se recorren tal cual
ORIG_ARGS="$*"

usage() {
  cat <<'EOF'
Uso: sudo install_kiosk.sh [opciones]

Prepara la Raspberry Pi para arrancar directamente en la pantalla táctil
(Chromium a pantalla completa en http://localhost/touch, sin cursor y sin que
la pantalla se apague).

Opciones:
  --user USUARIO   Usuario que ejecuta el kiosco (por defecto plv)
  --dir CARPETA    Carpeta del proyecto en la Pi (por defecto /home/Piano-LED-Visualizer)
  --root RAIZ      Raíz del sistema a modificar (por defecto /; útil para pruebas)
  --dry-run        Sólo muestra lo que haría, sin cambiar nada
  --uninstall      Quita el kiosco y deshace lo que cambió la instalación
  --help           Muestra esta ayuda
EOF
}

KIOSK_USER="plv"
PROJECT_DIR="/home/Piano-LED-Visualizer"
ROOT="/"
DRY_RUN=0
UNINSTALL=0

need_value() {
  if [ "$#" -lt 2 ] || [ -z "$2" ]; then
    echo "Falta el valor de $1" >&2
    exit 2
  fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --user) need_value "$@"; KIOSK_USER="$2"; shift 2 ;;
    --user=*) KIOSK_USER="${1#*=}"; shift ;;
    --dir) need_value "$@"; PROJECT_DIR="$2"; shift 2 ;;
    --dir=*) PROJECT_DIR="${1#*=}"; shift ;;
    --root) need_value "$@"; ROOT="$2"; shift 2 ;;
    --root=*) ROOT="${1#*=}"; shift ;;
    --dry-run|--dry-run=true) DRY_RUN=1; shift ;;
    --dry-run=false) DRY_RUN=0; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; usage >&2; exit 2 ;;
  esac
done

PROJECT_DIR="${PROJECT_DIR%/}"
R="${ROOT%/}"   # "" para la raíz real; prefijo para --root de pruebas
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_SRC="$SCRIPT_DIR/../../systemd/plv-kiosk.service"
UNIT_NAME="plv-kiosk.service"
UNIT_DST="$R/etc/systemd/system/$UNIT_NAME"
STATE_FILE="$R/etc/plv-kiosk.state"
START_SCRIPT="$R$PROJECT_DIR/scripts/kiosk/start_kiosk.sh"

SYSTEMCTL=(systemctl)
if [ -n "$R" ]; then
  SYSTEMCTL+=("--root=$ROOT")
fi

if [ "$DRY_RUN" -eq 0 ] && [ -z "$R" ] && [ "$(id -u)" -ne 0 ]; then
  echo "Hay que ejecutarlo como administrador: sudo $0 $ORIG_ARGS" >&2
  exit 1
fi

# El kiosco nunca corre como root (Chromium como root exige --no-sandbox).
if [ "$KIOSK_USER" = "root" ]; then
  echo "El kiosco no puede ejecutarse como root; usa --user con un usuario normal (por defecto plv)." >&2
  exit 2
fi
# Al desinstalar no se comprueba: el usuario puede haberse borrado ya.
if [ -z "$R" ] && [ "$UNINSTALL" -eq 0 ]; then
  if command -v getent >/dev/null 2>&1; then
    if ! user_entry="$(getent passwd "$KIOSK_USER")"; then
      echo "No existe el usuario '$KIOSK_USER' en esta Raspberry Pi." >&2
      exit 2
    fi
    if [ "$(echo "$user_entry" | cut -d: -f3)" = "0" ]; then
      echo "El usuario '$KIOSK_USER' tiene UID 0 (root); el kiosco necesita un usuario normal." >&2
      exit 2
    fi
  else
    echo "Aviso: sin getent no puedo comprobar que exista el usuario '$KIOSK_USER'." >&2
  fi
fi

# Ejecuta (o, en --dry-run, sólo muestra) un comando que cambia el sistema.
run() {
  echo "+ $*"
  if [ "$DRY_RUN" -eq 0 ]; then
    "$@"
  fi
}

say() { echo "$*"; }

have_systemctl() { command -v systemctl >/dev/null 2>&1; }

# Consulta de sólo lectura a systemctl (se ejecuta también en --dry-run).
sc_query() {
  have_systemctl || return 0
  "${SYSTEMCTL[@]}" "$@" 2>/dev/null || true
}

state_get() {
  [ -f "$STATE_FILE" ] || return 0
  grep -E "^$1=" "$STATE_FILE" | head -n1 | cut -d= -f2- || true
}

# Anota key=value sólo si la clave no estaba: la primera instalación manda.
state_set() {
  [ "$DRY_RUN" -eq 0 ] || return 0
  if [ -f "$STATE_FILE" ] && grep -qE "^$1=" "$STATE_FILE"; then
    return 0
  fi
  if [ ! -f "$STATE_FILE" ]; then
    mkdir -p "$(dirname "$STATE_FILE")"
    printf '# Cambios hechos por install_kiosk.sh; los usa install_kiosk.sh --uninstall.\n' > "$STATE_FILE"
  fi
  printf '%s=%s\n' "$1" "$2" >> "$STATE_FILE"
}

# Cambia key=value aunque ya estuviera (sólo para anotar lightdm_disabled=1).
state_force() {
  [ "$DRY_RUN" -eq 0 ] || return 0
  if [ -f "$STATE_FILE" ] && grep -qE "^$1=" "$STATE_FILE"; then
    atomic_write "$STATE_FILE" "$(grep -vE "^$1=" "$STATE_FILE"; printf '%s=%s' "$1" "$2")"
  else
    state_set "$1" "$2"
  fi
}

# Escribe un fichero de forma segura (cmdline.txt está en FAT): primero a un
# fichero nuevo en la misma carpeta, sync, y después mv por encima del original.
atomic_write() {
  local file="$1" content="$2"
  printf '%s\n' "$content" > "$file.plv-new"
  sync
  mv -f "$file.plv-new" "$file"
}

find_cmdline() {
  if [ -f "$R/boot/firmware/cmdline.txt" ]; then
    echo "$R/boot/firmware/cmdline.txt"
  elif [ -f "$R/boot/cmdline.txt" ]; then
    echo "$R/boot/cmdline.txt"
  fi
}

# Valor de consoleblank= en la línea de arranque ("" si no aparece).
consoleblank_value() {
  local word
  # shellcheck disable=SC2086  # se separan las palabras a propósito
  for word in $1; do
    case "$word" in consoleblank=*) echo "${word#consoleblank=}"; return 0 ;; esac
  done
}

# Sustituye (o quita, si $3 está vacío) el primer consoleblank= de la línea.
replace_consoleblank() {
  local line="$1" new="$2" out="" word done_=0
  # shellcheck disable=SC2086  # se separan las palabras a propósito
  for word in $line; do
    if [ "$done_" -eq 0 ]; then
      case "$word" in
        consoleblank=*)
          done_=1
          if [ -n "$new" ]; then out="$out $new"; fi
          continue ;;
      esac
    fi
    out="$out $word"
  done
  echo "${out# }"
}

write_cmdline() {
  local file="$1" line="$2"
  if [ "$DRY_RUN" -eq 0 ]; then
    # copia de seguridad única, la primera vez que se toca
    if [ ! -e "$file.plv-bak" ]; then
      cp -p "$file" "$file.plv-bak"
    fi
    atomic_write "$file" "$line"
  fi
}

# ---------------------------------------------------------------- instalar
do_install() {
  if [ ! -f "$UNIT_SRC" ]; then
    echo "No encuentro $UNIT_SRC" >&2
    exit 1
  fi

  say "== 1/6 Paquetes: cage, chromium-browser, curl"
  run apt-get update
  run apt-get install -y cage chromium-browser curl

  say "== 2/6 Servicio $UNIT_NAME (usuario $KIOSK_USER, carpeta $PROJECT_DIR)"
  local unit
  unit="$(cat "$UNIT_SRC")"
  unit="${unit//\/home\/Piano-LED-Visualizer/$PROJECT_DIR}"
  unit="${unit//User=plv/User=$KIOSK_USER}"
  if [ -f "$UNIT_DST" ] && [ "$(cat "$UNIT_DST")" = "$unit" ]; then
    say "   $UNIT_DST ya está al día"
  else
    echo "+ escribir $UNIT_DST"
    if [ "$DRY_RUN" -eq 0 ]; then
      mkdir -p "$(dirname "$UNIT_DST")"
      atomic_write "$UNIT_DST" "$unit"
      chmod 644 "$UNIT_DST"
    fi
  fi
  if [ -f "$START_SCRIPT" ] && [ ! -x "$START_SCRIPT" ]; then
    run chmod 755 "$START_SCRIPT"
  elif [ ! -f "$START_SCRIPT" ]; then
    say "   Aviso: no existe $START_SCRIPT (¿se ha copiado el código a la Pi?)"
  fi
  if [ -z "$R" ]; then
    run systemctl daemon-reload
  fi

  say "== 3/6 Escritorio con inicio automático (lightdm)"
  if ! have_systemctl; then
    echo "+ ${SYSTEMCTL[*]} disable lightdm.service   # sólo si está activado"
  elif [ "$(sc_query is-enabled lightdm.service)" = "enabled" ]; then
    state_force lightdm_disabled 1
    run "${SYSTEMCTL[@]}" disable lightdm.service
  else
    state_set lightdm_disabled 0
    say "   lightdm no está activado: no se toca"
  fi

  say "== 4/6 Arranque por defecto: graphical.target"
  local current
  current="$(sc_query get-default)"
  if [ "$current" = "graphical.target" ]; then
    state_set default_target_previous graphical.target
    say "   ya es graphical.target"
  else
    if [ -n "$current" ]; then
      state_set default_target_previous "$current"
    fi
    run "${SYSTEMCTL[@]}" set-default graphical.target
  fi

  say "== 5/6 Pantalla siempre encendida (consoleblank=0)"
  local cmdline line value
  cmdline="$(find_cmdline)"
  if [ -z "$cmdline" ]; then
    say "   Aviso: no encuentro $R/boot/firmware/cmdline.txt ni $R/boot/cmdline.txt; no se cambia"
  else
    line="$(head -n1 "$cmdline")"
    value="$(consoleblank_value "$line")"
    state_set cmdline_file "${cmdline#"$R"}"
    if [ "$value" = "0" ]; then
      state_set consoleblank_added 0
      say "   $cmdline ya tiene consoleblank=0"
    elif [ -z "$value" ]; then
      state_set consoleblank_added 1
      echo "+ añadir consoleblank=0 a $cmdline"
      write_cmdline "$cmdline" "$line consoleblank=0"
    else
      state_set consoleblank_added 0
      state_set consoleblank_previous "$value"
      echo "+ cambiar consoleblank=$value por consoleblank=0 en $cmdline"
      write_cmdline "$cmdline" "$(replace_consoleblank "$line" consoleblank=0)"
    fi
  fi

  say "== 6/6 Activar $UNIT_NAME"
  run "${SYSTEMCTL[@]}" enable "$UNIT_NAME"

  say ""
  if [ "$DRY_RUN" -eq 1 ]; then
    say "Simulación: no se ha cambiado nada."
  else
    say "Listo. Reinicia la Raspberry Pi (sudo reboot) y arrancará en la pantalla táctil."
  fi
}

# ---------------------------------------------------------------- desinstalar
do_uninstall() {
  if [ ! -f "$STATE_FILE" ]; then
    say "Aviso: no existe $STATE_FILE; sólo se quita el servicio del kiosco."
  fi

  say "== Quitar $UNIT_NAME"
  if [ -f "$UNIT_DST" ]; then
    run "${SYSTEMCTL[@]}" disable "$UNIT_NAME"
    run rm -f "$UNIT_DST"
    if [ -z "$R" ]; then
      run systemctl daemon-reload
    fi
  else
    say "   $UNIT_DST no existe"
  fi

  if [ "$(state_get lightdm_disabled)" = "1" ]; then
    say "== Volver a activar lightdm (lo desactivó la instalación)"
    run "${SYSTEMCTL[@]}" enable lightdm.service
  fi

  local previous
  previous="$(state_get default_target_previous)"
  if [ -n "$previous" ] && [ "$previous" != "graphical.target" ]; then
    say "== Arranque por defecto: volver a $previous"
    run "${SYSTEMCTL[@]}" set-default "$previous"
  fi

  local cmdline_rel cmdline line
  cmdline_rel="$(state_get cmdline_file)"
  cmdline="$R$cmdline_rel"
  if [ -n "$cmdline_rel" ] && [ -f "$cmdline" ]; then
    line="$(head -n1 "$cmdline")"
    if [ "$(state_get consoleblank_added)" = "1" ] && [ "$(consoleblank_value "$line")" = "0" ]; then
      say "== Quitar consoleblank=0 de $cmdline"
      echo "+ quitar consoleblank=0 de $cmdline"
      write_cmdline "$cmdline" "$(replace_consoleblank "$line" "")"
    elif [ -n "$(state_get consoleblank_previous)" ]; then
      say "== Devolver consoleblank=$(state_get consoleblank_previous) en $cmdline"
      echo "+ cambiar consoleblank=0 por consoleblank=$(state_get consoleblank_previous) en $cmdline"
      write_cmdline "$cmdline" "$(replace_consoleblank "$line" "consoleblank=$(state_get consoleblank_previous)")"
    fi
  fi

  if [ -f "$STATE_FILE" ]; then
    run rm -f "$STATE_FILE"
  fi

  say ""
  if [ "$DRY_RUN" -eq 1 ]; then
    say "Simulación: no se ha cambiado nada."
  else
    say "Kiosco quitado. Reinicia la Raspberry Pi (sudo reboot)."
  fi
}

if [ "$UNINSTALL" -eq 1 ]; then
  do_uninstall
else
  do_install
fi
