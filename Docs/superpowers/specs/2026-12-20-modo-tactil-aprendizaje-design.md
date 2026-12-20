# Modo táctil de aprendizaje (pantalla 7") — Diseño

Fecha: 2026-12-20 · Estado: borrador para aprobación

## 1. Intención y por qué

Toni y su hijo Dani (9 años) quieren **aprender a tocar el piano** en casa con un piano digital
Donner DDP-80 (88 teclas, salida MIDI) y una tira LED WS2812B de 144 LED/m sobre las teclas.

El proyecto base (fork MIT de onlaj/Piano-LED-Visualizer) ya sabe encender las teclas a
tocar, comprobar aciertos y fallos, practicar por manos, bajar el tempo y repetir tramos.
Pero se maneja desde una web pensada para móvil/ordenador y con muchos ajustes técnicos.

Los dos empiezan **desde cero y sin leer partitura**: la guía principal son las luces
sobre las teclas. Cada uno lleva **su propio nivel y avance** y tiene **sus canciones
favoritas**, pero el catálogo de canciones es común.

Queremos que el aparato funcione **solo, junto al piano**: una Raspberry Pi 4 con pantalla
táctil oficial de 7" (800×480). Enciendes, aparece la pantalla, eliges quién eres, eliges
canción y practicas. Sin móvil, sin ordenador, y sin que un niño pueda romper la
configuración que ha dejado un adulto.

## 2. Objetivos

1. **Arranque directo**: al encender la Pi, la pantalla muestra la interfaz táctil en
   pantalla completa, sin escritorio ni barra de navegador.
2. **Selector de usuario estilo Netflix**: tarjetas grandes con nombre e inicial/color
   (p. ej. «Toni», «Dani»). Tocar una tarjeta entra como ese usuario.
3. **Gestión de usuarios protegida**: crear y eliminar usuarios exige el **PIN de
   administrador**.
4. **Catálogo de canciones táctil, común para todos**: tarjetas grandes, búsqueda simple,
   mejor puntuación del usuario actual en cada canción. Cada usuario marca sus
   **favoritas** con una estrella (sin PIN) y puede alternar entre «Mis favoritas» y
   «Todas». Si el usuario tiene favoritas, el catálogo abre en «Mis favoritas».
4b. **Personalización por usuario («Mi perfil», sin PIN)**: es suyo y no afecta a nadie.
   - **Tema de interfaz**: 6 temas completos (fondo + acento), p. ej. Noche (azul oscuro),
     Océano, Bosque, Atardecer, Caramelo y Clásico (claro). Todos con contraste suficiente
     para leer a 60–80 cm de la pantalla. El tema se aplica al entrar el usuario; el selector
     de usuario usa un tema neutro.
   - **Avatar**: 20 avatares propios, ilustraciones planas con temática musical coherente
     con el producto (animales con instrumentos, notas con cara, metrónomo, teclado,
     auriculares…). Dibujados como SVG en el repositorio (sin imágenes de terceros).
     Se ven en la tarjeta del selector y en la cabecera.
   - Al crear un usuario se le asignan tema y avatar libres; luego los cambia él.
   - Se guardan en una tabla nueva `profile_prefs(profile_id, theme, avatar)`.
5. **Pantalla de práctica táctil** con las funciones de aprendizaje que ya existen:
   mano derecha / izquierda / ambas, velocidad, tramo en bucle (inicio/fin), mostrar
   notas falladas, mostrar notas siguientes, empezar/parar, progreso y puntuación.
   Los ajustes de práctica se guardan por usuario y canción (ya lo hace el proyecto).
