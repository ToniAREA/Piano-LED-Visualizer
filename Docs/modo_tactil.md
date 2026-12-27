# Modo táctil (pantalla de 7")

Interfaz para la pantalla táctil oficial de Raspberry Pi (800×480): elegir quién toca,
catálogo de canciones, «Mi perfil» (tema y avatar) y gestión de usuarios protegida con PIN.

## Abrir la interfaz

Con el visualizador en marcha, abre en el navegador:

```
http://<ip-de-la-pi>/touch
```

(En desarrollo: `http://localhost:5001/touch`.)

- **Primer arranque**: si aún no hay PIN, la pantalla pide crearlo (4 a 8 números) antes
  de nada. Sin PIN, todas las acciones de adulto están bloqueadas.
- **¿Quién va a tocar?**: toca tu tarjeta para entrar en tus canciones. «+ Nuevo» y
  «Ajustes» piden el PIN.
- **Canciones de <nombre>** (sin PIN): pestañas «Mis favoritas», «Todas» y «Curso» (solo
  si hay lecciones), filtros de género, nivel y manos, y «Buscar…» con el teclado de la
  pantalla. El botón de las rayas con la flecha cambia el orden: por nivel, de la A a la Z o
  las últimas añadidas primero (se recuerda para cada usuario; el Curso sigue su propio orden). ♡/♥ marca una favorita; tocar la tarjeta abre la canción. El avatar de la
  cabecera abre «Mi perfil».
- **Mi perfil** (sin PIN): 6 temas (Noche, Océano, Bosque, Atardecer, Violeta y Clásico)
  y 20 avatares (instrumentos y símbolos). Cada usuario cambia solo los suyos.
