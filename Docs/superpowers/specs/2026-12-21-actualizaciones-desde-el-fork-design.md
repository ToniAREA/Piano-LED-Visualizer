# Actualizaciones desde el fork — diseño corto

Aprobado por Toni el 2026-12-21 («Sí, hazlo así»).

## Por qué

Toni quiere cambiar el repositorio (`master` de `ToniAREA/Piano-LED-Visualizer`) y que la Pi se
ponga al día sola con un botón: comprobar si hay algo nuevo, descargarlo, instalarlo y reiniciar.
La actualización heredada de onlaj descarga el proyecto original y borraría el modo táctil.

## Qué se construye

- **Origen fijo:** la actualización usa siempre la URL del fork
  (`https://github.com/ToniAREA/Piano-LED-Visualizer.git`, rama `master`), sin depender de lo que
  diga el «origin» del clon de la Pi. No hace falta ningún paso a mano en la Pi.
- **Git como dueño de la carpeta** (`sudo -u #<uid>`): evita el error «dubious ownership» tras el
  `chown` a `plv` y no deja archivos a nombre de root que luego rompan `deploy.sh`.
- **Sin destrozos:** `git reset --hard FETCH_HEAD`, sin `git clean -fdx`. Se conservan los
  archivos no versionados (canciones, `data/`, presets, ajustes, registros) y se guarda y
  restaura `config/sequences.xml` (está en git pero es estado del usuario).
- **Comprobar ≠ instalar:** `check_for_update()` sólo descarga y cuenta commits nuevos. La Pi lo
  hace al arrancar y cada 24 h; el resultado se ve en Administración.
- **Administración → Sistema → «Actualizaciones»:** versión actual, «Buscar actualización» y, si
  hay algo nuevo, «Instalar y reiniciar» (tras el PIN). Al terminar, el programa se reinicia y la
  pantalla vuelve sola. La tarjeta «Sistema» del menú de Administración muestra un aviso cuando
  hay una versión nueva.
- **Nunca se instala sola**, para no reiniciar en mitad de una práctica.
- El botón de la web antigua usa el mismo mecanismo, así que deja de ser peligroso.

## Enfoques considerados

1. **Reutilizar el actualizador git existente, apuntando al fork** (elegido): mínimo código nuevo,
   ya instala dependencias, el clon de la Pi ya existe.
2. Descargar un `.tar.gz` de GitHub y copiarlo: no necesita git, pero hay que reinventar qué se
   conserva y qué se borra, y se pierde saber qué versión hay.
3. Instalación automática sin botón: descartada por Toni de hecho (reinicios durante la práctica).

## Fuera de alcance

Esconder la web antigua y pasar todas sus funciones a la interfaz táctil: trabajo aparte, después.
