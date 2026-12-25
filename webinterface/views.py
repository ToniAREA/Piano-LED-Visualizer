from webinterface import webinterface, app_state
from functools import wraps

from flask import render_template, request, jsonify, redirect, session, url_for
import os
import subprocess

import time

ALLOWED_EXTENSIONS = {'mid', 'musicxml', 'mxl', 'xml', 'abc'}


def _get_app_version():
    # Commit of the code that is running, read once at startup so it changes
    # only after an update has been followed by a restart.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        result = subprocess.run(
            ["git", "-c", "safe.directory=*", "-C", root, "log", "-1", "--format=%h · %cs"],
            capture_output=True, text=True, timeout=5,
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


APP_VERSION = _get_app_version()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@webinterface.before_request
def before_request():
    excluded_routes = ['/api/get_homepage_data', '/api/get_system_time', '/api/get_led_power']

    # Check if the current request path is in the excluded_routes list
    if request.path not in excluded_routes:
        app_state.menu.last_activity = time.time()
        app_state.menu.is_idle_animation_running = False
        # Update state manager for user activity
        if app_state.state_manager:
            app_state.state_manager.update_user_activity()


def adult_only_page(view):
    """Old web pages are hidden: only an adult session sees them.

    No PIN yet -> first-PIN screen; PIN set but no adult session -> touch picker.
    Only «/» redirects: the other pages are fragments that the old SPA loads with XHR
    and injects into the page, so a lapsed session answers 403 JSON and admin_pin.js
    shows its PIN modal instead of the touch picker being injected.
    """
    @wraps(view)
    def wrapper(*args, **kwargs):
        auth = getattr(app_state, "admin_auth", None)
        if auth is None or not auth.is_pin_set():
            if request.path != "/":
                error = "pin_not_set" if auth is not None else "admin_required"
                return jsonify(success=False, error=error), 403
            return redirect(url_for("touch_first_pin_page"))
        if not auth.is_admin(session):
            if request.path != "/":
                return jsonify(success=False, error="admin_required"), 403
            return redirect(url_for("touch_home"))
        return view(*args, **kwargs)
    return wrapper


@webinterface.route('/')
@adult_only_page
def index():
    if "antigua" not in request.args:      # the bare address opens our screens, also for an adult
        return redirect(url_for("touch_home"))
    return render_template('index.html')


@webinterface.route('/home')
@adult_only_page
def home():
    return render_template('home.html', app_version=APP_VERSION)


@webinterface.route('/ledsettings')
@adult_only_page
def ledsettings():
    return render_template('ledsettings.html')


@webinterface.route('/ledanimations')
@adult_only_page
def ledanimations():
    return render_template('ledanimations.html')


@webinterface.route('/songs')
@adult_only_page
def songs():
    return render_template('songs.html')


@webinterface.route('/sequences')
@adult_only_page
def sequences():
    return render_template('sequences.html')


@webinterface.route('/ports')
@adult_only_page
def ports():
    return render_template('ports.html')


@webinterface.route('/network')
@adult_only_page
def network():
    return render_template('network.html')


@webinterface.route('/practice')
@adult_only_page
def practice():
    return render_template('practice.html')


@webinterface.route('/upload', methods=['POST'])
def upload_file():
    if request.method == 'POST':
        if 'file' not in request.files:
            return jsonify(success=False, error="no file")
        file = request.files['file']
        filename = file.filename
        if os.path.exists("Songs/" + filename):
            return jsonify(success=False, error="file already exists", song_name=filename)
        if not allowed_file(file.filename):
            return jsonify(success=False, error="not a midi file", song_name=filename)

        filename = filename.replace("'", "")
        file.save(os.path.join(webinterface.config['UPLOAD_FOLDER'], filename))
        return jsonify(success=True, reload_songs=True, song_name=filename)