- **⚙ Ajustes** (con PIN): abre el menú «Administración» (usuarios, luces,
  canciones, tira LED, MIDI, red y sistema), con «Cambiar PIN» y «Salir de administración». Ver
  [Administración](#administración).

## Administración

Zona de adultos de la pantalla: usuarios, luces, canciones, tira LED,
MIDI, red y sistema. Los niños no pueden entrar sin el PIN.

### Cómo entrar y salir

1. En «¿Quién va a tocar?», toca el ⚙ (Ajustes).
2. Escribe el PIN.
3. Aparece el menú «Administración» con siete botones grandes: **Usuarios**,
   **Luces**, **Canciones**, **Tira LED**, **MIDI**, **Red** y **Sistema**. Abajo hay «Cambiar PIN» y
   «Salir de administración».

La sesión de adulto caduca tras **10 minutos sin usarla**. Si caduca con una página abierta, la
siguiente acción vuelve a pedir el PIN. Para cerrarla antes, toca **Salir de administración** (o la
flecha ← del menú). Al reiniciar el programa o la Pi la sesión también se cierra: ⚙ vuelve a pedir
el PIN.

### Colores de manos

Están dentro de **Luces**, en «Color de cada mano».

Cada usuario tiene su color para la mano izquierda y otro para la derecha. Toca el círculo
de «Izquierda» o «Derecha» de ese usuario y elige un color de la paleta.

- El color es **por usuario** y vale para **todas sus canciones**, también las que se añadan
  después.
- Los niños **no pueden cambiarlo**: es a propósito, para que la pantalla y las luces no se
  desconfiguren. Solo se cambia aquí, con el PIN.
- Si eliges el mismo color para las dos manos, la pantalla lo avisa.
- El cambio se aplica **la próxima vez que se abre una canción**.

### Luces

- **Brillo**: un solo control para las teclas y las animaciones, de 5 % a 100 % (− y + de 5 en 5). La tira
  está cerca de los ojos: el 100 % es solo el 20 % de lo que pueden dar las luces. Ese tope es fijo
  (`MAX_OUTPUT` en `lib/ledstrip.py`), no hay ajuste que lo cambie.
- **Color de cada mano**: los colores de cada usuario al practicar (ver «Colores de manos»).
- **Color al tocar libremente**: el de las teclas cuando no hay ninguna canción. «Arcoíris» es el último
  círculo. Al elegirlo se para cualquier animación.
- **Al soltar la tecla**: **Normal** o **Se desvanece** (la luz se apaga poco a poco).
- Las **animaciones** están en un solo sitio: el botón **Luces** de la pantalla de inicio.
- **Apagar luces**: para las animaciones y apaga la tira. Si tienes configurada la luz de fondo,
  esa **sigue encendida**.

### Canciones

Lista de todas las canciones, con «Buscar…» (teclado de la pantalla) y filtro por género.

- **Editar**: cambia el **título** (el teclado tiene una tecla «123» con números y signos), el
  **género**, el **nivel**, las **manos** (una o dos), **Curso** o **Repertorio** y, si es del
  curso, el número de **lección**. Se guarda con «Guardar».
- **Borrar**: quita la canción **y también las puntuaciones, las favoritas y el progreso del curso
  de todos los usuarios** en esa canción. **No se puede deshacer.** Una canción que se está tocando en ese momento no se puede borrar.
- **Subir canciones** se hace desde un móvil, una tablet o un ordenador (la pantalla no lo ofrece,
  porque abriría el explorador de archivos del sistema): toca **Móvil u ordenador** y apunta con la
  cámara al **código QR**. Ver «Biblioteca desde el ordenador». Solo archivos **`.mid`**, de **5 MB
  como máximo**; el nombre no puede llevar `& # % + ' "`.
- Las canciones nuevas salen como **«Sin clasificar»** hasta que las edites.

### Sistema

- **Buscar actualización / Instalar la versión nueva**: las actualizaciones vienen siempre de
  **tu GitHub** (`ToniAREA/Piano-LED-Visualizer`, rama `master`), nunca del proyecto original.
  La Pi mira sola si hay algo nuevo al arrancar y una vez al día; si lo hay, la tarjeta
  **Sistema** del menú de Administración muestra «Versión nueva» y este botón cambia a
  «Instalar la versión nueva». Al instalar, la Pi descarga los cambios, instala lo que
  necesiten y **reinicia el programa sola**; la pantalla vuelve a «¿Quién va a tocar?».
  **Nunca se instala sola** (para no reiniciar en mitad de una práctica). No se tocan las
  canciones, los usuarios y su progreso, el PIN, los ajustes, los presets ni las secuencias de
  luces. Las canciones nuevas siguen llegando con `deploy.sh` desde el Mac.
- **Reiniciar el programa**: para cuando algo parezca atascado (luces o pantalla que no
  responden). Tarda **menos de un minuto**.
- **Reiniciar la Pi**: si lo anterior no lo arregla. Tarda **un par de minutos**.
- **Apagar la Pi**: antes de desenchufar el piano de la corriente. Espera a que la luz verde
  de la Pi **deje de parpadear** y entonces ya puedes desenchufarla. Para volver a encenderla hay
  que desenchufarla y enchufarla otra vez.

Cada botón pide confirmación. Si algo falla, un mensaje lo dice en pantalla.

### Tira LED

Cómo está montada la tira: sentido de la tira, **alineado con las teclas** (automático, con
asistente paso a paso, y ajustes por tecla), pin de datos,
consumo estimado y «Limpiar la tira». Cada ajuste lleva debajo una línea que explica para qué
sirve. Los cambios se aplican al momento; si el programa rechaza un valor, la pantalla avisa y
vuelve a mostrar el valor real.

**Probar la tira** (en «Tamaño y posición») pasa una ola de luz de un lado a otro, acelerando y frenando
y cambiando de color en cada pasada, para ver todas las luces y todos los colores. Se para sola en menos
de un minuto o al salir de la página.

### MIDI

Los puertos MIDI que ve la Pi (entrada, salida y reproducción), el **modo** y el botón «Reiniciar
conexión por red (RTP-MIDI)». Las listas largas tienen scroll propio.

### Red

Para conectar la Pi al Wi-Fi de casa sin ordenador: «Redes que veo» (toca una y escribe la clave
con el teclado de la pantalla), «Desconectar y crear punto de acceso», nombre de la Pi en la red y
clave del punto de acceso. En el Mac, donde no hay Wi-Fi gestionable, la pantalla dice «no
disponible» en lugar de fallar.

### Luces avanzadas («Más opciones»)

En **Luces**, el botón «Más opciones» abre lo que casi nunca hace falta, en cinco pestañas: **Color**
(zonas, escala…), **Al pulsar**, **Fondo y lados** (luz de fondo y luces de los lados), **Sin tocar** (la
animación de cuando nadie toca, sus horarios y el ahorro de pantalla) y **Presets**.

### Sistema

La pantalla Sistema tiene cuatro pestañas:

- **Acciones**: buscar e instalar actualización, reiniciar el programa, reiniciar la Pi o
  apagarla (ver más abajo).
- **Estado**: versión, temperatura y uso de la Pi, hora y zona horaria.
- **Registros**: las últimas líneas del registro, con scroll, para cuando algo falla.
- **Ajustes**: zona horaria, pantalla LCD (encendida y tipo), «Volver a los ajustes de fábrica»
  (pide confirmación; no toca canciones, usuarios, PIN ni Wi-Fi) y el botón «Web antigua».

### La web antigua está escondida

La interfaz web original ya **no se ve**: la dirección del piano (`/`) abre siempre estas pantallas. Para los
niños, cualquier otra dirección suya (`/home`,
`/songs`…) sin sesión de adulto vuelve a «¿Quién va a tocar?» (o a crear el PIN si aún no hay).
Solo se llega desde **Administración → Sistema → Ajustes → Web antigua → Abrir**, con el PIN. Allí
solo quedan lo que no está en la pantalla táctil: **grabar, metrónomo, secuencias**, importar y
exportar presets, y la dirección de la herramienta de práctica externa.

Para volver, toca el botón **«← Modo táctil»** de la esquina inferior derecha: cierra la sesión
de adulto y vuelve a «¿Quién va a tocar?».

## Catálogo de canciones (`Songs/catalog.json`)

El catálogo lista **todos** los `.mid` de `Songs/` (salvo los que llevan `_#` en el nombre).
`Songs/catalog.json` es opcional y añade la ficha de cada canción. No se sube al repositorio.

```json
{
  "version": 1,
  "songs": [
    {
      "file": "fur_elise.mid",
      "title": "Für Elise",
      "composer": "Ludwig van Beethoven",
      "genre": "Clásica",
      "level": 3,
      "hands": 2,
      "duration": 175,
      "section": "repertorio",
      "source": "Mutopia Project",
      "license": "Dominio público"
    },
    {
      "file": "leccion_01.mid",
      "title": "Posición de Do",
      "genre": "Tradicional e infantil",
      "level": 1,
      "hands": 1,
      "section": "curso",
      "lesson": 1
    }
  ]
}
```

| Campo | Valores | Si falta o no es válido |
|---|---|---|
| `file` | nombre exacto del archivo dentro de `Songs/` (obligatorio) | la entrada se ignora |
| `title` | texto | nombre del archivo sin `.mid` y con `_` → espacio |
| `composer` | texto (compositor o artista) | vacío |
| `genre` | `Tradicional e infantil`, `Clásica`, `Navidad`, `Misterio`, `Dibujos y películas`, `Actualidad y pop` o `Sin clasificar` | `Sin clasificar` |
| `level` | entero de 1 a 5 (estrellas) | sin nivel |
| `hands` | `1` (una mano) o `2` (dos manos) | sin indicar |
| `duration` | segundos (entero) | sin indicar |
| `section` | `curso` (lecciones) o `repertorio` | `repertorio` |
| `lesson` | número de lección (entero ≥ 1), para `section: "curso"` | sin número |
| `source`, `license` | texto (de dónde sale y con qué licencia) | vacío |

- Un `.mid` sin entrada aparece igual, con el título sacado del nombre y «Sin clasificar».
- Una entrada cuyo archivo ya no existe se ignora.
- Un JSON roto o un valor inválido (p. ej. `"level": 9`) no rompe nada: se escribe un aviso
  en el registro del visualizador y ese campo toma el valor de la última columna.
- Orden en pantalla: primero el curso (por lección), luego el repertorio, por nivel y título.
- Favoritas, puntuaciones y progreso del curso se guardan por usuario con el nombre del archivo.
  Si **renombras desde la pantalla de administración o desde la interfaz antigua**, todo eso se
  conserva. Solo se pierde (♥, récord y progreso del curso) si cambias el nombre de un `.mid` en
  la biblioteca y reconstruyes la carpeta.

## Curso y biblioteca

### El curso

El curso tiene **24 lecciones en 6 bloques**, de la más sencilla a las piezas:

| Bloque | Lecciones | Contenido |
|---|---|---|
| 1 | 1–4 | Posición de Do |
| 2 | 5–8 | Las dos manos |
| 3 | 9–12 | Escalas |
| 4 | 13–16 | Acordes |
| 5 | 17–20 | Arpegios y agilidad |
| 6 | 21–24 | Piezas: Estrellita, Martinillo, Oda a la alegría y Minueto en Sol |

Salen en la pestaña **«Curso»** del catálogo, por orden de lección.

- **Lección superada (✓)**: se toca **entera, con todas sus manos**, en **«Esperar mis notas»** y
  con **2 estrellas o más**. Practicar por partes (tramo) o con una sola mano **no cuenta**.
  Las lecciones de una sola mano (1, 2, 4 y 9) se superan con «Derecha» o con «Ambas».
- Las estrellas que se ven son **las mejores de ese usuario**. **2 estrellas equivalen a unas
  8 notas acertadas de cada 10** (3 estrellas, 95 % o más).
- **Nada se bloquea**: se puede abrir cualquier lección en cualquier momento.
- **«Siguiente»** marca la primera lección que aún no está superada.
- El progreso es **de cada usuario**: lo que supera uno no lo marca a los demás.

### Regenerar el curso y la carpeta de canciones (en el Mac)

Desde la carpeta del proyecto:

```
cd ~/Developer/Piano-LED
.venv/bin/python -m scripts.course.generate_course
.venv/bin/python -m scripts.library.generate_library
.venv/bin/python -m scripts.build_songs
```

- El primero crea las lecciones en `_midi_library/course/`.
- El segundo crea la biblioteca variada en `_midi_library/extra/`: arreglos propios de villancicos,
  misterio y clásicos fáciles (`scripts/library/arrangements.py`) y partituras libres de
  [Mutopia](https://www.mutopiaproject.org) (`scripts/library/mutopia.py`). La primera vez las
  descarga; con `--only-own` solo hace los arreglos propios, sin internet.
- El tercero monta `_midi_library/deploy/Songs/`: los MIDI y su `catalog.json`.
- Se pueden repetir las veces que haga falta.
- Los MIDI **nunca se suben a GitHub**: `_midi_library/` está en `.gitignore`.
- Cómo copiar esa carpeta a la Pi se explica en la guía de instalación en la Pi
  ([Docs/despliegue.md](despliegue.md), apartado [Solo canciones](despliegue.md#solo-canciones)).

### Corregir un nivel equivocado

- **En la pantalla**: «Canciones» de la administración → **Editar** → cambia el **nivel** y
  «Guardar» (ver [Canciones](#canciones)).
- **Al reconstruir la carpeta**: pasa un archivo de correcciones con `--overrides`. Es un JSON con
  el nombre del `.mid` y los campos que cambian. Guárdalo en `_midi_library/correcciones.json`
  (esa carpeta no se sube a GitHub):

  ```
  .venv/bin/python -m scripts.build_songs --overrides _midi_library/correcciones.json
  ```

  ```json
  {"archivo.mid": {"level": 2}}
  ```

- **Aviso**: si vuelves a copiar la carpeta a la Pi, **se deshacen los arreglos de nivel hechos en
  la pantalla**. Para que no se pierdan, anota también cada arreglo en el archivo de correcciones.

## Practicar

Al tocar una canción del catálogo se abre la pantalla de práctica. Primero se preparan las
opciones y después se toca.

### Antes de empezar

- **Mano**: Derecha, Izquierda o Ambas.
- **Modo**:
  - **Esperar mis notas**: la canción se detiene hasta que pulsas la tecla correcta. Es el modo
    para aprender.
  - **Seguir el ritmo**: la canción avanza sola y tú tocas al compás.
  - **Escuchar**: el piano toca la canción para que la oigas.
- **Velocidad**: botones − y + (de 10 en 10, entre 10 % y 200 %). Para aprender, empieza despacio.
- **Tramo**: dice qué parte se toca. Se marca con las banderitas mientras suena (ver abajo).
  - **Toda la canción** quita el tramo.
  - **Bucle** repite sin parar el tramo marcado. La canción entera no se repite sola: al acabar
    sale el resumen.
- **Ayudas**:
  - **Notas falladas**: si pulsas una tecla equivocada, se enciende en rojo.
  - **Notas siguientes**: las notas que vienen aparecen poco a poco, en la pantalla y en la tira, con el
    color de su mano pero más suaves. Las de ahora se ven a plena luz.
  - **Nombres de notas**: Do, Re, Mi… escritos dentro de cada nota de la partitura.
- **▶ EMPEZAR** arranca la canción.

La mano, el modo, las notas falladas, las notas siguientes y los nombres de notas se guardan para cada
usuario y valen para **todas las canciones**: se eligen una vez. La velocidad y el tramo son de cada
canción. Si una canción no tiene notas para la mano elegida, esa vez se abre con «Ambas».

Mientras suena la canción:

- **Moverse**: arrastra la partitura con el dedo hacia atrás o hacia delante. La música se calla y
  sigue desde donde la sueltes. Para saltos largos, toca o arrastra la barra fina que hay debajo
  del teclado: es la canción entera.
- **Repetir un trozo**: lleva el principio del trozo a la línea y pulsa la banderita **Inicio**.
  Lleva el final a la línea y pulsa **Fin**: el trozo se repite sin parar. Las dos banderitas se ven
  en la partitura y el trozo queda marcado en la barra. Para cambiar una, vuelve a marcarla en otro
  sitio. **Quitar** borra las dos.

Mientras tocas, la partitura ocupa toda la pantalla y las notas salen lo más grandes que permite la
canción. **Toca una vez la pantalla** para ver los botones (parar, velocidad, banderitas…), que tapan el
teclado y no la partitura. Se van solos a los 2 segundos sin tocarlos, o con otro toque.

### Música: el piano toca solo

En la pantalla de inicio, el botón **Música** abre el reproductor. Elige **Todas**, un género o una de
tus listas y toca **Reproducir**: el piano las toca una tras otra. Abajo están pausa, anterior,
siguiente, **aleatorio**, **repetir** y el volumen. Para hacer una lista, toca **+** en una canción. Las
listas son de todos los usuarios. La música sigue al salir de esa pantalla (también con las luces de
ambiente) y se para cuando alguien abre una canción para practicar.

### Una tablet como pantalla

Desde un móvil, tablet u ordenador, la biblioteca tiene el botón **Tocar aquí** (y **Tocar esta canción
aquí** al elegir una): se abren las mismas pantallas del piano en ese aparato, sin PIN. Usa una sola
pantalla a la vez para practicar: el piano solo puede llevar una canción.

### Brillo de la pantalla

Desliza un dedo hacia arriba para subir el brillo y hacia abajo para bajarlo, también encima de la
partitura. Sale un indicador con un sol. En las listas que se desplazan (canciones, por ejemplo) el
gesto mueve la lista: hazlo en la parte de arriba. Solo funciona en la pantalla de la Pi.

### Mientras tocas

- **Partitura**: dos pentagramas (clave de sol y clave de fa) que se desplazan de derecha a
  izquierda. Las claves se quedan fijas a la izquierda. Toca cada nota cuando llegue a la **línea
  de lectura**. Las notas tienen el color de su mano, igual que las luces; las que aciertas se
  ponen en verde y las que fallas en rojo.
- **Mini-teclado** debajo, para ver qué teclas hay que pulsar.
- **Cuánto queda**: la línea fina entre la partitura y el teclado se va llenando, y entre las dos claves
  salen el minuto por el que vas y lo que dura la canción.
- **Botones** (salen al tocar la pantalla una vez): **■ Parar**, **←** (para y vuelve a los ajustes de la canción),
  velocidad (− y +), progreso, puntos y **combo** (aciertos seguidos).
- Si la partitura no se puede dibujar, la pantalla avisa y puedes seguir con las luces del piano.

### Al terminar

Sale un resumen con hasta 3 estrellas, los puntos, las notas acertadas y los fallos, y a veces
«¡Nuevo récord!». Debajo, las estadísticas: el acierto (y el de la última vez), tu récord, las veces que
has tocado la canción entera y las canciones que llevas hoy. Si solo escuchas, no cuenta. Botones:

- **Otra vez**: vuelve a empezar la canción.
- **Elegir otra**: vuelve al catálogo.
- **Cambiar ajustes**: vuelve a los ajustes de esta canción.
- **Ver mis fallos**: enseña la partitura con una ✕ en cada fallo; arrástrala con el dedo para
  recorrerla. Se desactiva si no hubo fallos.

### Limitaciones

- Los **puntos** (y el combo) solo se cuentan en **Esperar mis notas**, porque así puntúa el
  motor original. En «Seguir el ritmo» y «Escuchar» la partitura funciona, pero sin puntos.
- **Escuchar** necesita una salida MIDI: el piano conectado a la Pi.
- Las canciones con **cambios de tempo** las toca el motor con su primer tempo.

## Prueba de fluidez en la Pi

Sirve para comprobar que la partitura se mueve con suavidad en la pantalla de la Pi. No toca
nada del piano. Con el navegador de la Pi (no desde otro ordenador), abre:

```
http://localhost/touch/banco?song=<archivo.mid>
```

Cambia `<archivo.mid>` por el nombre de una canción de `Songs/`, por ejemplo `?song=Ludwig van Beethoven - Fur Elise.mid` (los espacios valen tal cual; el navegador los convierte).
Sin `?song=` usa la primera que encuentre. Se puede añadir `&secs=30` para cambiar la duración
(60 s por defecto).

La partitura se desplaza sola y la prueba mide durante ese tiempo. Arriba salen:

- **fps**: fotogramas por segundo en este momento.
- **media**: fotogramas por segundo de toda la prueba. Es el número principal.
- **p5**: lo que dan los peores momentos (el 5 % más lento). Indica si va a tirones.
- **montaje**: milisegundos que tarda en dibujar la partitura (dibujada / ya en pantalla).
- **notas**: cuántas notas tiene la canción.

Los números finales (**media** y **p5**) aparecen al terminar los segundos de la prueba.

**Cómo leerlo:** si **media** y **p5** son **30 o más**, está bien. El objetivo es 60, pero
30 es suficiente. Si alguno es **menor de 30**, apunta los dos números (y la canción) y díselos a
Claude, que tiene preparados ajustes para aligerarla. «Repetir» vuelve a medir, y «Nombres: sí/no»
prueba la partitura con y sin los nombres de nota (quitarlos aligera).

## He olvidado el PIN

El PIN no se puede recuperar desde la pantalla. Entra por SSH en la Pi y borra el archivo
del PIN; la próxima vez que se abra `/touch` pedirá crear uno nuevo:

```
cd /home/Piano-LED-Visualizer    # carpeta del proyecto (la de la instalación)
sudo rm data/admin.json
```

Crear el nuevo PIN también borra el bloqueo por intentos fallidos, así que no hace falta
reiniciar el servicio aunque te hubieras bloqueado.
Los usuarios, temas, avatares y puntuaciones no se tocan.

## Desarrollo en macOS

El visualizador necesita dos fuentes que macOS no trae con ese nombre. Crea enlaces a
fuentes equivalentes del sistema (una sola vez, desde la carpeta del proyecto):

```
mkdir -p data/fonts && ln -sf "/System/Library/Fonts/Supplemental/Arial Bold.ttf" data/fonts/FreeSansBold.ttf && ln -sf "/System/Library/Fonts/Supplemental/Courier New Bold.ttf" data/fonts/FreeMonoBold.ttf
```

Arranca el servidor:

```
.venv/bin/python visualizer.py --port 5001 --fontdir data/fonts --appmode app
```

Con `PLV_DEV=1` delante (o con Flask en modo depuración) se activa además la hoja de
muestra `http://localhost:5001/touch/dev/muestrario`, con los 6 temas y los 20 avatares:

```
PLV_DEV=1 .venv/bin/python visualizer.py --port 5001 --fontdir data/fonts --appmode app
```

Ten en cuenta que el servidor de desarrollo guarda el PIN y la clave de sesión en `data/`
del propio repositorio (carpeta ignorada por git).

Tests: `.venv/bin/pytest` (los de estas pantallas están en `tests/test_touch_pages.py`; los
del catálogo, en `tests/test_song_catalog.py`).

## Luces de ambiente

En la pantalla de elegir usuario, el botón **Luces** abre diez efectos para la tira cuando nadie toca, con
diez velocidades y brillo del 5 al 100 % (se guardan los últimos). Se apagan solas al elegir un usuario o al empezar una canción.
El brillo es el mismo que el de animaciones de los ajustes. Los efectos están en `lib/ambient.py`.

Al encender el piano, una ola con todos los colores recorre la tira hacia la derecha y vuelve, una vez.

## Escuchar desde la lista

El botón ▶ de cada canción la toca en el piano sin salir de la lista (sin luces). Se para al tocarlo otra
vez, al elegir otra, al salir de la lista o al terminar la canción.

## Volumen de las canciones

El piano toca las canciones a un volumen parecido al de alguien practicando (40 % de fábrica), sea cual
sea la fuerza con que se grabó el archivo; las partes suaves y fuertes se conservan. Se cambia con − y +
mientras suena en modo **Escuchar**, o en **Ayudas**. Es el mismo para todos los usuarios y no afecta a
las teclas que se tocan.

## Biblioteca desde el ordenador

En **Administración** y en **Canciones**, el botón **Móvil u ordenador** muestra un código QR y la
dirección, por ejemplo `http://192.168.1.50/biblioteca` (también está en **Red**). Ábrela en un móvil,
una tablet o un ordenador conectado a la misma red y entra con el PIN de administrador.

- **Subir**: botón **Subir canciones** o arrastra los archivos `.mid` a la página (varios a la vez).
- **Escuchar**: ▶ en cada fila. Suena en el ordenador, no en el piano, con
  grabaciones de un piano de cola (Salamander Grand Piano, de Alexander Holm, licencia CC BY 3.0).
- **Cambiar**: pulsa una fila y edita título, compositor, género, sección, lección, nivel o manos. Con
  varias casillas marcadas, el cambio se hace en todas.
- **Descargar** y **Borrar**: una o varias. Varias se descargan en un ZIP.
- **Ordenar**: pulsa el título de una columna.
- **Copia de seguridad** descarga un ZIP con canciones, usuarios, puntuaciones y ajustes. No lleva el
  PIN ni la clave del punto de acceso. Dentro hay un `LEEME.txt` que explica cómo recuperarla.
- **Ajustes** abre el resto de la administración (luces, tira LED, MIDI, red).

La sesión se cierra sola tras 10 minutos sin uso. Una canción que está sonando en el piano no se puede
borrar.
