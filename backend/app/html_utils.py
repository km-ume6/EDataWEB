"""HTML helpers for sub-path deployment (IIS /E-Data etc.)."""
from __future__ import annotations

from pathlib import Path

from fastapi.responses import HTMLResponse

from .settings import ROOT_PATH


def web_path(path: str) -> str:
    """Prefix absolute web path with ROOT_PATH."""
    if not path.startswith("/"):
        path = "/" + path
    return f"{ROOT_PATH}{path}"


def inject_html(html: str) -> str:
    if not ROOT_PATH:
        return html
    if 'name="denshi-base"' in html:
        return html
    return html.replace("<head>", f'<head>\n<meta name="denshi-base" content="{ROOT_PATH}">\n', 1)


def serve_html_file(path: Path) -> HTMLResponse:
    if not path.exists():
        return HTMLResponse(f"<p>Not found: {path.name}</p>", status_code=404)
    return HTMLResponse(inject_html(path.read_text(encoding="utf-8")))
