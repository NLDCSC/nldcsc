# Release notes modal

Show the latest Markdown release note once per signed-in Flask user.

- [Install](#install)
- [Connect Flask](#connect-flask)
- [Publish a note](#publish-a-note)

## Install

Use Python 3.14 and Flask-Login. Load Bootstrap 4 with jQuery or Bootstrap 5 in your base template.

```sh
python -m pip install "nldcsc[release_notes]"
```

Add a nullable `release_notes_seen` string to your user model. Set it to `''` for existing users.
New accounts start with `NULL` and skip the current note on first login.

Example Alembic upgrade for a `users` table

```python
op.add_column("users", sa.Column("release_notes_seen", sa.String(128), nullable=True))
op.execute("UPDATE users SET release_notes_seen = ''")
```

## Connect Flask

In your app factory, after setting up Flask-Login, pass the note directory and two functions
that read and save the user's last seen note. This example uses Flask-SQLAlchemy.

```python
from pathlib import Path
from nldcsc.flask_plugins.release_notes import init_release_notes

def save_seen(user, digest):
    user.release_notes_seen = digest
    db.session.commit()

init_release_notes(
    app,
    notes_dir=Path(app.root_path).parent / "docs/source/release-notes",
    get_seen=lambda user: user.release_notes_seen,
    set_seen=save_seen,
    docs_url=lambda user: "/docs/",
    url_prefix=app.config.get("WEB_ROOT", ""),
)
```

Return `None` from `docs_url` for users without access. They see the text without documentation links.
Pass `enabled=False` to turn off the modal.

Include the modal once before `</body>`. It loads its own CSS and JavaScript.

```jinja
{% include "release_notes/modal.html" %}
```

## Publish a note

Add a `DD-MM-YYYY.md` file to `notes_dir`. Ship it with the app and restart the web service.
The modal uses the latest date and skips the first title. Editing the latest file shows it again.

Relative links use the note's location in the built docs. The index is `release-notes/index.html`.
For Racoon, use `docs/source/release-notes/contents/` and pass `page_prefix="release-notes/contents/"`.
