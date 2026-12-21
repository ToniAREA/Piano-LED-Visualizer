#!/usr/bin/env bash
# Piano LED Visualizer — envía el código y las canciones desde el Mac a la
# Raspberry Pi por SSH y reinicia el visualizador. Nunca borra nada en la Pi.
#
# Compatible con el bash 3.2 y el rsync (openrsync, protocolo 29) de macOS:
#  - sólo se usan las opciones -a -z --checksum --from0 --files-from=-
#    --exclude-from --exclude de rsync (ninguna opción de borrado); se evitan --mkpath, --info=,
#    --protect-args/-s, --chown/--chmod, --iconv y --append-verify, que el rsync
#    de macOS no tiene o no trata igual.
#  - con --from0, rsync lee también el archivo de --exclude-from separado por
#    NUL, así que ese archivo (escrito por líneas) no tiene efecto; se deja sólo
#    porque el plan fija ese comando. La protección real es doble: el propio
#    script filtra la lista de git ls-files con las reglas de rsync-exclude.txt
#    y además pasa cada regla como --exclude=REGLA en la línea de comandos
#    (las de carpeta, también como carpeta/**).
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: scripts/deploy/deploy.sh [opciones]

Envía a la Raspberry Pi el código de este Mac y las canciones preparadas, y
reinicia el visualizador. Nunca borra nada en la Pi.

Pasos:
  1. Comprueba que la Pi responde por SSH, que tiene rsync y que la carpeta
     del proyecto (y su carpeta Songs) es del usuario de la Pi.
  2. Código: copia los archivos que están en git (tal como estén en el Mac,
     aunque no estén guardados en un commit), salvo los de
     scripts/deploy/rsync-exclude.txt (datos, ajustes y canciones de la Pi).
  3. (con --install-deps) instala las dependencias de Python en la Pi con el
     mismo pip que usa el visualizador (necesita Internet en la Pi).
  4. Canciones: copia _midi_library/deploy/Songs a la carpeta Songs de la Pi.
     Las canciones que ya estén en la Pi se conservan. El catalog.json de la Pi
     se reemplaza por el nuevo; antes se guarda una copia catalog.json.bak-FECHA.
  5. Reinicia el visualizador y espera a que la pantalla táctil responda.
     Si se envió el código, reinicia también el kiosco (si está instalado).

Opciones:
  --host USUARIO@PI  Pi de destino (por defecto plv@pianoledvisualizer.local)
  --dir CARPETA      Carpeta del proyecto en la Pi (por defecto /home/Piano-LED-Visualizer)
  --songs CARPETA    Canciones a enviar (por defecto _midi_library/deploy/Songs)
  --no-code          No envía el código
  --no-songs         No envía las canciones
  --no-restart       No reinicia el visualizador
  --install-deps     Instala requirements.txt en la Pi con sudo y el pip del
                     servicio visualizer (.venv/bin/pip si lo usa; si no,
                     pip3 del sistema con --break-system-packages)
  --dry-run          Sólo muestra los comandos (con "+ "), sin ejecutar nada
  --help             Muestra esta ayuda

También se pueden fijar con las variables PLV_HOST, PLV_DIR y PLV_SONGS.

Notas:
  - En la Pi, "git status" mostrará archivos cambiados: es normal, el código
    llega copiado desde el Mac y no con "git pull".
  - No uses el botón de actualizar de la web del visualizador: intenta
    "git reset --hard" y "git pull" del proyecto original. Con la carpeta a
    nombre del usuario de la Pi, git lo rechaza y el botón falla; si llegara a
    funcionar, quitaría lo que envía este script (ejecuta deploy.sh otra vez).
  - Con una llave SSH (ssh-copy-id) no hace falta escribir la contraseña de la
    Pi en cada paso.
EOF
}

HOST="${PLV_HOST:-plv@pianoledvisualizer.local}"
DIR="${PLV_DIR:-/home/Piano-LED-Visualizer}"
SONGS="${PLV_SONGS:-_midi_library/deploy/Songs}"
DO_CODE=1
DO_SONGS=1
DO_RESTART=1
INSTALL_DEPS=0
DRY_RUN=0
EXCLUDE_FILE="scripts/deploy/rsync-exclude.txt"

