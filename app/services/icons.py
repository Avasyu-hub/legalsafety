"""Inline Lucide icons (ISC licence), read from one small bundled file."""
import json
from functools import lru_cache

from markupsafe import Markup

from app.config import BASE_DIR


@lru_cache
def _all() -> dict[str, str]:
    return json.loads((BASE_DIR / "static" / "icons.json").read_text())


def icon(name: str, css: str = "") -> Markup:
    body = _all()[name]  # a typo should fail loudly in tests
    return Markup(f'<svg class="icon {css}" viewBox="0 0 24 24" aria-hidden="true">{body}</svg>')
