"""Show the latest Markdown release note once per signed-in Flask user."""

from .extension import init_release_notes

__all__ = ["init_release_notes"]