need_value() {
  if [ "$#" -lt 2 ] || [ -z "$2" ]; then
    echo "Falta el valor de $1" >&2
    exit 1
  fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --host) need_value "$@"; HOST="$2"; shift 2 ;;
    --host=*) HOST="${1#*=}"; shift ;;
    --dir) need_value "$@"; DIR="$2"; shift 2 ;;
    --dir=*) DIR="${1#*=}"; shift ;;
    --songs) need_value "$@"; SONGS="$2"; shift 2 ;;
    --songs=*) SONGS="${1#*=}"; shift ;;
    --no-code) DO_CODE=0; shift ;;
    --no-songs) DO_SONGS=0; shift ;;
    --no-restart) DO_RESTART=0; shift ;;
    --install-deps) INSTALL_DEPS=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; usage >&2; exit 1 ;;
  esac
done

# Host y carpeta van dentro de comandos remotos: sólo caracteres seguros.
case "$HOST" in
  ''|-*|*[!A-Za-z0-9._@-]*)
    echo "Nombre de la Pi no válido: $HOST (ejemplo: plv@pianoledvisualizer.local)" >&2
    exit 1 ;;
esac
if [ "$DIR" != "/" ]; then
  DIR="${DIR%/}"
fi
case "$DIR" in
  /*) ;;
  *) echo "La carpeta de la Pi debe empezar por /: $DIR" >&2; exit 1 ;;
esac
case "$DIR" in
  *[!A-Za-z0-9._/-]*|*..*)
    echo "Carpeta de la Pi no válida (sin espacios ni símbolos): $DIR" >&2
    exit 1 ;;
esac
case "$HOST" in
  *@*) REMOTE_USER="${HOST%%@*}" ;;
  *) REMOTE_USER="plv" ;;
esac

# Siempre se trabaja desde la raíz del repositorio, se lance desde donde se lance.
# --songs relativo se entiende desde la carpeta en la que se lanzó el script.
START_DIR="$(pwd)"
case "$SONGS" in
  /*) ;;
  *) if [ -d "$START_DIR/$SONGS" ]; then SONGS="$START_DIR/$SONGS"; fi ;;
esac
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"
if [ ! -f visualizer.py ] || [ ! -f "$EXCLUDE_FILE" ] || ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "No encuentro el proyecto en $REPO_ROOT (falta visualizer.py, $EXCLUDE_FILE o git)." >&2
  exit 1
fi
if [ "$SONGS" != "/" ]; then
  SONGS="${SONGS%/}"
fi

# Muestra un comando como "+ ..." entrecomillando los argumentos con espacios.
show() {
  local out="" a
  for a in "$@"; do
    case "$a" in
      ''|*[!A-Za-z0-9_./:=@,+%-]*)
        a="${a//\\/\\\\}"; a="${a//\"/\\\"}"; a="${a//\$/\\\$}"; a="${a//\`/\\\`}"
        a="\"$a\"" ;;
    esac
    out="$out${out:+ }$a"
  done
  echo "+ $out"
}

# Ejecuta un comando, o en --dry-run sólo lo muestra.
run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    show "$@"
    return 0
  fi
  "$@"
}

# --- filtro de rsync-exclude.txt sobre la lista de git ls-files -z -----------
RULES=()
while IFS= read -r rule || [ -n "$rule" ]; do
  rule="${rule%$'\r'}"
  case "$rule" in ''|'#'*) continue ;; esac
  RULES+=("$rule")
done < "$EXCLUDE_FILE"
if [ "${#RULES[@]}" -eq 0 ]; then
  echo "$EXCLUDE_FILE está vacío; no envío el código sin exclusiones." >&2
  exit 1
fi

is_excluded() {
  local path="$1" rule dir
  for rule in "${RULES[@]}"; do
    case "$rule" in
      */)
        dir="${rule%/}"
        case "$dir" in
          */*) case "$path" in "$dir"/*) return 0 ;; esac ;;
          *) case "$path" in "$dir"/*|*/"$dir"/*) return 0 ;; esac ;;
        esac ;;
      */*)
        # shellcheck disable=SC2254  # la regla es un patrón a propósito
        case "$path" in $rule) return 0 ;; esac ;;
      *)
        # shellcheck disable=SC2254
        case "${path##*/}" in $rule) return 0 ;; esac ;;
    esac
  done
  return 1
}

