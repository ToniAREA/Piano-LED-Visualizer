# Modo táctil (pantalla de 7")

Interfaz para la pantalla táctil oficial de Raspberry Pi (800×480): elegir quién toca,
«Mi perfil» (tema y avatar) y gestión de usuarios protegida con PIN.

## Abrir la interfaz

Con el visualizador en marcha, abre en el navegador:

```
http://<ip-de-la-pi>/touch
```

(En desarrollo: `http://localhost:5001/touch`.)

- **Primer arranque**: si aún no hay PIN, la pantalla pide crearlo (4 a 8 números) antes
  de nada. Sin PIN, todas las acciones de adulto están bloqueadas.
- **¿Quién va a tocar?**: toca tu tarjeta para entrar en «Mi perfil». «+ Nuevo» y
  «Ajustes» piden el PIN.
- **Mi perfil** (sin PIN): 6 temas (Noche, Océano, Bosque, Atardecer, Caramelo y Clásico)
  y 20 avatares. Cada usuario cambia solo los suyos.
- **Ajustes → Usuarios** (con PIN): crear, renombrar y borrar usuarios, cambiar el PIN y
  «Salir de administración». La sesión de adulto caduca tras 10 minutos sin usarla.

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

Tests: `.venv/bin/pytest` (los de estas pantallas están en `tests/test_touch_pages.py`).
