"""Release notes in a small Flask app with Flask-Login."""

from pathlib import Path

import pytest
from flask import Flask, render_template
from flask_login import LoginManager, UserMixin, login_user

from nldcsc.flask_plugins.release_notes import init_release_notes
from nldcsc.flask_plugins.release_notes.notes import find_latest_note, render_note

LATEST = "# 18-09-2026\n\n## What's New\n\n- New RSS limits. [Read more...](../usage/contents/rss)\n"


class User(UserMixin):
    def __init__(self, seen):
        self.id = "reader"
        self.seen = seen


@pytest.fixture
def notes_dir(tmp_path) -> Path:
    (tmp_path / "index.md").write_text("# Release Notes\n")
    (tmp_path / "20-08-2026.md").write_text("# 20-08-2026\n\n- Older release\n")
    (tmp_path / "18-09-2026.md").write_text(LATEST)
    return tmp_path


@pytest.fixture
def user():
    return User(seen="")


def make_client(notes_dir, user, docs_url="/docs/", **options):
    app = Flask(__name__)
    app.config.update(SECRET_KEY="test", TESTING=True)
    LoginManager(app).user_loader(lambda user_id: user)

    def set_seen(account, digest):
        account.seen = digest

    init_release_notes(
        app,
        notes_dir=notes_dir,
        get_seen=lambda account: account.seen,
        set_seen=set_seen,
        docs_url=lambda account: docs_url,
        **options,
    )

    @app.get("/")
    def page():
        return render_template("release_notes/modal.html")

    @app.post("/login")
    def login():
        login_user(user)
        return "ok"

    return app.test_client()


@pytest.fixture
def client(notes_dir, user):
    return make_client(notes_dir, user)


def test_picks_the_newest_date_instead_of_the_largest_filename(notes_dir):
    note = find_latest_note(notes_dir)

    assert note.name == "18-09-2026"
    assert note.released.isoformat() == "2026-09-18"
    assert note.body.startswith("## What's New")


@pytest.mark.parametrize("filename", ["index.md", "31-02-2026.md", "01-01-2027.txt"])
def test_ignores_invalid_filenames(tmp_path, filename):
    (tmp_path / filename).write_text("# Release Notes\n")

    assert find_latest_note(tmp_path) is None


def test_returns_none_for_a_missing_directory(tmp_path):
    assert find_latest_note(tmp_path / "missing") is None


@pytest.mark.parametrize(
    "filename, changed", [("18-09-2026.md", True), ("20-08-2026.md", False)]
)
def test_only_changes_to_the_latest_note_affect_the_digest(
    notes_dir, filename, changed
):
    before = find_latest_note(notes_dir)

    (notes_dir / filename).write_text(LATEST + "- One more feature\n")
    after = find_latest_note(notes_dir)

    assert (before.digest != after.digest) is changed


@pytest.mark.parametrize(
    "link, expected",
    [
        ("../../guide", "/docs/guide.html"),
        ("../../guide.md?v=2#limits", "/docs/guide.html?v=2#limits"),
        ("../../guide.html#limits", "/docs/guide.html#limits"),
        ("#limits", "/docs/release-notes/contents/01-01-2027.html#limits"),
        ("https://example.test/page", "https://example.test/page"),
    ],
)
def test_resolves_links_from_the_note_page(tmp_path, link, expected):
    (tmp_path / "01-01-2027.md").write_text(f"[Details]({link})")
    note = find_latest_note(tmp_path)

    html = render_note(note, "/docs/", "release-notes/contents/")

    assert f'href="{expected}"' in html
    assert 'target="_blank"' in html


def test_without_docs_access_only_external_links_remain_clickable(tmp_path):
    (tmp_path / "01-01-2027.md").write_text(
        "[**Guide**](../guide) [Site](https://example.test)"
    )
    note = find_latest_note(tmp_path)

    html = render_note(note, None, "release-notes/")

    assert "<strong>Guide</strong>" in html
    assert "../guide" not in html
    assert html.count("<a ") == html.count("</a>") == 1
    assert 'href="https://example.test"' in html