filter_files() {
  local f
  while IFS= read -r -d '' f; do
    # Un archivo de git borrado en el Mac y sin commit: no se puede enviar.
    if [ ! -e "$f" ] && [ ! -L "$f" ]; then
      continue
    fi
    if ! is_excluded "$f"; then
      printf '%s\0' "$f"
    fi
  done
}

# --- 1. comprobaciones ---------------------------------------------------------
if [ -n "$(git status --porcelain --untracked-files=no 2>/dev/null)" ]; then
  echo "Aviso: hay cambios sin guardar en git; se envían los archivos tal como están ahora."
fi

if [ "$DRY_RUN" -eq 1 ]; then
  echo "Modo prueba: no se ejecuta nada, sólo se muestran los comandos."
fi
# ssh devuelve 255 si no conecta; cualquier otro fallo es que falta rsync.
rc=0
run ssh -o ConnectTimeout=8 "$HOST" "command -v rsync >/dev/null" || rc=$?
if [ "$rc" -eq 255 ]; then
  echo "No encuentro la Pi en $HOST. ¿Está encendida y en la misma Wi-Fi?" >&2
  echo "Si te pidió la contraseña, revisa que sea la correcta." >&2
  exit 2
elif [ "$rc" -ne 0 ]; then
  echo "Falta rsync en la Pi: sudo apt-get install -y rsync" >&2
  exit 2
fi

perm_hint() {
  echo "Si el error dice «Permission denied», en la Pi ejecuta: sudo chown -R $REMOTE_USER:$REMOTE_USER $DIR" >&2
  echo "y vuelve a lanzar este script." >&2
}

# El instalador original deja la carpeta a nombre de root: rsync, como usuario
# normal, no podría ajustar fechas ni permisos y fallaría a medias. Se comprueba
# antes de copiar nada (también con --no-code, porque las canciones van dentro).
if [ "$DO_CODE" -eq 1 ] || [ "$DO_SONGS" -eq 1 ]; then
  if ! run ssh "$HOST" "test -O $DIR && { [ ! -d $DIR/Songs ] || test -O $DIR/Songs; }"; then
    echo "La carpeta $DIR de la Pi (o su carpeta Songs) no es del usuario $REMOTE_USER," >&2
    echo "así que no puedo copiar nada en ella. En la Pi ejecuta:" >&2
    echo "  sudo chown -R $REMOTE_USER:$REMOTE_USER $DIR" >&2
    echo "y vuelve a lanzar este script." >&2
    exit 3
  fi
fi

# --- 2. código -----------------------------------------------------------------
if [ "$DO_CODE" -eq 1 ]; then
  echo "Enviando el código..."
  RSYNC_CODE=(rsync -az --from0 --files-from=- "--exclude-from=$EXCLUDE_FILE")
  # Con --files-from rsync no recorre carpetas, así que una regla "carpeta/"
  # sola no atrapa sus archivos: se añade también "carpeta/**" (y "**/carpeta/**"
  # si la regla vale para cualquier nivel). Comprobado con el openrsync de macOS.
  for rule in "${RULES[@]}"; do
    RSYNC_CODE+=("--exclude=$rule")
    case "$rule" in
      */*/) RSYNC_CODE+=("--exclude=$rule**") ;;
      */) RSYNC_CODE+=("--exclude=$rule**" "--exclude=**/$rule**") ;;
    esac
  done
  RSYNC_CODE+=(./ "$HOST:$DIR/")
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "+ git ls-files -z | $(show "${RSYNC_CODE[@]}" | cut -c3-)"
    n="$(git ls-files -z | filter_files | tr -cd '\0' | wc -c | tr -d ' ')"
    echo "  ($n archivos de código)"
  else
    if ! git ls-files -z | filter_files | "${RSYNC_CODE[@]}"; then
      echo "No pude copiar el código en la Pi ($DIR)." >&2
      perm_hint
      exit 3
    fi
  fi
