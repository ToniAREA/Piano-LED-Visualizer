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
