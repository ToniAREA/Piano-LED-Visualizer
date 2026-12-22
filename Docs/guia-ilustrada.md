# Guía ilustrada del modo táctil

Recorrido por todas las pantallas, tal como se ven en la pantalla oficial de 7" de la
Raspberry Pi (800×480). Las capturas se hicieron en un Mac con dos usuarios de ejemplo (Toni y
Dani) y el paquete de 174 canciones.

- Detalle de cada opción: [modo_tactil.md](modo_tactil.md).
- Instalación en la Pi y envío desde el Mac: [despliegue.md](despliegue.md).

## Índice

1. [Primer arranque: crear el PIN](#1-primer-arranque-crear-el-pin)
2. [¿Quién va a tocar?](#2-quién-va-a-tocar)
3. [Canciones](#3-canciones)
4. [Mi perfil](#4-mi-perfil)
5. [Practicar](#5-practicar)
6. [Administración (adultos)](#6-administración-adultos)
7. [Desplegar en la Pi, en resumen](#7-desplegar-en-la-pi-en-resumen)
8. [Cosas para revisar](#8-cosas-para-revisar)

---

## 1. Primer arranque: crear el PIN

La primera vez, la pantalla pide a un adulto que cree el **PIN de administrador** (4 a 8
números). Sin PIN no se puede hacer nada más. El PIN sirve para crear usuarios y cambiar
ajustes. Los niños no deben saberlo.

![Crear el PIN](capturas/01-primer-pin.png)

## 2. ¿Quién va a tocar?

Es la pantalla de inicio. Cada usuario tiene su tarjeta con su avatar. Al tocarla se entra en
sus canciones, sin PIN.

- **Nuevo** (con candado) crea un usuario y pide el PIN.
- **Ajustes** abre la administración y también pide el PIN.

![¿Quién va a tocar?](capturas/02-quien-toca.png)

## 3. Canciones

Cada usuario ve el mismo catálogo, pero con **sus** favoritas, **sus** estrellas y **su**
progreso del curso.

- Pestañas: **Mis favoritas**, **Todas** y **Curso**.
- Filtros: **Género**, **Nivel** y **Manos**. **Buscar…** abre el teclado de la pantalla.
- ♡ marca o quita una favorita. Al tocar la tarjeta se abre la práctica.
- Al tocar el avatar de arriba se abre **Mi perfil**.

| Mis favoritas | Curso |
|---|---|
| ![Favoritas de Toni](capturas/03-canciones-toni.png) | ![Curso](capturas/04-curso.png) |

En el **Curso** cada lección superada lleva ✓ y sus estrellas (de 1 a 3). La etiqueta
**Siguiente** marca la primera que falta. Así se ve con el tema «Atardecer» de Dani:

![Curso de Dani](capturas/11-canciones-dani.png)

| Todas | Filtro de género |
|---|---|
| ![Todas](capturas/05-todas.png) | ![Género](capturas/06-filtro-genero.png) |

En cada tarjeta, las estrellas pequeñas de abajo son el **nivel** de la canción (1 a 5) y el
icono de la mano dice si es para una mano o para las dos.

## 4. Mi perfil

Cada usuario elige su **tema** (6 colores) y su **avatar** (20 dibujos de instrumentos), y puede activar o
quitar los **nombres de notas** (Do, Re, Mi…) dentro de la partitura. No hace falta PIN y solo
cambia lo suyo.

![Mi perfil](capturas/07-perfil.png)

## 5. Practicar

### Antes de empezar

- **Mano**: Derecha, Izquierda o Ambas.
- **Modo**:
  - **Esperar mis notas**: la canción espera a que aciertes la tecla. Es el modo para aprender
    y el único que da puntos.
  - **Seguir el ritmo**: la canción avanza sola.
  - **Escuchar**: el piano toca la canción.
- **Velocidad**: de 10 % a 200 %. Para aprender, mejor empezar despacio.
- **Tramo**: para repetir solo una parte. Se marca mientras suena, con las banderitas **Inicio** y
  **Fin**. **Bucle** lo repite sin parar.
- **Moverse**: con la canción sonando, arrastra la partitura o la barra fina de debajo del teclado.
- **Ayudas**: notas falladas en rojo, notas siguientes en las luces y nombres de notas.

| Opciones | Ayudas |
|---|---|
| ![Práctica](capturas/08-practica-leccion.png) | ![Ayudas](capturas/09-ayudas.png) |

### Mientras tocas

La partitura (clave de sol arriba y de fa abajo) avanza de derecha a izquierda. Toca cada nota
cuando llegue a la **línea amarilla**. Cada mano tiene su color, igual que las luces del piano.
Debajo hay un teclado que enseña qué teclas pulsar. En la barra de abajo están Parar, la
velocidad, el progreso y los puntos.

![Partitura en vivo](capturas/10-partitura-en-vivo.png)

Al terminar sale un resumen con hasta 3 estrellas, los puntos y los fallos. Desde ahí se puede
repetir, elegir otra canción o **ver los fallos** sobre la partitura.

Una **lección queda superada** si se toca entera, con todas sus manos, en «Esperar mis notas»
y con 2 estrellas o más.

## 6. Administración (adultos)

Se entra con **Ajustes** y el PIN. La sesión se cierra sola tras 10 minutos sin usarla, al
tocar **Salir de administración** o al reiniciar.

| PIN | Menú |
|---|---|
| ![PIN](capturas/12-pin-admin.png) | ![Administración](capturas/13-admin.png) |

- **Usuarios**: crear, renombrar y borrar. Al borrar un usuario se borra también su progreso.
- **Colores de manos**: el color de las luces de cada mano, para cada usuario.

| Usuarios | Colores de manos |
|---|---|
| ![Usuarios](capturas/14-admin-usuarios.png) | ![Colores](capturas/15-admin-colores.png) |

- **Luces**: brillo, efecto al pulsar las teclas, color y animaciones. También hay un botón
  para apagarlas.
- **Sistema**: buscar e instalar actualizaciones desde tu GitHub, reiniciar el programa,
  reiniciar la Pi o apagarla antes de desenchufar. Cuando hay una versión nueva, la tarjeta
  Sistema lo avisa con «Versión nueva» (en la captura, con datos de prueba).

| Luces | Sistema |
|---|---|
| ![Luces](capturas/16-admin-luces.png) | ![Sistema](capturas/18-admin-sistema.png) |

- **Canciones**: buscar, subir nuevas (.mid), editar y borrar. Al editar se cambian el título,
  el género, el nivel, las manos y si es lección del curso.

| Lista | Editar |
|---|---|
| ![Canciones](capturas/17-admin-canciones.png) | ![Editar canción](capturas/19-admin-editar-cancion.png) |

- **Tira LED, MIDI y Red**: el tamaño y la forma de la tira, los puertos y opciones MIDI, y el
  Wi-Fi de la Pi, todo desde la pantalla. En **Luces**, el botón «Más opciones» abre los ajustes
  avanzados de luces.
- **Sistema por dentro**: cuatro pestañas: Acciones, Estado, Registros y Ajustes (zona horaria, pantalla
  LCD, ajustes de fábrica y el botón «Web antigua»).

| Tira LED | MIDI | Luces: más opciones |
|---|---|---|
| ![Tira LED](capturas/20-admin-tira.png) | ![MIDI](capturas/21-admin-midi.png) | ![Más opciones](capturas/22-admin-luces-mas.png) |

| Red | Sistema: Ajustes |
|---|---|
| ![Red](capturas/23-admin-red.png) | ![Ajustes del sistema](capturas/24-admin-sistema-ajustes.png) |

- **Web antigua**: la interfaz original del proyecto está escondida; solo se abre con el PIN, desde
  Sistema → Ajustes → «Abrir». Solo guarda lo que no está en la pantalla táctil: grabar,
  metrónomo, secuencias, importar y exportar presets y la dirección de la herramienta de práctica.
  Arriba sale un botón «← Modo táctil» para volver.

## 7. Desplegar en la Pi, en resumen

La guía completa, paso a paso, está en [despliegue.md](despliegue.md). En resumen:

1. **Tarjeta SD**: con Raspberry Pi Imager, Raspberry Pi OS Bookworm de 64 bits con escritorio
   («Legacy, 64-bit»), usuario `plv` y SSH activado.
2. **Instalador original** del visualizador en la Pi. Después se cambia el dueño de la carpeta
   a `plv`.
3. **Llave SSH** del Mac a la Pi, una sola vez (`ssh-copy-id`).
4. **Canciones** en el Mac:
   ```bash
   .venv/bin/python -m scripts.build_songs
   ```
5. **Enviar** el código y las canciones desde el Mac:
   ```bash
   scripts/deploy/deploy.sh
   ```
   Después, crea el PIN en la pantalla.
6. **Kiosco**: en la Pi, `sudo /home/Piano-LED-Visualizer/scripts/kiosk/install_kiosk.sh` y
   `sudo reboot`. Desde entonces, al encender se abre el modo táctil a pantalla completa.
7. **Comprobaciones** del primer encendido: la lista está en la guía.

Para el día a día, cada vez que cambies algo en el Mac basta con volver a ejecutar
`scripts/deploy/deploy.sh`. Nunca borra los usuarios, el progreso ni los ajustes de la Pi.

## 8. Cosas para revisar

Al hacer las capturas encontré y arreglé dos fallos:

- **Ninguna canción cargaba con una carpeta de canciones nueva**, porque faltaba la subcarpeta
  `Songs/cache/` que usa el motor. Ahora se crea sola.
- **La pantalla de práctica no cabía en 800×480**: la velocidad quedaba fuera y EMPEZAR salía
  cortado. Lo causaba un estilo de la página de Luces que tenía el mismo nombre. Ya cabe
  entera.

Detalles que quizá quieras cambiar después de verlos en la Pi:

- **Partitura**: las notas son pequeñas y los nombres (Do, Re…) dentro de cada nota apenas se
  leen a 800×480. Se podrían hacer más grandes o poner el nombre debajo de la nota.
- **Curso**: la etiqueta «Siguiente» puede quedar fuera de la pantalla y hay que desplazarse
  para verla. Se podría abrir el curso ya colocado en la siguiente lección.
- **Nombres de los géneros**: el catálogo usa los largos («Tradicional e infantil») y
  Administración los cortos («Infantil»). Son los mismos géneros con otro nombre.
- **Temas y avatares**: los 6 temas y los 20 avatares.
