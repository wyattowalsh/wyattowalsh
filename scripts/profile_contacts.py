"""Render the profile's contact buttons from its published, offline brand artwork."""

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from defusedxml import ElementTree

from .config import ReadmeSocialLink

_SHARED_ASSETS = Path(__file__).resolve().parents[1] / ".github/assets/img/readme"
_SVG = "{http://www.w3.org/2000/svg}"
# Only brands with checked-in artwork render as cards.
_ARTWORK = {
    ("w4w.dev", "w4w.dev"): ("w4w-dev", "", "Wyatt Walsh’s website, w4w.dev"),
    ("linkedin.com", "LinkedIn"): (
        "linkedin",
        "/in/wyattowalsh",
        "Wyatt Walsh on LinkedIn",
    ),
    ("kaggle.com", "Kaggle"): ("kaggle", "/wyattowalsh", "Wyatt Walsh on Kaggle"),
    ("x.com", "X.com"): ("x-com", "/wyattowalsh", "Wyatt Walsh on X"),
}


def _anchor(link: ReadmeSocialLink, body: str) -> str:
    return f'<a href="{escape(link.url, quote=True)}">{body}</a>'


def native_contact_links(links: Sequence[ReadmeSocialLink]) -> str:
    return " · ".join(_anchor(link, escape(link.label)) for link in links)


def _button(filename: str) -> str:
    svg = (_SHARED_ASSETS / filename).read_text(encoding="utf-8")
    original = ElementTree.fromstring(svg)
    image = original.find(f"{_SVG}image")
    line = original.find(f"{_SVG}rect[@height='3']")
    icon = image.get("href", "") if image is not None else ""
    accent = line.get("fill", "") if line is not None else ""
    if (
        original.tag != f"{_SVG}svg"
        or original.get("viewBox") != "0 0 140 130"
        or not icon.startswith(("data:image/png;base64,", "data:image/svg+xml;base64,"))
        or not accent
    ):
        raise ValueError(f"Missing published contact artwork in {filename}")
    return svg


@dataclass(frozen=True)
class ContactSections:
    opening: str
    footer: str
    files: dict[str, str]


def render_profile_contacts(
    links: Sequence[ReadmeSocialLink], directory: Path, *, images: bool
) -> ContactSections:
    """Prepare both sections and their complete SVG family before publishing."""
    footer = native_contact_links(links)
    if not images:
        return ContactSections(footer, footer, {})

    buttons = []
    files = {}
    for link in links:
        target = urlsplit(link.url)
        host = (target.hostname or "").removeprefix("www.")
        artwork = _ARTWORK.get((host, link.label))
        if artwork is None:
            buttons.append(_anchor(link, escape(link.label)))
            continue
        slug, profile_path, profile_alt = artwork
        alt = escape(
            profile_alt if target.path.rstrip("/") == profile_path else link.label
        )
        filename = f"connect-{slug}.svg"
        files[filename] = _button(filename)
        src = escape((directory / filename).as_posix(), quote=True)
        buttons.append(_anchor(link, f'<img src="{src}" width="132" alt="{alt}"/>'))

    opening = (
        '<p align="center">\n  ' + "\n  ".join(buttons) + "\n</p>" if files else footer
    )
    return ContactSections(opening, footer, files)
