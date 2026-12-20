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
  pantalla. ♡/♥ marca una favorita; tocar la tarjeta abre la canción. El avatar de la
  cabecera abre «Mi perfil».
- **Mi perfil** (sin PIN): 6 temas (Noche, Océano, Bosque, Atardecer, Caramelo y Clásico)
  y 20 avatares. Cada usuario cambia solo los suyos.
- **Ajustes → Usuarios** (con PIN): crear, renombrar y borrar usuarios, cambiar el PIN y
  «Salir de administración». La sesión de adulto caduca tras 10 minutos sin usarla.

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
| `genre` | `Tradicional e infantil`, `Clásica`, `Dibujos y películas`, `Actualidad y pop` o `Sin clasificar` | `Sin clasificar` |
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
- Favoritas y puntuaciones se guardan por usuario con el nombre del archivo: si se renombra
  un `.mid`, se pierden su ♥ y su récord.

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
- **Tramo**: para practicar solo una parte.
  - **Marcar inicio** y **Marcar fin** guardan el punto donde va la canción en ese momento. Se
    activan cuando ya has tocado un rato (empieza, párala y vuelve aquí).
  - **Toda la canción** quita el tramo.
  - **Bucle** repite el tramo sin parar.
- **Más opciones → Ayudas**:
  - **Notas falladas**: si pulsas una tecla equivocada, se enciende en rojo.
  - **Notas siguientes**: las luces enseñan también las notas que vienen.
  - **Nombres de notas**: Do, Re, Mi… escritos dentro de cada nota de la partitura.
- **▶ EMPEZAR** arranca la canción.

### Mientras tocas

- **Partitura**: dos pentagramas (clave de sol y clave de fa) que se desplazan de derecha a
  izquierda. Las claves se quedan fijas a la izquierda. Toca cada nota cuando llegue a la **línea
  de lectura**. Las notas tienen el color de su mano, igual que las luces; las que aciertas se
  ponen en verde y las que fallas en rojo.
- **Mini-teclado** debajo, para ver qué teclas hay que pulsar.
- **Barra inferior**: **■ Parar**, **←** (salir a las canciones; también para la canción),
  velocidad (− y +), progreso, puntos y **combo** (aciertos seguidos).
- Si la partitura no se puede dibujar, la pantalla avisa y puedes seguir con las luces del piano.

### Al terminar

Sale un resumen con hasta 3 estrellas, los puntos, las notas acertadas y los fallos, y a veces
«¡Nuevo récord!». Botones:

- **Otra vez**: vuelve a empezar la canción.
- **Elegir otra**: vuelve al catálogo.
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
rm data/admin.json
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