5b. **Partitura en vivo mientras se toca** (petición de Toni: aprender a leer partitura a la
   vez que se toca). En la pantalla de práctica, un **pentagrama doble (clave de sol y de
   fa)** que se desplaza con fluidez de derecha a izquierda bajo una línea de lectura fija:
   - Sincronizado con el avance real del modo de aprendizaje (en «Espera mis notas» se
     detiene cuando el sistema espera), no con un reloj aproximado.
   - Cada nota se pinta del color de su mano (el mismo de los LED); al tocarla bien se pone
     verde, si se falla se marca en rojo; las siguientes notas a tocar, resaltadas.
   - Opción «nombres de notas» (Do, Re, Mi… dentro de la cabeza de la nota) activada por
     defecto para principiantes y desactivable por usuario, para ir quitando la ayuda.
   - Debajo, un mini-teclado que ilumina las mismas teclas que la tira LED.
   - Se renderiza en el navegador a partir de las notas del MIDI (no con `midi2abc`, cuya
     sincronización la propia web marca como «aproximada»). Librería de notación: a elegir
     por el constructor tras una prueba rápida (p. ej. VexFlow, MIT), con el desplazamiento
     y la sincronización propios.
   - **Sensación de videojuego** (petición de Toni): movimiento continuo a **60 fps** (mínimo
     aceptable 30 fps medido en la Pi 4), sin saltos. Efectos al acertar (destello y
     partículas en la línea de lectura), racha de aciertos («combo»), mensajes breves
     («¡Perfecto!», «¡Casi!») y resumen final con estrellas. Todo con animaciones ligeras.
   - Técnica para que sea fluido en la Pi 4: la partitura completa se dibuja **una vez** al
     cargar la canción en una tira larga (SVG o canvas) y se desplaza con `transform:
     translateX` acelerado por GPU dentro de `requestAnimationFrame`, interpolando entre los
     puntos de sincronización que manda el servidor; los efectos van en un canvas encima.
     Antes de construir el resto de la Fase 2 se hace una **prueba de rendimiento en la Pi 4
     real** con la pantalla real.
   - Durante la reproducción los controles se pliegan a una barra fina para dejar sitio:
     ~60 % pentagrama, ~25 % mini-teclado, ~15 % barra (parar, velocidad, progreso).
6. **Zona de administración** (tras PIN): colores de manos, ajustes LED, modos de
   iluminación libre, puertos MIDI, red, subir/borrar canciones, actualizar, reiniciar.
7. **Seguridad real, no solo visual**: el PIN se comprueba en el servidor. Un niño que
   abra la web desde una tablet en la Wi-Fi tampoco puede cambiar ajustes de adulto.

## 3. No objetivos

- Rehacer la web existente: sigue funcionando para quien la use desde el móvil
  (ver §6 sobre su protección).
- Juegos, logros o rachas: después, cuando se vea cómo lo usáis.
- Sustituir el LCD de 1,44" del proyecto original (queda como está).
- Cuentas en la nube o sincronización entre aparatos.

## 4. Anti-objetivos (fracaso aunque «funcione»)

- Que un niño pueda, tocando por la pantalla o desde la web, cambiar colores, borrar
  canciones o usuarios, tocar red/puertos o apagar el sistema sin PIN.
- Que el modo táctil rompa o diverja tanto del proyecto original que no se puedan
  traer sus mejoras (hacer `git merge upstream/master` debe seguir siendo viable).
- Que haga falta teclado o ratón en el uso diario.
- Que el arranque deje un escritorio, un aviso del navegador o una ventana a medias.

## 4b. Biblioteca de canciones

Objetivo: **100–200 canciones** variadas, ordenadas por dificultad, para empezar de cero.

- **Ficha por canción** (archivo `Songs/catalog.json`, editable por el adulto desde
  administración): título, compositor/artista, género (Infantil y popular, Clásica,
  Actualidad, Bandas sonoras), nivel 1–5, manos (una / dos), duración, fuente y licencia.
- **Calidad mínima**: la mano derecha y la izquierda en pistas separadas (el modo de
  aprendizaje distingue las manos por pista, `learnmidi.load_midi`), tempo y compás
  correctos, sin pistas de batería u otros instrumentos.
- **Ningún MIDI de la biblioteca va al repositorio** (decisión de Toni): los archivos viven
  solo en el Mac (`_midi_library/`, excluido de git localmente) y en la Pi, para uso en casa.
  Al desplegar se copian a la carpeta `Songs/` de la Pi (rsync por SSH). En el repo solo
  quedan las 4 canciones de ejemplo del original. `Songs/catalog.json` tampoco se sube.
- **Fuentes**: clásicas y tradicionales de Mutopia Project y piano-midi.de, y arreglos fáciles
  generados por nosotros (melodía sola para nivel 1, melodía + acompañamiento sencillo para
  niveles 2–3).
