"""Compact SVG cards and their native text equivalents on the GitHub profile."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from defusedxml import ElementTree
from PIL import ImageFont

from .config import PublicProjectStats, ReadmeProfileProject
from .readme_svg import (
    SvgBlogCardRenderer,
    SvgCard,
    SvgRepoCardRenderer,
    sanitize_blog_title,
)

_CARD_WIDTH = 360


def profile_directory(shared_directory: Path | str) -> Path:
    return Path(shared_directory).parent / "readme-profile"


def replace_family(directory: Path, prefix: str, files: Mapping[str, str]) -> None:
    """Stage the whole family, replace each file atomically, then prune old members."""
    if files:
        directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory, prefix=f".{prefix}-") as tmp:
            staging = Path(tmp)
            for filename, svg in files.items():
                (staging / filename).write_text(svg, encoding="utf-8")
            for filename in files:
                (staging / filename).replace(directory / filename)
    for path in directory.glob(f"{prefix}-*.svg"):
        if path.name not in files:
            path.unlink()


def validate_retained_articles(block: str, directory: Path) -> None:
    """Validate the previous cards when the article feed is unavailable."""
    ns = "{http://www.w3.org/2000/svg}"
    root = ElementTree.fromstring("<section>" + block + "</section>")
    images = root.findall(".//img")
    names = set()
    for image in images:
        path = Path(image.get("src", ""))
        if (
            path.parent != directory
            or not path.match("blog-*.svg")
            or path.is_symlink()
            or not path.is_file()
            or path.name in names
        ):
            raise ValueError("Missing or mismatched retained article card")
        svg = ElementTree.parse(path).getroot()
        title = svg.findtext(ns + "title")
        alt = image.get("alt", "")
        height = svg.get("height", "")
        if (
            svg.tag != ns + "svg"
            or svg.get("width") != str(_CARD_WIDTH)
            or not height.isascii()
            or not height.isdecimal()
            or height.startswith("0")
            or svg.get("viewBox") != f"0 0 {_CARD_WIDTH} {height}"
            or image.get("height", height) != height
            or not title
            or not (alt == title or alt.startswith(title + " · "))
        ):
            raise ValueError("Invalid retained article card")
        names.add(path.name)
    if names != {path.name for path in directory.glob("blog-*.svg")}:
        raise ValueError("Retained article inventory differs from its README links")
    if not names and "No recent posts available." not in block:
        raise ValueError(
            "The unavailable feed has no published article block to retain"
        )


def _display_date(value: date, *, long_month: bool = False) -> str:
    month = value.strftime("%B" if long_month else "%b")
    return f"{month} {value.day}, {value.year}"


def _with_card_details(svg: str, title: str, description: str) -> str:
    # Keep descriptions in the SVG as well as in the Markdown image alternative.
    root, content = svg.split("\n", maxsplit=1)
    root = root.replace('role="img"', 'role="img" aria-describedby="card-detail"')
    return "\n".join(
        [
            root,
            f"<title>{escape(title)}</title>",
            f'<desc id="card-detail">{escape(description)}</desc>',
            content,
            "",
        ]
    )


def _project_card(
    renderer: SvgRepoCardRenderer,
    design: ReadmeProfileProject,
    data: PublicProjectStats,
) -> tuple[str, str]:
    name = design.full_name.split("/")[1]
    summary = " ".join(design.description).strip()
    updated = _display_date(data.updated_on) if data.updated_on else None
    license_id = (
        data.license_spdx
        if data.license_spdx not in {None, "", "NOASSERTION", "OTHER"}
        else None
    )
    counts = f"{data.stars:,} {'star' if data.stars == 1 else 'stars'}"
    meta = [f"★ {data.stars:,}"]
    if data.forks is not None:
        meta.append(f"⑂ {data.forks:,}")
        counts += f", {data.forks:,} {'fork' if data.forks == 1 else 'forks'}"
    if updated is not None:
        meta.append(f"Updated {updated}")

    total = sum(data.languages.values())
    top = sorted(data.languages, key=data.languages.__getitem__, reverse=True)[:2]
    language = top[0] if top else data.language
    if language not in (None, ""):
        meta.append(f"lang:{language}")
    facts = [summary, counts + "."]
    if top:
        labels = []
        for name_in_bar in top:
            share = 100 * data.languages[name_in_bar] / total
            percentage = "<1%" if share < 1 else f"{share:.0f}%"
            labels.append(f"{name_in_bar} {percentage}")
        facts.append(", ".join(labels) + ".")
    elif language not in (None, ""):
        facts.append(language + ".")
    if updated is not None:
        facts.append(f"Updated {updated}.")
    if license_id is not None:
        facts.append(f"{license_id} license.")

    card = SvgCard(
        title=name,
        lines=(summary,),
        meta=tuple(meta),
        background_image=data.thumbnail,
        forks=data.forks,
        languages=data.languages,
        license_spdx=license_id,
    )
    detail = " ".join(facts)
    return _with_card_details(
        renderer.render_card(card), name, detail
    ), f"{name}. {detail}"


def projects_section(
    designs: Sequence[ReadmeProfileProject],
    metadata: Mapping[str, PublicProjectStats],
    directory: Path,
    *,
    images: bool,
    as_of: date,
) -> str:
    renderer = SvgRepoCardRenderer(width=_CARD_WIDTH, height=216)
    topics: dict[str, list[tuple[str, str]]] = defaultdict(list)
    embeds = []
    files = {}
    for design in designs:
        name = design.full_name.split("/")[1]
        url = f"https://github.com/{design.full_name}"
        topics[design.topic].append((name, url))
        if images:
            filename = f"project-{name}.svg"
            files[filename], alt = _project_card(
                renderer, design, metadata[design.full_name]
            )
            embeds.append(
                f'<a href="{url}"><img src="{directory.as_posix()}/{filename}"'
                f' width="{_CARD_WIDTH}" alt="{escape(alt, quote=True)}"></a>'
            )
    replace_family(directory, "project", files)
    index = [
        f"- **{escape(topic)}** — "
        + " · ".join(
            f"[{name}]({url})"
            for name, url in sorted(group, key=lambda p: p[0].lower())
        )
        for topic, group in topics.items()
    ]
    if not embeds:
        return "\n".join(index) or "- No featured repositories configured."
    return "\n".join(
        [
            "<details>",
            "<summary>Find a project by topic</summary>",
            "",
            *index,
            "",
            "</details>",
            "",
            '<p align="center">',
            *embeds,
            "</p>",
            "",
            f'<p align="center"><sub>GitHub repository data as of '
            f"{_display_date(as_of, long_month=True)}.</sub></p>",
        ]
    )


def _bounded_article_words(value: str, *, width: int, size: int) -> str:
    # The shared renderer wraps at spaces. Bound exceptionally long unbroken
    # tokens before passing the full summary through its normal word wrapping.
    font = ImageFont.load_default(size=size)
    bounded = []
    for word in value.split():
        if font.getlength(word) > width:
            word = word[:width]
            while font.getlength(word + "…") > width:
                word = word[:-1]
            word += "…"
        bounded.append(word)
    return " ".join(bounded)


def _article_svg(
    renderer: SvgBlogCardRenderer, card: SvgCard, title: str, summary: str
) -> str:
    image = card.background_image or ""
    # The metadata renderer and recorded importer supply self-contained images.
    if not image.startswith(
        tuple(
            f"data:image/{fmt};base64,"
            for fmt in ("png", "jpeg", "webp", "gif", "avif", "svg+xml")
        )
    ):
        image = ""
    text_width = 184 if image else 306
    rendered = renderer.render_card(
        SvgCard(
            title=_bounded_article_words(title, width=text_width, size=16),
            lines=(_bounded_article_words(summary, width=text_width, size=13),),
            meta=card.meta,
            background_image=image,
        )
    )
    detail = " · ".join(filter(None, (*card.meta, summary)))
    return _with_card_details(rendered, title, detail)


def articles_section(
    cards: Sequence[tuple[str, SvgCard]],
    hooks: Mapping[str, str],
    directory: Path,
    feed_url: str,
    *,
    images: bool,
) -> str:
    renderer = SvgBlogCardRenderer(width=_CARD_WIDTH, height=150)
    files = {}
    embeds = []
    links = []
    for name, card in cards:
        url = card.url or ""
        if urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).netloc:
            raise ValueError("Article link requires an absolute HTTP(S) URL")
        title = sanitize_blog_title(card.title)
        summary = " ".join(line.strip() for line in card.lines if line.strip())
        hook = hooks.get(url) or summary
        date_string = next(
            (
                m.removeprefix("Published ")
                for m in card.meta
                if m.startswith("Published ")
            ),
            "",
        )
        stamp = ""
        if date_string:
            day = date.fromisoformat(date_string)
            stamp = f"{day:%b} {day.day}, {day.year}"
        caption = " · ".join(filter(None, (title, stamp, hook)))
        filename = f"{name}.svg"
        if images:
            files[filename] = _article_svg(renderer, card, title, summary or hook)
            embeds.append(
                f'<a href="{escape(url)}"><img src="{directory.as_posix()}/{filename}" '
                f'alt="{escape(caption)}" width="{_CARD_WIDTH}"/></a>'
            )
        links.append(
            f'- <a href="{escape(url)}">{escape(title)}</a>'
            + (f" · {stamp}" if stamp else "")
        )
    replace_family(directory, "blog", files)
    result = []
    if embeds:
        result += [
            '<p align="center">',
            *embeds,
            "</p>",
            "",
            "<details>",
            "<summary>Read the post titles as text</summary>",
            "",
            *links,
            "",
            "</details>",
        ]
    else:
        result += links or ["No recent posts available."]
    return "\n".join(
        [*result, "", f'<a href="{escape(feed_url)}">Subscribe via RSS</a>']
    )
