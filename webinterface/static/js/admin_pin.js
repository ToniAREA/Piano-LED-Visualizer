/**
 * Admin PIN prompt for the classic web interface.
 *
 * The server answers adult-only calls with 403 {"success": false, "error": "admin_required"}
 * (or "pin_not_set"). This script intercepts fetch, XMLHttpRequest and jQuery $.ajax,
 * shows ONE shared PIN modal, and then:
 *   - fetch / $.ajax: replays the original request once after a correct PIN;
 *   - XMLHttpRequest: cannot be replayed (callers' handlers are bound to the original
 *     object), so it shows a toast asking the user to press the button again.
 * Load it before any other script, without defer.
 */
(function () {
    'use strict';

    var LOGIN_URL = '/touch/api/admin/login';
    var FIRST_PIN_URL = '/touch/api/admin/first_pin';
    var PIN_RE = /^\d{4,8}$/;

    var origFetch = window.fetch ? window.fetch.bind(window) : null;
    var pending = null; // shared promise<boolean> while the modal is open

    // Background/automatic requests that must never pop the modal: their 403 passes through untouched.
    var SILENT_PATHS = ['/api/get_logs'];

    function isSilent(url) {
        try {
            var path = new URL(String(url && url.url ? url.url : url), location.href).pathname.replace(/\/+$/, '');
            return SILENT_PATHS.indexOf(path) !== -1;
        } catch (e) { return false; }
    }

    function isAdminError(status, body) {
        if (status !== 403 || !body) return null;
        var err = body.error;
        return (err === 'admin_required' || err === 'pin_not_set') ? err : null;
    }

    function parseJson(text) {
        try { return JSON.parse(text); } catch (e) { return null; }
    }

    // ---- toast -----------------------------------------------------------
    function toast(message) {
        var el = document.createElement('div');
        el.setAttribute('role', 'status');
        el.textContent = message;
        el.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);' +
            'z-index:2147483647;background:#1e293b;color:#f1f5f9;padding:12px 20px;' +
            'border-radius:10px;border:1px solid #475569;font:500 15px system-ui,sans-serif;' +
            'box-shadow:0 8px 24px rgba(0,0,0,.45);max-width:90vw;text-align:center';
        (document.body || document.documentElement).appendChild(el);
        setTimeout(function () { el.remove(); }, 3500);
    }

    // ---- modal -----------------------------------------------------------
    function h(tag, css, text) {
        var el = document.createElement(tag);
        if (css) el.style.cssText = css;
        if (text !== undefined) el.textContent = text;
        return el;
    }

    var INPUT_CSS = 'width:100%;box-sizing:border-box;padding:12px;margin:6px 0;font:600 22px system-ui,sans-serif;' +
        'letter-spacing:.3em;text-align:center;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:8px';
    var BTN_CSS = 'flex:1;padding:12px 0;font:600 16px system-ui,sans-serif;border-radius:8px;cursor:pointer;border:1px solid #475569;';

    function postJson(url, payload) {
        return origFetch(url, {
            method: 'POST', credentials: 'same-origin',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        }).then(function (r) {
            return r.json().catch(function () { return {}; }).then(function (b) { return {status: r.status, body: b}; });
        });
    }

    function showModal(reason) {
        return new Promise(function (resolve) {
            var createMode = reason === 'pin_not_set';
            var overlay = h('div', 'position:fixed;inset:0;z-index:2147483646;background:rgba(2,6,23,.75);' +
                'display:flex;align-items:center;justify-content:center;padding:16px');
            var form = h('form', 'background:#1e293b;color:#f1f5f9;border:1px solid #475569;border-radius:14px;' +
                'padding:24px;width:100%;max-width:340px;box-shadow:0 20px 50px rgba(0,0,0,.6);font-family:system-ui,sans-serif');
            form.setAttribute('role', 'dialog');
            form.setAttribute('aria-modal', 'true');
            form.noValidate = true;

            form.appendChild(h('h2', 'margin:0 0 6px;font-size:20px',
                createMode ? 'Crea el PIN de administrador' : 'PIN de administrador'));
            form.appendChild(h('p', 'margin:0 0 10px;font-size:14px;color:#94a3b8',
                createMode ? 'Aún no hay PIN. Elige uno de 4 a 8 dígitos.' : 'Esta acción es solo para adultos.'));

            function pinInput(label) {
                var inp = h('input', INPUT_CSS);
                inp.type = 'password';
                inp.inputMode = 'numeric';
                inp.pattern = '[0-9]*';
                inp.maxLength = 8;
                inp.autocomplete = 'off';
                inp.setAttribute('aria-label', label);
                inp.placeholder = label;
                inp.addEventListener('input', function () { inp.value = inp.value.replace(/\D/g, ''); });
                form.appendChild(inp);
                return inp;
            }
            var pin = pinInput('PIN');
            var pin2 = createMode ? pinInput('Repite el PIN') : null;

            var msg = h('div', 'min-height:20px;margin:6px 0;font-size:14px;color:#fca5a5');
            msg.setAttribute('aria-live', 'polite');
            form.appendChild(msg);

            var row = h('div', 'display:flex;gap:10px;margin-top:6px');
            var cancel = h('button', BTN_CSS + 'background:#334155;color:#f1f5f9', 'Cancelar');
            cancel.type = 'button';
            var ok = h('button', BTN_CSS + 'background:#2563eb;border-color:#2563eb;color:#fff', 'Entrar');
            ok.type = 'submit';
            row.appendChild(cancel);
            row.appendChild(ok);
            form.appendChild(row);
            overlay.appendChild(form);

            var timer = null;
            function done(result) {
                if (timer) clearInterval(timer);
                document.removeEventListener('keydown', onKey, true);
                overlay.remove();
                if (!result) toast('Requiere PIN de administrador');
                resolve(result);
            }
            function onKey(e) { if (e.key === 'Escape') done(false); }
            document.addEventListener('keydown', onKey, true);
            cancel.addEventListener('click', function () { done(false); });

            function lockCountdown(seconds) {
                if (timer) clearInterval(timer);
                var left = Math.max(1, Math.ceil(seconds));
                ok.disabled = true;
                msg.textContent = 'Bloqueado ' + left + ' s';
                timer = setInterval(function () {
                    left -= 1;
                    if (left <= 0) {
                        clearInterval(timer); timer = null;
                        ok.disabled = false; msg.textContent = '';
                    } else {
                        msg.textContent = 'Bloqueado ' + left + ' s';
                    }
                }, 1000);
            }

            form.addEventListener('submit', function (e) {
                e.preventDefault();
                if (ok.disabled) return;
                msg.textContent = '';
                if (!PIN_RE.test(pin.value)) { msg.textContent = 'El PIN debe tener de 4 a 8 dígitos'; return; }
                if (createMode && pin.value !== pin2.value) { msg.textContent = 'Los PIN no coinciden'; return; }
                ok.disabled = true;
                postJson(createMode ? FIRST_PIN_URL : LOGIN_URL, {pin: pin.value}).then(function (r) {
                    ok.disabled = false;
                    if (r.status === 200 && r.body && r.body.success) { done(true); return; }
                    var err = r.body && r.body.error;
                    if (r.status === 429 || err === 'locked') { lockCountdown(r.body.locked_seconds || 60); }
                    else if (err === 'wrong_pin') { msg.textContent = 'PIN incorrecto'; pin.value = ''; pin.focus(); }
                    else if (err === 'invalid_pin') { msg.textContent = 'El PIN debe tener de 4 a 8 dígitos'; }
                    else if (err === 'pin_already_set') {
                        // Someone else created the PIN meanwhile: continue as a normal login.
                        if (timer) clearInterval(timer);
                        document.removeEventListener('keydown', onKey, true);
                        overlay.remove();
                        showModal('admin_required').then(resolve);
                    }
                    else { msg.textContent = 'No se pudo comprobar el PIN'; }
                }).catch(function () {
                    ok.disabled = false;
                    msg.textContent = 'Sin conexión con el servidor';
                });
            });

            (document.body || document.documentElement).appendChild(overlay);
            pin.focus();
        });
    }

    /** One modal at a time; concurrent 403s share the same promise<boolean>. */
    function askPin(reason) {
        if (!pending) {
            pending = showModal(reason).then(function (r) { pending = null; return r; },
                                             function () { pending = null; return false; });
        }
        return pending;
    }

    // ---- fetch -----------------------------------------------------------
    if (origFetch) {
        window.fetch = function (input, init) {
            var replayInput = input;
            try { if (input instanceof Request) replayInput = input.clone(); } catch (e) { /* body used */ }
            var silent = isSilent(input);
            return origFetch(input, init).then(function (resp) {
                if (resp.status !== 403 || silent) return resp;
                return resp.clone().text().then(function (text) {
                    var reason = isAdminError(resp.status, parseJson(text));
                    if (!reason) return resp;
                    return askPin(reason).then(function (ok) {
                        return ok ? origFetch(replayInput, init) : resp;
                    });
                }, function () { return resp; });
            });
        };
    }

    // ---- XMLHttpRequest (no replay) ------------------------------------------
    var origSend = XMLHttpRequest.prototype.send;
    var origOpen = XMLHttpRequest.prototype.open;
    var inJqueryAjax = false;
    XMLHttpRequest.prototype.open = function (method, url) {
        this.__adminPinSilent = isSilent(url);
        return origOpen.apply(this, arguments);
    };
    XMLHttpRequest.prototype.send = function () {
        var xhr = this;
        if (inJqueryAjax) xhr.__adminPinHandled = true;
        xhr.addEventListener('loadend', function () {
            if (xhr.status !== 403 || xhr.__adminPinHandled || xhr.__adminPinSilent) return;
            if (xhr.responseType !== '' && xhr.responseType !== 'text') return;
            var reason = isAdminError(xhr.status, parseJson(xhr.responseText));
            if (!reason) return;
            askPin(reason).then(function (ok) { if (ok) toast('Listo. Vuelve a pulsar el botón.'); });
        });
        return origSend.apply(xhr, arguments);
    };

    // ---- jQuery $.ajax (loaded later, with defer) --------------------------------
    function patchJquery() {
        var $ = window.jQuery;
        if (!$ || $.__adminPinPatched) return;
        $.__adminPinPatched = true;
        var origAjax = $.ajax;
        // jQuery calls xhr.send synchronously inside $.ajax; flag those so the XHR hook skips them.
        function callAjax(url, opts) {
            inJqueryAjax = true;
            try { return url !== undefined ? origAjax.call($, url, opts) : origAjax.call($, opts); }
            finally { inJqueryAjax = false; }
        }
        $.ajax = function (url, options) {
            var opts = options || {};
            if (typeof url === 'object') { opts = url; url = undefined; }
            var replayOpts = $.extend({}, opts);
            if (isSilent(url !== undefined ? url : opts.url)) return callAjax(url, opts);
            var jq = callAjax(url, opts);
            if (replayOpts.__adminPinReplay) return jq;
            jq.fail(function (x) {
                var reason = isAdminError(x.status, parseJson(x.responseText));
                if (!reason) return;
                askPin(reason).then(function (ok) {
                    if (!ok) return;
                    replayOpts.__adminPinReplay = true;
                    callAjax(url, replayOpts);
                });
            });
            return jq;
        };
    }
    document.addEventListener('DOMContentLoaded', patchJquery);
    window.addEventListener('load', patchJquery);

    // ---- way back to the touch UI ------------------------------------------------
    // «Web antigua» in the touch admin Sistema screen opens this interface with the admin session
    // still on. This fixed button ends that session and goes back to the touch picker,
    // so the kiosk is never left on the full web with adult rights. Bottom-right: the left
    // corner holds the old UI's sidebar buttons; here it only covers the footer's GitHub link.
    var TOUCH_URL = '/touch';
    var LOGOUT_URL = '/touch/api/admin/logout';

    function addTouchButton() {
        if (document.getElementById('plv-back-to-touch')) return;
        var btn = h('button', 'position:fixed;right:8px;bottom:8px;z-index:2147483000;min-width:64px;' +
            'min-height:64px;padding:0 18px;border-radius:14px;border:1px solid #475569;background:#1e293b;' +
            'color:#f1f5f9;font:600 17px system-ui,sans-serif;box-shadow:0 6px 18px rgba(0,0,0,.45);' +
            'cursor:pointer;touch-action:manipulation', '\u2190 Modo t\u00e1ctil');
        btn.id = 'plv-back-to-touch';
        btn.type = 'button';
        btn.setAttribute('aria-label', 'Volver al modo táctil (cierra la sesión de administración)');
        btn.addEventListener('click', function () {
            btn.disabled = true;
            var go = function () { window.location.href = TOUCH_URL; };
            postJson(LOGOUT_URL, {}).then(go, go);
        });
        (document.body || document.documentElement).appendChild(btn);
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', addTouchButton);
    else addTouchButton();
})();