- **Canciones de actualidad y bandas sonoras**: se consiguen de webs con licencia para uso
  personal y se suben al aparato desde el móvil; se catalogan igual.
- El catálogo táctil filtra por género, nivel y manos, además de «Mis favoritas».

### Curso de piano (lecciones)

Además del repertorio, una sección **«Curso»** con lecciones numeradas para empezar de cero.
Los ejercicios los **generamos nosotros como MIDI** (manos en pistas separadas, tempo lento,
compás claro), así que son limpios y graduados. Esbozo (unas 24 lecciones en 6 bloques):

1. **Posición de Do** (lecciones 1–4): cinco dedos de la mano derecha Do–Sol, luego la
   izquierda, notas sueltas → pasos → saltos; primera melodía con 5 notas.
2. **Las dos manos** (5–8): alternar manos, tocar a la vez notas largas, melodía + nota
   tenida en la izquierda.
3. **Escalas** (9–12): Do mayor una octava con paso del pulgar, mano por mano y juntas;
   Sol y Fa mayor; La menor.
4. **Acordes** (13–16): tríadas I–IV–V en Do, Sol y Fa; acompañamiento en bloque y
   quebrado (bajo Alberti sencillo).
5. **Arpegios y agilidad** (17–20): arpegios de una octava, ejercicios tipo Hanon
   simplificados, staccato y legato.
6. **Juntándolo todo** (21–24): piezas cortas que usan lo aprendido.

Cada lección: 1–3 ejercicios cortos + una mini-canción. Al lograr la puntuación objetivo
la lección se marca como **superada** (✓) para ese usuario y se **recomienda** la siguiente;
no se bloquean lecciones (decisión de Claude: bloquear frustraría al adulto). El progreso
del curso se guarda por usuario.

### Repertorio

Secciones por género: Tradicional e infantil, Clásica, Dibujos y películas / Bandas
sonoras, Actualidad y pop. Tradicional y clásica salen de Mutopia/piano-midi.de y arreglos
propios; dibujos, bandas sonoras y pop las aporta Toni (webs con licencia de uso personal)
y se suben desde el móvil.

## 5. Restricciones

- Hardware: Raspberry Pi 4, pantalla táctil oficial antigua de 7" (800×480, confirmado por Toni), tira WS2812B en GPIO 18,
  fuente 5 V, piano por USB-MIDI o MIDI 5 pines + interfaz (conector aún por confirmar;
  no cambia este diseño).
- Software base: Python + Flask + waitress, plantillas Jinja, Tailwind y Alpine.js
  ya incluidos. Perfiles en SQLite (`lib/profile_manager.py`).
- El control del servidor va por `/api/change_setting?setting_name=…` (un solo punto con
  ~100 ajustes) más ~45 rutas `/api/*`. **Hoy no hay ninguna autenticación.**
- El usuario «actual» es global del aparato (`app_state.current_profile_id`), no por
  navegador. Es correcto para un aparato con un único piano.
- Licencia MIT: mantener el aviso de copyright de onlaj.

## 6. Enfoques considerados

| Enfoque | Qué es | Pros | Contras |
|---|---|---|---|
| **A. Páginas táctiles nuevas en la misma web + navegador en modo quiosco** (elegido) | Nuevo apartado `/touch` en Flask, con plantillas propias para 800×480, que reutiliza la API existente. La Pi abre Chromium en pantalla completa apuntando a `localhost`. | Reutiliza toda la lógica; las páginas nuevas viven en archivos propios → pocos conflictos con el original; se puede desarrollar y probar en el Mac. | Chromium consume algo de RAM (en una Pi 4 es asumible). |
| B. Aplicación nativa (Qt/Kivy) en la Pi | Interfaz gráfica en Python que habla con el visualizador | Arranque algo más ligero | Duplica la lógica o requiere otra capa; difícil de probar fuera de la Pi; más código propio que mantener. |
| C. Adaptar las páginas web actuales a pantalla táctil | Retocar las plantillas existentes | Una sola interfaz | Choca con cada actualización del original; las páginas actuales están llenas de ajustes técnicos, justo lo que no queremos para un niño. |

Elegido **A** (decisión de Claude; Toni delegó el cómo).

## 7. Diseño

### 7.1 Pantallas (800×480, botones ≥ 64 px)

