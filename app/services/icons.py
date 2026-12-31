"""Lucide icons (ISC licence) from one bundled sprite, app/static/icons.svg."""
import re
from functools import lru_cache

from markupsafe import Markup

from app.config import BASE_DIR


@lru_cache
def names() -> frozenset[str]:
    return frozenset(re.findall(r'<symbol id="([^"]+)"', (BASE_DIR / "static" / "icons.svg").read_text()))


def icon(name: str, css: str = "") -> Markup:
    if name not in names():
        raise KeyError(f"Icon '{name}' is not in the sprite")
    return Markup(f'<svg class="icon {css}" aria-hidden="true"><use href="/static/icons.svg#{name}"></use></svg>')
