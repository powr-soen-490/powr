# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Renders the email templates in templates/<name>/: subject.txt, body.html and body.txt."""

from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateNotFound

TEMPLATES_DIR = Path(__file__).parent / "templates"


class EmailTemplateError(Exception):
    """The template does not exist, or the data is missing a value it uses."""


@lru_cache
def _environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        # HTML bodies escape every value, so a restaurant name cannot inject markup.
        autoescape=lambda name: name is not None and name.endswith(".html"),
        # A missing value is a mistake in the caller, not an empty string.
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )


def render(template: str, data: Mapping[str, Any]) -> tuple[str, str, str]:
    """Returns (subject, html, text) for the named template filled with ``data``."""
    if not template.isidentifier():
        raise EmailTemplateError(f"Invalid email template name: {template!r}")
    environment = _environment()
    try:
        subject = environment.get_template(f"{template}/subject.txt").render(data)
        html = environment.get_template(f"{template}/body.html").render(data)
        text = environment.get_template(f"{template}/body.txt").render(data)
    except TemplateNotFound as exc:
        raise EmailTemplateError(f"Unknown email template: {template!r}") from exc
    except Exception as exc:  # StrictUndefined raises UndefinedError, among others.
        raise EmailTemplateError(f"Could not render email template {template!r}: {exc}") from exc
    # A subject is one line: collapse any line break a value brought in.
    return " ".join(subject.split()), html, text