```
[1] ¿Quién va a tocar?
    ┌──────┐ ┌──────┐ ┌──────┐
    │  T   │ │  D   │ │  +   │      ⚙ (abajo, discreto)
    │ Toni │ │ Dani │ │Nuevo │
    └──────┘ └──────┘ └──────┘
    «+ Nuevo» y la ruedecita piden PIN.

[2] Canciones de Dani                      [Cambiar usuario]
    [Mis favoritas] [Todas]    [Buscar…]
    ┌───────────────┐ ┌───────────────┐
    │ Für Elise   ♥ │ │ Right Here… ♡ │   ♥/♡ = favorita de Dani (tocar para cambiar)
    │ 820 puntos    │ │ — sin jugar   │
    └───────────────┘ └───────────────┘   (desplazamiento con el dedo)

[3] Für Elise                                        [← Canciones]
    Mano:   [Derecha] [Izquierda] [Ambas]
    Modo:   [Esperar mis notas] [Seguir el ritmo]
    Velocidad: [−]  70 %  [+]
    Tramo:  [Marcar inicio] [Marcar fin] [Toda la canción]   Bucle [sí/no]
    Ayudas: Notas falladas [sí/no]  Notas siguientes [sí/no]
               [   ▶ EMPEZAR   ]
    Mientras toca: barra de progreso, puntuación, [■ Parar]

[4] Administración (tras PIN)
    Usuarios (crear, renombrar, borrar) · Colores de manos · Iluminación libre
    · Ajustes LED (abre la web completa) · Canciones (subir/borrar) · Cambiar PIN
    · Reiniciar / Apagar · [Salir de administración]
```

Textos en español. Tema oscuro (como la web actual). Sin teclado físico: el PIN se
introduce con un teclado numérico en pantalla; los nombres de usuario con un teclado
en pantalla sencillo o bien desde la web del móvil (ver §8).

### 7.2 Roles y PIN

- Dos niveles: **uso normal** (cualquiera) y **administración** (con PIN).
- El PIN es numérico de 4–8 dígitos, guardado en el servidor como hash (no en claro).
- **Primer arranque**: si no hay PIN configurado, la pantalla pide crear uno antes de
  nada. Así nunca queda el aparato sin proteger.
- Al introducir el PIN correcto, ese navegador queda en modo administración durante
  **10 minutos** de inactividad o hasta pulsar «Salir de administración».
- 5 PIN erróneos seguidos → bloqueo de 1 minuto.
- Olvido del PIN: se borra por SSH (comando documentado), nunca desde la pantalla.

### 7.3 Qué puede hacer cada rol

Permitido **sin PIN** (lista cerrada; todo lo demás exige PIN):

- Ver: estado, lista de canciones, perfiles, puntuaciones, estado de aprendizaje.
- Elegir usuario actual.
- Marcar/desmarcar sus propias canciones favoritas.
- Cambiar su propio tema de interfaz y avatar.
- Aprendizaje: cargar canción, empezar/parar, practicar por manos, silenciar mano,
  tempo, inicio/fin de tramo, bucle, notas falladas, notas siguientes, número de
  errores permitidos.
- Encender/apagar los LED de una mano (`change_left_led_active` / `change_right_led_active`).
- Reproducir/parar una canción para escucharla.
- Guardar su propia puntuación (lo hace el sistema al terminar).

Exige **PIN**: crear/borrar/renombrar usuarios, colores de manos y cualquier ajuste
LED o de color, modos de iluminación y animaciones, secuencias, puertos MIDI, red,
subir/borrar/renombrar canciones, grabar, presets, calibración, actualizar, reiniciar,
apagar y cambiar el PIN.

La comprobación se hace en el servidor, en un único punto antes de cada petición `/api/*`
(y del `POST /upload`), con una lista de ajustes permitidos sin PIN. Para `change_setting`
se mira `setting_name`. Así la protección cubre también la web antigua y cualquier tablet
en la Wi-Fi.

Efecto en la web antigua: sigue funcionando; las acciones de adulto mostrarán «Requiere
PIN de administrador» hasta que se introduzca en esa web (se añade un pequeño diálogo de
PIN compartido).

### 7.4 Arranque en la Pi

