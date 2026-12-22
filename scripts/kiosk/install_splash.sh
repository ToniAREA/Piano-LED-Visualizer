#!/usr/bin/env bash
# Piano LED Visualizer — animación de arranque (Plymouth) en lugar de la de Raspberry Pi.
#
# Qué hace (se puede repetir):
#   1. copia el tema de scripts/kiosk/splash a /usr/share/plymouth/themes/piano-led
#   2. lo elige en /etc/plymouth/plymouthd.conf
#   3. mantiene la animación hasta que la pantalla táctil responde (máx. 60 s)
#   4. config.txt: disable_splash=1 (sin el cuadro de colores)
#   5. cmdline.txt: sin logotipo, sin cursor y sin mensajes del núcleo
#   6. Chromium abre con el color de la app
#   7. initramfs: lleva la animación y enciende la pantalla desde el principio (si su
#      controlador se carga más tarde, el panel pierde la señal y puede dar destellos)
# Los originales quedan en /var/lib/plv-splash; --uninstall deshace los cambios.
set -euo pipefail
set -f  # sin comodines: las palabras de cmdline.txt se recorren tal cual

usage() {
  cat <<'EOF'
Uso: sudo install_splash.sh [--uninstall] [--dry-run] [--root RAIZ] [--help]

Pone la imagen de Piano LED como pantalla de arranque de la Raspberry Pi.

  --uninstall   Vuelve a la pantalla de arranque anterior
  --dry-run     Sólo muestra lo que haría, sin cambiar nada
  --root RAIZ   Raíz del sistema a modificar (por defecto /; útil para pruebas)
EOF
}

ROOT="/"; DRY_RUN=0; UNINSTALL=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --root) [ -n "${2:-}" ] || { echo "Falta el valor de --root" >&2; exit 2; }; ROOT="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; usage >&2; exit 2 ;;
  esac
done

R="${ROOT%/}"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/splash"
THEME_DIR="$R/usr/share/plymouth/themes/piano-led"
CONF="$R/etc/plymouth/plymouthd.conf"
DROPIN="$R/etc/systemd/system/plymouth-quit.service.d/plv-splash.conf"
STATE="$R/var/lib/plv-splash"
BOOT="$R/boot/firmware"
[ -f "$BOOT/cmdline.txt" ] || BOOT="$R/boot"
WORDS="logo.nologo vt.global_cursor_default=0 loglevel=3"
POLICY="$R/etc/chromium/policies/managed/piano-led.json"
MODULES="$R/etc/initramfs-tools/modules"
PANEL="i2c-brcmstb i2c-bcm2835 i2c-mux-pinctrl rpi-panel-attiny-regulator tc358762 panel-simple vc4"
FILES="show_splash.py arranque.png piano-led.plymouth piano-led.script"
for n in 0 1 2; do for m in 0 1 2 3 4 5 6 7 8 9; do
  if [ "$n$m" -le 27 ]; then FILES="$FILES luz-$n$m.png"; fi
done; done
MODMARK="# Piano LED: pantalla encendida desde el principio"
MODEND="# Piano LED: fin"
MARK="# Piano LED: sin cuadro de colores al arrancar"

if [ "$DRY_RUN" -eq 0 ] && [ -z "$R" ] && [ "$(id -u)" -ne 0 ]; then
  echo "Hay que ejecutarlo como administrador: sudo $0" >&2
  exit 1
fi

run() { echo "+ $*"; if [ "$DRY_RUN" -eq 0 ]; then "$@"; fi; }

# Escritura segura (la partición de arranque es FAT): fichero nuevo, sync y mv.
put() {  # put DESTINO CONTENIDO
  if [ -f "$1" ] && [ "$(cat "$1")" = "$2" ]; then echo "  $1 ya está al día"; return 0; fi
  echo "+ escribir $1"
  [ "$DRY_RUN" -eq 0 ] || return 0
  mkdir -p "$(dirname "$1")"
  printf '%s\n' "$2" > "$1.plv-new"
  sync
  mv -f "$1.plv-new" "$1"
}

has_word() { case " $1 " in *" $2 "*) return 0 ;; esac; return 1; }

rebuild() {
  if [ -n "$R" ]; then echo "  (--root: no se rehace el initramfs)"; return 0; fi
  run systemctl daemon-reload
  run update-initramfs -u
}

