"""Show the latest release note once per signed-in Flask user."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from flask import Blueprint, Flask, jsonify, request
from flask_login import current_user, login_required, user_logged_in

from .notes import find_latest_note, render_note


def init_release_notes(
    app: Flask,
    *,
    notes_dir: Path,
    get_seen: Callable[[Any], str | None],
    set_seen: Callable[[Any, str], None],
    docs_url: Callable[[Any], str | None],
    page_prefix: str = "release-notes/",
    url_prefix: str = "",
    enabled: bool = True,
) -> None:
    """Register the modal. A missing digest (None) indicates a new account."""
    note = find_latest_note(notes_dir) if enabled else None
    if enabled and note is None:
        app.logger.warning("No release notes found in %s", notes_dir)

    blueprint = Blueprint(
        "release_notes",
        __name__,
        template_folder="templates",
        static_folder="static",
        static_url_path="/release-notes/static",
    )

    @blueprint.app_template_global()
    def release_notes_modal() -> dict | None:
        if note is None or not current_user.is_authenticated:
            return None
        if get_seen(current_user) in (None, note.digest):
            return None

        root = docs_url(current_user)
        if root:
            root = root.rstrip("/") + "/"
        return {
            "note": note,
            "html": render_note(note, root, page_prefix),
            "index_url": f"{root}release-notes/index.html" if root else None,
        }

    @blueprint.post("/release-notes/seen")
    @login_required
    def mark_seen():
        payload = request.get_json(silent=True)
        digest = payload.get("digest") if isinstance(payload, dict) else None
        if note is None or digest != note.digest:
            return jsonify(status="outdated"), 409

        set_seen(current_user, note.digest)
        return jsonify(status="ok")

    @user_logged_in.connect_via(app)
    def on_login(sender, user, **extra):
        if note is not None and get_seen(user) is None:
            set_seen(user, note.digest)

    app.register_blueprint(blueprint, url_prefix=url_prefix)