fi

# --- 3. dependencias -----------------------------------------------------------
if [ "$INSTALL_DEPS" -eq 1 ]; then
  echo "Instalando dependencias de Python en la Pi (puede tardar)..."
  # El mismo pip que usa el servicio: el .venv si visualizer.service lo usa (o,
  # sin servicio, si existe); si no, el pip3 del sistema, como el instalador de
  # Bookworm. Con sudo, porque el servicio corre como root.
  DEPS_CMD="cd $DIR && if systemctl cat visualizer 2>/dev/null | grep -q '$DIR/.venv/bin/python' || { ! systemctl cat visualizer >/dev/null 2>&1 && [ -x .venv/bin/pip ]; }; then sudo .venv/bin/pip install -r requirements.txt; else sudo pip3 install -r requirements.txt --break-system-packages; fi"
  if ! run ssh -t "$HOST" "$DEPS_CMD"; then
    echo "Falló la instalación de dependencias en la Pi. No reinicio el visualizador." >&2
    exit 4
  fi
fi

# --- 4. canciones --------------------------------------------------------------
if [ "$DO_SONGS" -eq 1 ]; then
  if [ ! -d "$SONGS" ]; then
    echo "No encuentro las canciones en $SONGS; me salto este paso."
    echo "Para prepararlas, en esta carpeta ejecuta: .venv/bin/python -m scripts.build_songs"
  else
    echo "Enviando canciones (las que ya están en la Pi se conservan)."
    echo "El catalog.json de la Pi se reemplaza por el nuevo: si cambiaste títulos o"
    echo "niveles en la pantalla táctil, quedan en una copia catalog.json.bak-FECHA."
    STAMP="$(date +%Y%m%d%H%M%S)"
    if ! run ssh "$HOST" "cp -p $DIR/Songs/catalog.json $DIR/Songs/catalog.json.bak-$STAMP 2>/dev/null || true"; then
      echo "No pude hacer la copia de seguridad de catalog.json en la Pi; no envío las canciones." >&2
      exit 5
    fi
    if ! run rsync -az --checksum --exclude=.build_manifest.json --exclude=.DS_Store "$SONGS/" "$HOST:$DIR/Songs/"; then
      echo "No pude copiar las canciones en la Pi ($DIR/Songs)." >&2
      perm_hint
      exit 5
    fi
  fi
fi

# --- 5. reinicio ---------------------------------------------------------------
if [ "$DO_RESTART" -eq 0 ]; then
  echo "Hecho (sin reiniciar el visualizador)."
  exit 0
fi
echo "Reiniciando el visualizador..."
if ! run ssh -t "$HOST" "sudo systemctl restart visualizer"; then
  echo "No pude reiniciar el visualizador en la Pi." >&2
  exit 6
fi
# Con código nuevo, el kiosco también se reinicia. Si el kiosco no está
# instalado se salta (systemctl cat falla) y no sale ningún aviso.
restart_kiosk() {
  if [ "$DO_CODE" -eq 1 ]; then
    if ! run ssh -t "$HOST" "! systemctl cat plv-kiosk >/dev/null 2>&1 || sudo systemctl try-restart plv-kiosk"; then
      echo "Aviso: no pude reiniciar el kiosco; se reiniciará solo al reiniciar la Pi."
    fi
  fi
}
if [ "$DRY_RUN" -eq 1 ]; then
  show ssh -o ConnectTimeout=5 "$HOST" curl -fsS -o /dev/null http://localhost/touch
  restart_kiosk
  exit 0
fi
deadline=$((SECONDS + 60))
while :; do
  if ssh -o ConnectTimeout=5 "$HOST" curl -fsS -o /dev/null http://localhost/touch 2>/dev/null; then
    restart_kiosk
    echo "Listo. La pantalla táctil ya responde."
    exit 0
  fi
  if [ "$SECONDS" -ge "$deadline" ]; then
    echo "Aviso: el visualizador aún no responde tras 60 s. Espera un poco más o reinicia la Pi."
    exit 0
  fi
  sleep 3
done