- Raspberry Pi OS **Lite 64-bit (Trixie)** + compositor de quiosco `cage` + Chromium en
  modo `--kiosk` abriendo `http://localhost/touch`, lanzado por un servicio systemd
  que espera a que el visualizador responda.
- Sin escritorio. Cursor oculto. Pantalla sin apagarse mientras se toca
  (se reutilizan los tiempos de reposo que ya tiene el proyecto para los LED).
- Se añade un script de instalación propio (`scripts/install_kiosk.sh`) en vez de tocar
  `autoinstall.sh` del original.

### 7.5 Dónde vive el código

Archivos nuevos (no se tocan los del original salvo lo imprescindible):

- `webinterface/views_touch.py` — rutas `/touch/*`.
- `webinterface/templates/touch/*.html`, `webinterface/static/touch/*` — pantallas.
- `lib/admin_auth.py` — PIN, sesión de administración, lista de permitidos.
- Favoritas: nueva tabla `favorites(profile_id, song_name, UNIQUE(profile_id, song_name))`
  con borrado en cascada, creada en `ProfileManager._init_db` (cambio pequeño y aditivo),
  y rutas `/touch/api/favorites` (listar, marcar, desmarcar) para el usuario actual.
- `scripts/install_kiosk.sh`, `systemd/plv-kiosk.service`.
- `tests/test_admin_auth.py`, `tests/test_touch_routes.py`.

Cambios mínimos en archivos del original: registrar el comprobador de PIN en
`webinterface/__init__.py`, enlazar las vistas nuevas y el diálogo de PIN en la web antigua.

## 8. Desarrollo y despliegue (propuesta)

1. **Desarrollo en el Mac**: el proyecto tiene drivers vacíos para cuando no hay GPIO/LED,
   así que la web y las pantallas táctiles se pueden probar en el Mac a 800×480 en el
   navegador. Tests con `pytest`.
2. **Código en GitHub**: rama propia en tu fork (`ToniAREA/Piano-LED-Visualizer`), con
   `upstream` apuntando a onlaj para traer sus mejoras.
3. **En la Pi**: se instala con el `autoinstall.sh` del proyecto, apuntado a tu fork, y
   después `scripts/install_kiosk.sh`. Acceso por **SSH** (`ssh plv@pianoledvisualizer.local`).
4. **Ciclo de trabajo**: programar y probar en el Mac → `git push` → en la Pi
   `git pull && sudo systemctl restart visualizer` por SSH (se puede dejar en un script de
   una línea). Las pruebas con piano y LED reales se hacen en la Pi.

## 9. Decisiones de Claude (revisables)

- Enfoque A (web táctil + quiosco), Pi OS Lite + `cage` en vez de escritorio completo.
- PIN numérico (más cómodo en pantalla táctil que una contraseña), 10 min de sesión,
  bloqueo tras 5 fallos.
- Colores de manos solo para adultos. El proyecto ya los guarda **por usuario y canción**
  (`learning_settings.lh_color/rh_color`, recargados en `learnmidi.load_midi`). Para no tocar
  esa lógica del original, la pantalla de administración elige **un usuario** y aplica sus
  colores a **todas sus canciones** (nueva función aditiva en `ProfileManager`), y también a
  las canciones que se añadan después (valor por defecto del usuario en una tabla nueva
  `profile_defaults`, que `ensure_song_entries` usa al crear filas).
- El LCD de 1,44" con botones del proyecto original **no se instala** (se usa la pantalla de
  7"). Si algún día se instala, su menú no tiene PIN y habría que protegerlo.
- El WebSocket del puerto 8765 queda fuera del PIN: solo recibe eventos MIDI y pausa del
  emulador, riesgo bajo.
- Partitura en vivo en la pantalla de práctica, con nombres de notas activados por defecto.
- «Nivel y avance» en la v1 = mejor puntuación por canción y por usuario (ya existe),
  más las favoritas. Niveles o logros más elaborados, más adelante.
- La protección también se aplica a la web antigua.

## 10. Lo que queda al constructor

- Estilo visual concreto dentro de Tailwind/tema oscuro.
- Cómo mostrar progreso y puntuación en vivo (el proyecto ya emite estado por WebSocket
  y `/api/get_learning_status`).
- Detalles del teclado en pantalla para nombres.
- Flags exactos de Chromium/cage y manejo de errores del servicio de quiosco.