def test_escapes_raw_html(tmp_path):
    (tmp_path / "01-01-2027.md").write_text("<script>alert(1)</script>")
    note = find_latest_note(tmp_path)

    html = render_note(note, "/docs/", "release-notes/")

    assert "&lt;script&gt;" in html


def test_shows_only_the_latest_note_to_an_existing_user(client):
    client.post("/login")

    html = client.get("/").get_data(as_text=True)

    assert 'id="release_notes_modal"' in html
    assert "New RSS limits." in html
    assert "Older release" not in html
    assert 'href="/docs/release-notes/index.html"' in html


def test_renders_nothing_for_anonymous_users(client):
    assert not client.get("/").data.strip()


def test_first_login_skips_the_current_note(client, user, notes_dir):
    user.seen = None

    client.post("/login")
    html = client.get("/").data

    assert user.seen == find_latest_note(notes_dir).digest
    assert not html.strip()


def test_missing_directory_does_not_change_read_status(tmp_path, user):
    user.seen = None
    client = make_client(tmp_path / "missing", user)

    client.post("/login")
    html = client.get("/").data

    assert user.seen is None
    assert not html.strip()


def test_disabled_modal_cannot_be_shown_or_marked_seen(notes_dir, user):
    client = make_client(notes_dir, user, enabled=False)
    digest = find_latest_note(notes_dir).digest
    client.post("/login")

    html = client.get("/").data
    response = client.post("/release-notes/seen", json={"digest": digest})

    assert not html.strip()
    assert response.status_code == 409
    assert user.seen == ""


def test_hides_docs_links_without_permission(notes_dir, user):
    client = make_client(notes_dir, user, docs_url=None)
    client.post("/login")

    html = client.get("/").get_data(as_text=True)

    assert "Read more..." in html
    assert "All release notes" not in html
    assert "/docs/" not in html


def test_dismissing_the_latest_note_hides_it_on_subsequent_pages(
    client, user, notes_dir
):
    digest = find_latest_note(notes_dir).digest
    client.post("/login")

    response = client.post("/release-notes/seen", json={"digest": digest})
    html = client.get("/").data

    assert response.status_code == 200
    assert user.seen == digest
    assert not html.strip()


@pytest.mark.parametrize(
    "body", [None, {}, {"digest": None}, ["bad"], 42, {"digest": "old"}]
)
def test_rejects_missing_or_outdated_digest(client, user, body):
    client.post("/login")

    response = client.post("/release-notes/seen", json=body)

    assert response.status_code == 409
    assert user.seen == ""


def test_mark_seen_requires_login(client):
    response = client.post("/release-notes/seen", json={"digest": "x"})

    assert response.status_code == 401


@pytest.mark.parametrize("suffix", ["css", "min.css", "js", "min.js"])
def test_serves_assets_under_the_application_prefix(notes_dir, user, suffix):
    client = make_client(notes_dir, user, url_prefix="/portal")

    response = client.get(f"/portal/release-notes/static/release_notes.{suffix}")

    assert response.status_code == 200
    assert response.data


def test_apps_use_their_own_docs_root_and_url_prefix(notes_dir, user):
    client = make_client(notes_dir, user, docs_url="/portal/docs", url_prefix="/portal")
    other = make_client(notes_dir, User(""), docs_url="/other/docs/")
    other.post("/login")
    client.post("/login")

    html = client.get("/").get_data(as_text=True)

    assert b"/other/docs/release-notes/index.html" in other.get("/").data
    assert 'data-seen-url="/portal/release-notes/seen"' in html
    assert 'href="/portal/docs/release-notes/index.html"' in html
    assert 'href="/portal/docs/usage/contents/rss.html"' in html
