# Actualizaciones desde el fork — plan

**Spec:** Docs/superpowers/specs/2026-12-21-actualizaciones-desde-el-fork-design.md
**Ejecución:** nativa (Toni pidió hacerlo todo de corrido).

## Restricciones globales
- URL fija `https://github.com/ToniAREA/Piano-LED-Visualizer.git`, rama `master`.
- Nunca `git clean`; conservar `config/sequences.xml`.
- Instalar sólo con PIN de adulto; comprobar al arrancar y cada 24 h.
- No modificar `lib/learnmidi.py`.

## Review Focus
- Sin red / GitHub caído: comprobar debe acabar en `error` legible, sin colgar el servidor.
- La carpeta de la Pi no es un clon git: estado `no_git`, sin excepción.
- Pulsar instalar dos veces: el segundo arranque se rechaza (`busy`).
- Instalar con fallo de pip: no reiniciar; mostrar el aviso.
- Mac / PlatformNull: la sección dice «no disponible en este equipo».

## Tareas
1. `lib/platform.py`: `UPDATE_REPO_URL`, `UPDATE_BRANCH`; `_git` ejecuta como dueño de la carpeta
   (`sudo -u #uid git -C root …`); `check_for_update()` → dict `update_check`
   `{state: up_to_date|available|error|no_git, version, latest, commits, checked_at}`;
   `_update_steps` usa la URL fija, `reset --hard FETCH_HEAD`, guarda/restaura
   `config/sequences.xml`, sin `clean`; tras `finished` con `restart=True`, reinicia el servicio.
   `start_update(restart=False)`. `start_update_checker()` hilo diario.
   Pruebas en `tests/test_platform_update.py` con `subprocess.run` simulado.
2. `webinterface/views_touch.py`: `GET /touch/api/admin/update` (estado de comprobación y de
   instalación), `POST /touch/api/admin/update/check`, `POST /touch/api/admin/update/install`.
   Protegidas por el guard existente (`/touch/api/admin/*`). Pruebas con `make_client`.
3. `visualizer.py` o el arranque: lanzar `start_update_checker()` si existe.
4. UI: sección «Actualizaciones» en `admin_system.html` + lógica en `touch.js`; aviso en la
   tarjeta Sistema de `admin_hub.html`. Prueba de plantilla.
5. Docs: `despliegue.md` (avisos), `modo_tactil.md`, `guia-ilustrada.md`.
