# Adiós a la web antigua — diseño

Aprobado por Toni el 2026-12-21 (propuesta por fases; «Déjalas en la antigua» para grabar,
metrónomo y secuencias).

## Por qué

La web original de onlaj (9 páginas, ~120 ajustes, en inglés, pensada para ratón) no debe verse:
Toni y Dani usan sólo la pantalla táctil de 7" (800×480). Pero no se puede perder ninguna
función: todo lo útil pasa a Administración, en español y con el PIN de adulto.

## Objetivos

- Cada función de la web antigua tiene su sitio en Administración, salvo las tres excepciones.
- La web antigua queda escondida: sin tarjeta en el menú, sus páginas exigen sesión de adulto y
  sin ella redirigen a `/touch`. Sólo se llega desde Sistema → «Web antigua (grabar, metrónomo,
  secuencias)».
- Nada cambia para los niños: ninguna pantalla nueva es accesible sin PIN.

## No objetivos

- Grabar, metrónomo, secuencias y la URL de la herramienta de práctica externa
  (`practice_tool_url`): se quedan en la web antigua.
- No se reescribe el backend: las pantallas nuevas usan los mismos endpoints `/api/...`
  (ya protegidos por `admin_guard`). Sólo se añaden endpoints si alguno falta de verdad.
- No se toca `lib/learnmidi.py`.

## Anti-objetivos

- Pantallas que no quepan en 800×480 sin scroll horizontal o con textos cortados.
- Controles diminutos: objetivo táctil mínimo 56 px de alto; nada de `<select>` nativo ni de
  `<input type=color>` (en el kiosco son incómodos): listas de botones, paletas y ±.
- Textos en inglés o jerga («offset», «gamma») sin una frase que diga para qué sirve.

## Mapa de funciones → pantallas

Administración pasa de 6 a 8 tarjetas (rejilla 4×2): Usuarios, Colores de manos, Luces,
Canciones, **Tira LED**, **MIDI**, **Red**, Sistema. «Web completa» desaparece.

1. **Luces** (ya existe) + botón «Más opciones» → **Luces avanzadas** (`/touch/admin/luces/mas`):
   - Modo de color: Un color, Multicolor (rangos), Arcoíris, Arcoíris por fuerza (velocity
     rainbow), Velocidad, Degradado, Escala (tonalidad + colores dentro/fuera); con sus
     parámetros (offset, escala, timeshift, colormap, curva, colores lento/rápido, nº notas,
     periodo, inicio/fin).
   - Efecto al pulsar: Normal, Se desvanece, Fuerza, Pedal, Pulso; con velocidades, distancia,
     intensidad y velocidad de parpadeo.
   - Animaciones: velocidad, animación en reposo (tipo, minutos, brillo) y su horario
     semanal; retardos de salvapantallas y de apagar pantalla.
   - Presets: lista, cargar, guardar, guardar como, renombrar, borrar (importar/exportar quedan
     fuera del kiosco: no hay ficheros que elegir; se quedan en la web antigua — anotado).
2. **Tira LED** (`/touch/admin/tira`): número de LEDs, LEDs por metro, desplazamiento, invertir,
   notas saltadas, alineado automático (asistente `/api/led_calibration`), desplazamientos por
   nota, corrección gamma, pin LED, consumo estimado, retroiluminación (brillo, color, apagar en
   reposo), color de los lados, limpiar la tira.
3. **MIDI** (`/touch/admin/midi`): puerto del piano y del ordenador (lista + refrescar), modo
   MIDI, reenviar piano→ordenador, ignorar control del ordenador, reiniciar RTP-MIDI, monitor de
   eventos MIDI.
4. **Red** (`/touch/admin/red`): Wi-Fi conectada, lista de redes y conectar (contraseña con el
   teclado en pantalla), desconectar y crear punto de acceso, nombre local (`pianoled.local`),
   contraseña del punto de acceso.
5. **Sistema** (ya existe) + estado (CPU, RAM, disco, temperatura si hay), registros (últimas N
   líneas), zona horaria, pantalla LCD (tipo, encendida), volver a ajustes de fábrica, y el
   botón «Web antigua».

## Enfoques considerados

1. **Pantallas táctiles nuevas sobre la API existente** (elegido): el backend ya hace todo y
   ya está protegido; el riesgo queda en la interfaz.
2. Envolver las páginas antiguas en un marco táctil con CSS: rápido pero sigue siendo inglés,
   ratón y `<select>`; no cumple «adaptadas a nuestra interfaz».
3. Reescribir el backend con endpoints `/touch/api/...` nuevos: más limpio pero duplica 120
   ajustes sin ganancia para el usuario.

## Decisiones técnicas (del constructor)

- Cada pantalla nueva: plantilla `webinterface/templates/touch/admin_<x>.html` + su JS propio
  `webinterface/static/touch/admin_<x>.js` (touch.js ya pasa de 1300 líneas), usando
  `window.Touch` (`api`, `adminGet`, `adminCall`, `toast`, `confirmAsk`, `requestText`,
  `ensureAdmin`) y el patrón de `adminLights` (`adminPageInit`, `adminGet('/api/change_setting…')`).
  Se exportan de touch.js los ayudantes que falten.
- Pantallas largas: secciones plegables o pestañas dentro de la página, con scroll vertical
  sólo en el cuerpo (la barra superior fija).
- Pruebas: plantillas (pytest, `tests/test_admin_pages.py`), lógica pura en JS (node --test),
  guard (una prueba por ruta nueva), y una revisión visual a 800×480 por pantalla.

## Fases

1. Menú de 8 tarjetas + rutas; Tira LED; MIDI.
2. Luces avanzadas.
3. Red; Sistema ampliado.
4. Esconder la web antigua.