install_splash() {
  local f line added="" w conf
  for f in $FILES; do
    [ -s "$SRC/$f" ] || { echo "No encuentro $SRC/$f" >&2; exit 1; }
  done
  [ -f "$BOOT/cmdline.txt" ] && [ -f "$BOOT/config.txt" ] || {
    echo "No encuentro cmdline.txt y config.txt en $BOOT" >&2; exit 1; }
  if [ -z "$R" ] && ! command -v plymouthd >/dev/null 2>&1 && [ ! -x /usr/sbin/plymouthd ]; then
    echo "Falta Plymouth: sudo apt-get install -y plymouth" >&2; exit 1
  fi

  # Originales: sólo la primera vez.
  if [ ! -d "$STATE" ]; then
    run mkdir -p "$STATE"
    run cp "$BOOT/cmdline.txt" "$BOOT/config.txt" "$STATE/"
    if [ -f "$CONF" ]; then run cp "$CONF" "$STATE/"; fi
  fi

  run mkdir -p "$THEME_DIR"
  for f in $FILES; do
    run install -m 644 "$SRC/$f" "$THEME_DIR/$f"
  done

  put "$CONF" "[Daemon]
Theme=piano-led
ShowDelay=0"

  # shellcheck disable=SC2016  # $i lo expande el bash del servicio
  put "$DROPIN" '# Lo instala scripts/kiosk/install_splash.sh: la imagen de arranque sigue
# hasta que la pantalla táctil responde (o 60 s). Mientras, se leen los programas del
# kiosco para que se abran antes.
[Service]
TimeoutStartSec=110
ExecStartPre=-/usr/bin/timeout 25 /usr/bin/nice -n 10 /usr/bin/python3 /usr/share/plymouth/themes/piano-led/show_splash.py --preload
ExecStartPre=-/usr/bin/timeout 60 /bin/sh -c "until curl -fs -m 2 -o /dev/null http://localhost/touch; do sleep 0.5; done"
ExecStart=
ExecStart=-/usr/bin/plymouth quit --retain-splash'

  # Chromium abre su ventana con el color de la app, no en gris.
  put "$POLICY" '{"BrowserThemeColor": "#0f1218"}'

  conf="$(cat "$BOOT/config.txt")"
  if ! printf '%s\n' "$conf" | grep -q '^disable_splash=1'; then
    put "$BOOT/config.txt" "$conf

[all]
$MARK
disable_splash=1"
  fi

  line="$(head -n1 "$BOOT/cmdline.txt")"
  for w in $WORDS; do
    if ! has_word "$line" "$w"; then line="$line $w"; added="$added $w"; fi
  done
  if [ -n "$added" ]; then
    put "$BOOT/cmdline.txt" "$line"
    if [ "$DRY_RUN" -eq 0 ]; then printf '%s\n' "$added" >> "$STATE/added_words"; fi
  fi

  # Si a un núcleo le falta alguno de estos módulos, initramfs-tools lo pasa por alto.
  if [ -f "$MODULES" ] && ! grep -qxF "$MODMARK" "$MODULES"; then
    put "$MODULES" "$(cat "$MODULES"; echo "$MODMARK"; for w in $PANEL; do echo "$w"; done; echo "$MODEND")"
  fi
  rebuild
  echo "Listo. Se verá en el próximo arranque (sudo reboot)."
}

uninstall_splash() {
  local line out="" w added=""
  if [ ! -d "$STATE" ]; then echo "La imagen de arranque no está instalada."; return 0; fi
  if [ -f "$STATE/plymouthd.conf" ]; then put "$CONF" "$(cat "$STATE/plymouthd.conf")"; else run rm -f "$CONF"; fi
  run rm -f "$DROPIN" "$POLICY"
  run rm -rf "$THEME_DIR"
  # Sólo se quita lo añadido: otros cambios posteriores en estos ficheros se conservan.
  if grep -qxF "$MARK" "$BOOT/config.txt"; then
    put "$BOOT/config.txt" "$(awk -v m="$MARK" '
      { l[NR]=$0 } $0==m { k=NR }
      END { for (i=1;i<=NR;i++) if (i<k-2 || i>k+1) print l[i] }' "$BOOT/config.txt")"
  fi
  if [ -f "$MODULES" ] && grep -qxF "$MODMARK" "$MODULES"; then
    put "$MODULES" "$(awk -v a="$MODMARK" -v b="$MODEND" '$0==a {s=1} !s {print} $0==b {s=0}' "$MODULES")"
  fi
  if [ -f "$STATE/added_words" ]; then added="$(tr '\n' ' ' < "$STATE/added_words")"; fi
  line="$(head -n1 "$BOOT/cmdline.txt")"
  for w in $line; do has_word "$added" "$w" || out="$out $w"; done
  put "$BOOT/cmdline.txt" "${out# }"
  run rm -rf "$STATE"
  rebuild
  echo "Pantalla de arranque anterior restaurada (sudo reboot para verla)."
}

if [ "$UNINSTALL" -eq 1 ]; then uninstall_splash; else install_splash; fi
