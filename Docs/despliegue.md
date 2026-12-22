# Instalar el piano en la Raspberry Pi

Esta guía lleva el proyecto del Mac a la Raspberry Pi, paso a paso y desde cero. Al final, la Pi
arranca sola en la pantalla táctil con «¿Quién va a tocar?», y cada vez que cambies algo en el Mac
basta con un comando para mandarlo a la Pi.

Qué hace cada pantalla está en [Modo táctil](modo_tactil.md). Esta guía trata solo de instalar y
actualizar.

## Cómo leer esta guía

Cada bloque de comandos dice dónde se escribe:

- **💻 En el Mac**: en la app **Terminal** del Mac (Aplicaciones → Utilidades → Terminal).
- **🍓 En la Pi**: también en la Terminal del Mac, pero **después de entrar en la Pi** con:

  ```
  ssh plv@pianoledvisualizer.local
  ```

  Sabrás que estás dentro porque la línea empieza por `plv@pianoledvisualizer`. Para volver al Mac,
  escribe `exit`.

Copia cada bloque entero, pégalo en la Terminal y pulsa Intro. Si un comando pide la contraseña,
es **la de la Pi** (la que elegiste al preparar la tarjeta). Al escribirla no se ve nada: es normal.

## Antes de empezar

- [ ] Raspberry Pi 4 con su alimentador oficial (USB-C).
- [ ] Pantalla táctil oficial de 7" ya conectada a la Pi (cable plano al conector «DISPLAY»).
- [ ] Tarjeta microSD de 16 GB o más y un lector de tarjetas para el Mac.
- [ ] El nombre y la contraseña de la Wi-Fi de casa.
- [ ] El piano Donner DDP-80 y su cable MIDI (ver [Conectar el piano](#conectar-el-piano)).
- [ ] En el Mac, la carpeta del proyecto (`~/Developer/Piano-LED`) con las
      canciones ya preparadas (ver [Preparar las canciones](#4-preparar-las-canciones-en-el-mac)).
- [ ] Una hora larga: la instalación del visualizador tarda bastante.

## 1. Preparar la tarjeta SD

En el Mac, descarga e instala **Raspberry Pi Imager** desde <https://www.raspberrypi.com/software/>.

1. Mete la tarjeta en el Mac y abre Raspberry Pi Imager.
2. **Dispositivo**: Raspberry Pi 4.
3. **Sistema operativo**: hace falta **Raspberry Pi OS Bookworm de 64 bits con escritorio**.
   - Las versiones nuevas de Imager ponen primero otra versión (Trixie). Bookworm está en
     «Raspberry Pi OS (other)» → **«Raspberry Pi OS (Legacy, 64-bit)»** (la que dice
     «Bookworm» y lleva escritorio, no la «Lite»).
4. **Almacenamiento**: la tarjeta SD.
5. Cuando pregunte si quieres **personalizar** el sistema, di que sí («Editar ajustes» o
   «Personalización», según la versión) y rellena:
   - **Nombre del equipo (hostname)**: `pianoledvisualizer`
   - **Usuario**: `plv`, y una **contraseña** que elijas tú. Que sea **fuerte**: nada de
     `raspberry` ni de algo fácil de adivinar, y de **10 caracteres o más**. Apúntala. Es lo
     que protege la Pi cuando crea su propia red Wi-Fi (ver [Nota de seguridad](#nota-de-seguridad)).
   - **Wi-Fi**: nombre y contraseña de la Wi-Fi de casa, y el país (ES).
   - **Zona horaria**: Europe/Madrid. Teclado: es.
   - **SSH**: actívalo, con **contraseña** («Usar autenticación por contraseña»).
6. Graba la tarjeta. Imager avisa de que se borrará todo lo que tenga: acepta.
7. Saca la tarjeta, métela en la Pi y enchúfala. El primer arranque tarda unos minutos.

Comprueba que el Mac ve la Pi (💻 En el Mac):

```
ssh plv@pianoledvisualizer.local
```

- La primera vez pregunta «Are you sure you want to continue connecting?». Escribe `yes` e Intro.
- Después pide la contraseña de la Pi.
- Si dice que no encuentra la Pi, ver [No encuentro la Pi](#no-encuentro-la-pi).

Ya dentro, comprueba que es Bookworm (🍓 En la Pi):

```
grep VERSION_CODENAME /etc/os-release
```

Tiene que decir `VERSION_CODENAME=bookworm`. Si dice `trixie`, vuelve al paso 3 y elige la
versión «Legacy».

## 2. Instalar el visualizador (instalador original)

El visualizador se instala con el instalador del proyecto original, de **onlaj**
([`autoinstall_bookworm.sh`](../autoinstall_bookworm.sh)). Ese instalador prepara todo lo que
hace falta en la Pi (librerías, luces, el servicio que arranca el visualizador) y **descarga la
versión original de onlaj**, sin el modo táctil. No pasa nada: en el
[primer despliegue](#5-el-primer-despliegue) se sustituye por la nuestra.

🍓 En la Pi:

```
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/onlaj/Piano-LED-Visualizer/db014b49d6477bc1904b1ee7d0883367ead865c5/autoinstall_bookworm.sh)"
```

- La dirección fija una versión concreta del **instalador** (la que se ha revisado), pero ese
  instalador sigue descargando el proyecto de onlaj **en su versión más reciente** (la rama
  `master`). Da igual: el despliegue lo sustituye por el nuestro.

- Tarda un buen rato (media hora o más). Deja que termine.
- Si ves algún «Command failed» suelto (por ejemplo con `rtpmidid`, que es para MIDI por red y
  aquí no se usa), no te preocupes mientras al final diga «Installation complete».
- Al acabar, **la Pi se reinicia sola** y la Terminal pierde la conexión: es lo esperado.
  Espera unos 5 minutos antes de seguir.

Después del reinicio, vuelve a entrar en la Pi (`ssh plv@pianoledvisualizer.local`) y pon la
carpeta del proyecto a nombre del usuario `plv` (🍓 En la Pi):

```
sudo chown -R plv:plv /home/Piano-LED-Visualizer
```

El instalador la deja a nombre del administrador (root), y así el despliegue desde el Mac no
podría copiar nada en ella. Solo hace falta una vez.

## 3. La llave SSH del Mac (solo una vez)

Sirve para que el Mac entre en la Pi sin pedir la contraseña cada vez. Sin ella, el despliegue
la pide varias veces seguidas.

💻 En el Mac, mira si ya tienes una llave:

```
ls ~/.ssh/id_ed25519.pub
```

Si dice «No such file or directory», crea una (pulsa Intro a las tres preguntas):

```
ssh-keygen -t ed25519
```

Y cópiala a la Pi (pide la contraseña de la Pi **por última vez**):

```
ssh-copy-id plv@pianoledvisualizer.local
```

Para comprobarlo, `ssh plv@pianoledvisualizer.local` ya no debería pedir contraseña.

## 4. Preparar las canciones en el Mac

Monta la carpeta de canciones que se va a copiar a la Pi (💻 En el Mac):

```
cd ~/Developer/Piano-LED
.venv/bin/python -m scripts.build_songs
```

Crea `_midi_library/deploy/Songs/` con los MIDI y su `catalog.json`. Más detalles en
[Regenerar el curso y la carpeta de canciones](modo_tactil.md#regenerar-el-curso-y-la-carpeta-de-canciones-en-el-mac).

## 5. El primer despliegue

El despliegue copia nuestro código y las canciones del Mac a la Pi y reinicia el visualizador.
No hace falta subir nada a GitHub: se copia tal como está en el Mac.

💻 En el Mac:

```
cd ~/Developer/Piano-LED
scripts/deploy/deploy.sh
```

Tiene que terminar con «Listo. La pantalla táctil ya responde.». Si se para antes, el mensaje
dice qué ha fallado (ver [Problemas frecuentes](#problemas-frecuentes)).

Hoy no hace falta instalar librerías de Python: nuestro proyecto usa las mismas que el de onlaj.
Si algún día cambia requirements.txt, añade `--install-deps` (necesita Internet en la Pi):

```
scripts/deploy/deploy.sh --install-deps
```

> **Crea el PIN de adulto cuanto antes.** Mientras no exista, cualquiera que abra la pantalla
> táctil podría crearlo. Sigue ya con el [paso 6](#6-instalar-el-kiosco) y, en cuanto la pantalla
> de la Pi muestre «crear el PIN» (paso 7), créalo.

Para ver qué haría sin hacer nada, añade `--dry-run`:

```
scripts/deploy/deploy.sh --dry-run
```

## 6. Instalar el kiosco

El «kiosco» hace que la Pi arranque directamente en la pantalla táctil, a pantalla completa, sin
cursor y sin que la pantalla se apague nunca.

🍓 En la Pi:

```
sudo /home/Piano-LED-Visualizer/scripts/kiosk/install_kiosk.sh
```

- Descarga lo que necesita (Chromium y `cage`), así que tarda unos minutos.
- Se puede repetir sin miedo: si ya está instalado, no cambia nada.
- Para ver qué haría sin tocar nada:
  `sudo /home/Piano-LED-Visualizer/scripts/kiosk/install_kiosk.sh --dry-run`

Después, reinicia la Pi:

```
sudo reboot
```

## 7. Primer encendido: comprobaciones

Tras el reinicio, espera uno o dos minutos y repasa la pantalla de la Pi:

- [ ] La primera vez, la pantalla pide **crear el PIN de adulto**: créalo ahora mismo, en la
      propia pantalla de la Pi, y apúntalo.
- [ ] Aparece **«¿Quién va a tocar?»** a pantalla completa.
- [ ] **El tacto funciona**: al tocar una tarjeta o un botón, responde.
- [ ] **No se ve la flecha del ratón.**
- [ ] **La pantalla no se apaga**: déjala 15 minutos sin tocar y sigue encendida.
- [ ] **Prueba con un ratón**: enchufa un ratón USB a la Pi y muévelo. Lo normal es que tampoco
      se vea la flecha. Si aparece, no pasa nada grave (desenchufa el ratón), pero apúntalo.
- [ ] Si la imagen sale **del revés**, ver [La pantalla sale del revés](#la-pantalla-sale-del-revés).

Si algo falla, estas órdenes dicen qué pasa (🍓 En la Pi):

```
systemctl status --no-pager plv-kiosk getty@tty1 visualizer
journalctl -u plv-kiosk -b --no-pager | tail -n 50
```

- `plv-kiosk` tiene que estar «active (running)» y `getty@tty1` «inactive (dead)» (el kiosco
  ocupa su lugar).
- `visualizer` tiene que estar «active (running)».
- Si quieres ayuda, copia lo que salga y pásaselo a Claude.

## La animación de arranque

Para ver la tira LED animada mientras la Pi arranca, en lugar de las pantallas de Raspberry Pi
(🍓 En la Pi; tarda alrededor de un minuto y se ve en el siguiente arranque):

```
sudo bash /home/Piano-LED-Visualizer/scripts/kiosk/install_splash.sh
sudo reboot
```

Hay que repetirlo si cambia algo en `scripts/kiosk/splash`. Con `--uninstall` vuelve el arranque
anterior.

## La pantalla sale del revés

Si la pantalla está montada al revés (o de lado), se le dice al kiosco que gire la imagen con
`PLV_ROTATE`: `180` le da la vuelta; `90` y `270` la giran un cuarto de vuelta (en el sentido de las
agujas del reloj).

🍓 En la Pi, abre el editor de ajustes del kiosco:

```
sudo systemctl edit plv-kiosk
```

Se abre un editor de texto. En el hueco que hay entre las líneas de comentario del principio,
escribe exactamente estas dos líneas:

```
[Service]
Environment=PLV_ROTATE=180
```

Guarda con **Ctrl+O** e Intro, y sal con **Ctrl+X**. Después reinicia el kiosco:

```
sudo systemctl restart plv-kiosk
```

Para quitarlo, vuelve a abrir `sudo systemctl edit plv-kiosk`, borra esas dos líneas, guarda y
reinicia el kiosco igual.

> **Por comprobar:** esto todavía no se ha probado en esta Pi. No sabemos aún si **el tacto gira
> junto con la imagen**; si tras girarla los toques caen en el sitio equivocado, avisa a Claude.

## Día a día

### Después de cambiar algo en el Mac

💻 En el Mac:

```
cd ~/Developer/Piano-LED
scripts/deploy/deploy.sh
```

Envía el código y las canciones y reinicia el visualizador. Cuando envía código, reinicia también
el kiosco (si el kiosco no está instalado, ese paso no hace nada). La pantalla de la Pi se queda un
momento en negro y vuelve sola.

Si cambian los archivos del propio kiosco (la carpeta `scripts/kiosk` o
`systemd/plv-kiosk.service`), además repite el [paso 6](#6-instalar-el-kiosco) en la Pi.

### Solo canciones

Si solo has cambiado canciones (por ejemplo, tras volver a ejecutar `scripts.build_songs`),
💻 En el Mac:

```
cd ~/Developer/Piano-LED
scripts/deploy/deploy.sh --no-code
```

> **Ojo con los niveles.** Al volver a copiar las canciones, **se deshacen los arreglos de nivel,
> título o género hechos en la pantalla** de la Pi (el despliegue guarda una copia
> `catalog.json.bak-FECHA`, pero no los vuelve a aplicar). Para no perderlos, apúntalos también en
> el archivo de correcciones: ver
> [Corregir un nivel equivocado](modo_tactil.md#corregir-un-nivel-equivocado).

Otras opciones de `scripts/deploy/deploy.sh` (todas se ven con `scripts/deploy/deploy.sh --help`).
Se escriben igual, 💻 En el Mac, después de `cd ~/Developer/Piano-LED`:

| Opción | Qué hace |
|---|---|
| `--no-code` | No envía el código (solo canciones) |
| `--no-songs` | No envía las canciones (solo código) |
| `--no-restart` | No reinicia el visualizador |
| `--dry-run` | Solo enseña lo que haría |
| `--install-deps` | Instala las librerías de Python de requirements.txt (necesita Internet en la Pi) |

### Prueba de fluidez

Para comprobar que la partitura se mueve con suavidad en la pantalla de la Pi, se usa la página
`/touch/banco`. Cómo leer los números está en
[Prueba de fluidez en la Pi](modo_tactil.md#prueba-de-fluidez-en-la-pi).

En modo kiosco la pantalla no tiene barra de direcciones, así que se le dice al kiosco que abra
esa página (🍓 En la Pi):

```
sudo systemctl set-environment PLV_URL=http://localhost/touch/banco
sudo systemctl restart plv-kiosk
```

La prueba usa la primera canción y dura 60 segundos. Al terminar, vuelve a la pantalla normal:

```
sudo systemctl unset-environment PLV_URL
sudo systemctl restart plv-kiosk
```

(Si se te olvida, al reiniciar la Pi vuelve sola a la pantalla normal.)

## Avisos importantes

- **Actualizar desde la Pi.** En **Administración → Sistema**, «Buscar actualización» descarga
  los cambios de **tu GitHub** (`ToniAREA/Piano-LED-Visualizer`, rama `master`), nunca del
  proyecto original de onlaj, y los instala tras el PIN; el programa se reinicia solo. La Pi
  mira si hay versión nueva al arrancar y una vez al día, pero **nunca instala sola**. El botón
  «Actualizar visualizador» de la web antigua (escondida, solo con el PIN) usa ese mismo
  mecanismo (ya no puede traer la versión original), aunque allí hay que reiniciar a mano. No hace falta ningún paso previo en
  la Pi: la dirección del repositorio va en el código y `git` se ejecuta como el dueño de la
  carpeta (`plv`).
  - Se conservan las canciones, `data/` (usuarios, progreso y PIN), los ajustes, los presets y
    las secuencias de luces (`config/sequences.xml`).
  - **Lo que envíes con `deploy.sh` sin haberlo subido a `master` se pierde en la siguiente
    actualización** (la Pi se pone exactamente igual que `master`). Sube primero a GitHub, o
    vuelve a ejecutar `deploy.sh` después.
  - La Pi tiene que haberse instalado con el instalador original (clon de `git`). Si la pantalla
    dice que «no puede actualizarse sola», sigue usando `deploy.sh`.
- **No copies `systemd/visualizer.service` del proyecto a `/lib/systemd/system`.** El servicio del
  visualizador ya lo instaló el instalador original y es el que hay que usar; ese archivo del
  proyecto es de onlaj y no está pensado para esta instalación.
- **`config/sequences.xml` no se copia.** Las secuencias de luces se guardan en la Pi desde la web
  y el despliegue no las toca. Si cambias ese archivo en el Mac, el cambio no llega a la Pi.
- **Cada despliegue con canciones deja una copia `catalog.json.bak-FECHA`** en la carpeta `Songs`
  de la Pi. No molestan, pero se acumulan. Para borrarlas a mano (🍓 En la Pi):

  ```
  ls /home/Piano-LED-Visualizer/Songs/catalog.json.bak-*
  sudo rm /home/Piano-LED-Visualizer/Songs/catalog.json.bak-*
  ```

  El primer comando las enseña; el segundo las borra (no se pueden recuperar).

## Problemas frecuentes

### No encuentro la Pi

El despliegue dice «No encuentro la Pi en plv@pianoledvisualizer.local», o `ssh` no conecta.

- ¿Está la Pi encendida? Espera un par de minutos tras enchufarla.
- ¿Están el Mac y la Pi en **la misma Wi-Fi**?
- Si **pidió la contraseña** y aun así falló: la contraseña era incorrecta. Vuelve a probar con
  `ssh plv@pianoledvisualizer.local` y escríbela con calma (no se ve al escribir).
- Si sale un aviso grande con «REMOTE HOST IDENTIFICATION HAS CHANGED» (pasa después de volver a
  grabar la tarjeta), borra la huella antigua y vuelve a entrar (💻 En el Mac):

  ```
  ssh-keygen -R pianoledvisualizer.local
  ```

  Después repite `ssh-copy-id plv@pianoledvisualizer.local` (paso 3).
- Si la Pi no consigue entrar en la Wi-Fi, el visualizador crea su propia red Wi-Fi llamada
  «PianoLEDVisualizer». Ver [wifi_setup.md](wifi_setup.md).

### Error de permisos al enviar el código

Si el despliegue se para diciendo que la carpeta «no es del usuario plv», o con «Permission
denied», es que falta el último paso del [paso 2](#2-instalar-el-visualizador-instalador-original).
El propio mensaje dice qué hacer (🍓 En la Pi):

```
sudo chown -R plv:plv /home/Piano-LED-Visualizer
```

Y vuelve a lanzar `scripts/deploy/deploy.sh` desde el Mac.

Cuando el despliegue se para, dice en qué paso:

| Código | Qué falló |
|---|---|
| 2 | No encuentra la Pi, o falta `rsync` en ella |
| 3 | La carpeta no es de `plv`, o copiar el código |
| 4 | Instalar dependencias (`--install-deps`) |
| 5 | Copiar las canciones |
| 6 | Reiniciar el visualizador |

Si un paso falla, no se hacen los siguientes ni se reinicia nada a medias.

### La pantalla se queda negra

- Espera dos o tres minutos: el kiosco espera a que el visualizador esté listo (hasta 3 minutos).
- Comprueba el cable plano de la pantalla y que la Pi tenga su alimentador oficial.
- Mira qué pasa con las órdenes de [Primer encendido](#7-primer-encendido-comprobaciones).
- Prueba a reiniciar solo el kiosco (🍓 En la Pi):

  ```
  sudo systemctl restart plv-kiosk
  ```

- Si el visualizador no está «active (running)», reinícialo:

  ```
  sudo systemctl restart visualizer
  ```

### Salir del modo kiosco

Para parar el kiosco **hasta el siguiente reinicio** (🍓 En la Pi):

```
sudo systemctl stop plv-kiosk
```

La pantalla se queda en negro: es normal. El visualizador sigue funcionando y la web se puede
abrir desde otro aparato.

Para **quitarlo del todo** (deshace lo que cambió la instalación; el visualizador y las canciones
siguen ahí) y reiniciar:

```
sudo /home/Piano-LED-Visualizer/scripts/kiosk/install_kiosk.sh --uninstall
sudo reboot
```

Para volver a ponerlo, repite el [paso 6](#6-instalar-el-kiosco).

### Volver a una versión anterior

Si tras un despliegue algo va peor, se puede mandar a la Pi una versión anterior (💻 En el Mac):

```
cd ~/Developer/Piano-LED
git log --oneline -n 20
```

Elige la línea de la versión buena y copia el código del principio (por ejemplo `507c33b`). Luego:

```
git checkout 507c33b
scripts/deploy/deploy.sh --no-songs
```

Y **vuelve siempre** a la versión actual en el Mac cuando termines (el `-` significa «la de
antes»):

```
git checkout -
```

- **Cuidado con los datos:** una versión antigua puede no entender los datos que ya escribió en la
  Pi una versión más nueva (usuarios, progreso, ajustes). Vuelve atrás solo para salir de un apuro
  y, en cuanto puedas, despliega otra vez la versión actual.
- Solo sirven versiones que ya tengan `scripts/deploy/deploy.sh` (de la fase 5 en adelante).
- El despliegue nunca borra en la Pi: los archivos nuevos de versiones posteriores se quedan
  allí, sin molestar.
- Si `git checkout` se queja de cambios sin guardar, no fuerces nada y pide ayuda.

### He olvidado el PIN

Se borra el PIN por SSH y la pantalla pide uno nuevo. Los pasos están en
[He olvidado el PIN](modo_tactil.md#he-olvidado-el-pin).

### Conectar el piano

El Donner DDP-80 se conecta a uno de los puertos USB de la Pi. Según lo que tenga el piano detrás:

- **Puerto USB** (cuadrado, «USB to Host» o «USB MIDI»): un cable USB normal de impresora
  (USB-A a USB-B), del piano a la Pi.
- **Conector MIDI redondo de 5 pines** («MIDI OUT»): un **adaptador MIDI a USB**. Su clavija
  que va al «MIDI OUT» del piano suele estar marcada como «IN» (porque *entra* en el adaptador).
  Si no funciona, prueba la otra clavija.

Para ver si la Pi lo reconoce (🍓 En la Pi), con el piano encendido:

```
aconnect -l
```

Tiene que salir una línea con el nombre del piano o del adaptador (además de «System» y
«Midi Through»). Si no sale, cambia de cable o de puerto USB.

Normalmente el visualizador elige el piano solo. Si las luces no reaccionan al tocar, en la web
completa abre la página de puertos (Ports) y elige el piano como «Puerto del piano».

## Lo que nunca se toca

El despliegue y el kiosco **nunca borran nada** en la Pi, y el código nunca pisa:

- los **usuarios**, sus temas, avatares, favoritas, puntuaciones y progreso del curso;
- el **PIN** de adulto;
- las **canciones subidas** desde la pantalla o el móvil (salvo que una canción subida se llame
  igual que una del Mac);
- los **ajustes** del visualizador (luces, puertos, secuencias).

Lo único que se reemplaza al enviar canciones es `Songs/catalog.json` (con copia, ver
[Solo canciones](#solo-canciones)).

## Nota de seguridad

- **La contraseña de la Pi es lo que la protege.** Si la Pi no consigue entrar en la Wi-Fi de casa,
  crea su propia red Wi-Fi («PianoLEDVisualizer»), cuya contraseña es la de fábrica
  (`visualizer`, publicada en [wifi_setup.md](wifi_setup.md)): cualquiera que esté cerca puede
  conectarse a ella. Por eso la contraseña del usuario `plv` tiene que ser fuerte (paso 1): con ella se entra
  en la Pi por SSH.
- El instalador original deja la carpeta del proyecto (`/home/Piano-LED-Visualizer`) con permiso de
  escritura para todos los usuarios de la Pi. Tras el `chown` del paso 2 la carpeta es de `plv`. En
  una Pi de casa, con un solo usuario y sin acceso desde Internet, es aceptable.
- Como la carpeta es de `plv`, la actualización ejecuta `git` como `plv` (no como
  administrador): así `git` no la rechaza por ser de otro dueño («dubious ownership») y los
  archivos nuevos siguen siendo de `plv`, de modo que `deploy.sh` puede seguir enviándolos.
