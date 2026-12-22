"""Read dated Markdown files and resolve links to the built documentation."""

import hashlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from posixpath import splitext
from urllib.parse import urljoin, urlsplit

from markdown_it import MarkdownIt


@dataclass(frozen=True)
class ReleaseNote:
    name: str
    released: date
    body: str
    digest: str


def find_latest_note(notes_dir: Path) -> ReleaseNote | None:
    """Select the newest DD-MM-YYYY.md file, ignoring files like index.md."""
    dated = []
    for path in notes_dir.glob("*.md"):
        try:
            released = date.strptime(path.stem, "%d-%m-%Y")
        except ValueError:
            continue
        dated.append((released, path))

    if not dated:
        return None

    released, path = max(dated)
    raw = path.read_bytes()
    body = raw.decode("utf-8").strip()
    if body.startswith("# "):
        body = body.partition("\n")[2].strip()

    return ReleaseNote(path.stem, released, body, hashlib.sha256(raw).hexdigest())


def _link_url(href: str, page_url: str | None) -> str | None:
    parts = urlsplit(href)
    if parts.scheme or href.startswith("/"):
        return href
    if not page_url:
        return None

    path = parts.path
    stem, suffix = splitext(path)
    if path and not path.endswith("/") and suffix in ("", ".md"):
        path = stem + ".html"
    return urljoin(page_url, parts._replace(path=path).geturl())


def render_note(note: ReleaseNote, docs_url: str | None, page_prefix: str) -> str:
    """Keep the text of relative links when the user cannot open the docs."""
    page_url = f"{docs_url}{page_prefix}{note.name}.html" if docs_url else None
    md = MarkdownIt("commonmark", {"html": False})
    tokens = md.parse(note.body)

    for block in tokens:
        hide_link = False
        for token in block.children or ():
            if token.type == "link_open":
                href = _link_url(token.attrGet("href"), page_url)
                hide_link = href is None
                token.hidden = hide_link
                if href is not None:
                    token.attrSet("href", href)
                    token.attrSet("target", "_blank")
                    token.attrSet("rel", "noopener noreferrer")
            elif token.type == "link_close":
                token.hidden = hide_link

    return md.renderer.render(tokens, md.options, {})
