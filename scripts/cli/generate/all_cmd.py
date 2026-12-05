"""Generate all_cmd commands."""

from __future__ import annotations

import os
from contextlib import chdir
from pathlib import Path
from shutil import copy2, copytree
from typing import Annotated

import typer

from ...wakatime_readme import DEFAULT_ARTIFACT_NAME, SKIP_MARKER_NAME
from ...word_clouds.generate import DEFAULT_RENDERER, _default_output_filename
from ._common import DEFAULT_CONFIG_PATH, console, generate_app
from .art import _generate_animated
from .readme_cmd import _generate_bundle_readme, _generate_skills, _load_readme_settings

_IMAGE_DIR = Path(".github/assets/img")
_BUNDLE_ASSET_TREES = (Path(".github/assets"), Path("docs/public/showcase"))
_BUNDLE_FILES = (
    Path("README.md"),
    Path("LIVING_ART.md"),
    Path(DEFAULT_ARTIFACT_NAME),
    Path(SKIP_MARKER_NAME),
)


def _cmds():
    """Resolve sibling commands via the package (test-patch friendly)."""
    from scripts.cli import generate as generate_pkg

    return generate_pkg


def _reject_unsafe_bundle_target(path: Path) -> None:
    if path.is_symlink():
        raise ValueError(f"Bundle output contains a symbolic link: {path}")
    if path.exists() and not path.is_dir():
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(f"Bundle output contains an unsafe file: {path}")


def _prepare_bundle(root: Path, source_readme: Path) -> None:
    source_root = Path.cwd()
    gallery = source_root / "LIVING_ART.md"
    for source in (source_readme, gallery):
        if source.is_symlink():
            raise ValueError(f"Bundle input is a symbolic link: {source}")
    for tree in _BUNDLE_ASSET_TREES:
        for part in (tree, *tree.parents):
            source = source_root / part
            if source.is_symlink():
                raise ValueError(f"Bundle input is a symbolic link: {source}")

    managed_roots = (
        source_root / ".git",
        *((source_root / tree).resolve() for tree in _BUNDLE_ASSET_TREES),
    )
    if (
        source_root.is_relative_to(root)
        or source_readme.resolve().is_relative_to(root)
        or any(root.is_relative_to(managed_root) for managed_root in managed_roots)
    ):
        raise ValueError("Use an output directory outside the source profile paths.")
    for relative in (*_BUNDLE_FILES, *_BUNDLE_ASSET_TREES):
        target = root / relative
        for parent in relative.parents:
            directory = root / parent
            _reject_unsafe_bundle_target(directory)
            if directory.exists() and not directory.is_dir():
                raise ValueError(f"Expected a directory at {directory}")
        _reject_unsafe_bundle_target(target)
        is_tree = relative in _BUNDLE_ASSET_TREES
        if target.exists() and target.is_dir() != is_tree:
            raise ValueError(f"Existing output has the wrong type: {target}")
        if is_tree:
            for current, directories, files in target.walk():
                for name in (*directories, *files):
                    _reject_unsafe_bundle_target(current / name)

    root.mkdir(parents=True, exist_ok=True)
    copy2(source_readme, root / "README.md")
    if gallery.is_file():
        copy2(gallery, root / gallery.name)

    for tree in _BUNDLE_ASSET_TREES:
        source = source_root / tree
        if source.is_dir():
            copytree(
                source,
                root / tree,
                dirs_exist_ok=True,
                ignore=lambda path, entries: [
                    name for name in entries if (Path(path) / name).is_symlink()
                ],
            )


@generate_app.command(
    name="all",
    help="Run all generators (skips those missing required data paths).",
)
def all_assets(
    config_path: Annotated[
        Path | None,
        typer.Option(
            "--config-path",
            help="Project configuration file path.",
            rich_help_panel="Configuration",
        ),
    ] = None,
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            help="GitHub username used for living-art labeling.",
            rich_help_panel="Configuration",
        ),
    ] = "wyattowalsh",
    output_path: Annotated[
        Path | None,
        typer.Option(
            "--output-path",
            help="Base output directory for generated files.",
            rich_help_panel="Configuration",
        ),
    ] = None,
    metrics_path: Annotated[
        Path | None,
        typer.Option(
            "--metrics-path",
            help="Path to metrics JSON for generative art (optional).",
            rich_help_panel="Data Paths",
        ),
    ] = None,
    history_path: Annotated[
        Path | None,
        typer.Option(
            "--history-path",
            help="Path to history JSON for animated art (optional).",
            rich_help_panel="Data Paths",
        ),
    ] = None,
    skills_path: Annotated[
        Path | None,
        typer.Option(
            "--skills-path",
            help="Path to skills.yaml for badge generation (optional).",
            rich_help_panel="Data Paths",
        ),
    ] = None,
) -> None:
    """Run all generators, skipping those that lack required data paths."""
    from rich.panel import Panel  # lazy import

    g = _cmds()
    results: list[tuple[str, str]] = []  # (name, status)
    repo_name = Path.cwd().name
    if output_path is not None:
        try:
            output_path = output_path.resolve()
            config_path = (config_path or DEFAULT_CONFIG_PATH).resolve()
            source_readme = Path(_load_readme_settings(config_path).readme_path)
            _prepare_bundle(output_path, source_readme)
        except (OSError, ValueError) as exc:
            console.print(
                f"[bold red]Error:[/bold red] Invalid output directory: {exc}"
            )
            raise typer.Exit(code=1) from exc
    bundle_images = output_path / _IMAGE_DIR if output_path is not None else None
    supplemental_output_dir = bundle_images or _IMAGE_DIR
    supplemental_manifest_path = (
        supplemental_output_dir / "metrics-supplemental.manifest.json"
    )

    # -- banner --
    try:
        g.banner(
            config_path=config_path,
            output_path=bundle_images / "banner.svg" if bundle_images else None,
        )
        results.append(("Banner", "[green]OK[/green]"))
    except (typer.Exit, SystemExit):
        results.append(("Banner", "[red]FAILED[/red]"))

    # -- qr --
    try:
        g.qr(
            config_path=config_path,
            output_path=bundle_images / "qr.png" if bundle_images else None,
        )
        results.append(("QR Code", "[green]OK[/green]"))
    except (typer.Exit, SystemExit):
        results.append(("QR Code", "[red]FAILED[/red]"))

    # -- word cloud (topics) --
    try:
        g.word_cloud(
            config_path=config_path,
            output_path=bundle_images
            / _default_output_filename("topics", DEFAULT_RENDERER)
            if bundle_images
            else None,
            from_topics_md=True,
        )
        results.append(("Word Cloud (topics)", "[green]OK[/green]"))
    except (typer.Exit, SystemExit):
        results.append(("Word Cloud (topics)", "[red]FAILED[/red]"))

    # -- word cloud (languages) --
    try:
        g.word_cloud(
            config_path=config_path,
            output_path=bundle_images
            / _default_output_filename("languages", DEFAULT_RENDERER)
            if bundle_images
            else None,
            from_languages_md=True,
        )
        results.append(("Word Cloud (languages)", "[green]OK[/green]"))
    except (typer.Exit, SystemExit):
        results.append(("Word Cloud (languages)", "[red]FAILED[/red]"))

    # -- skills --
    try:
        if output_path is None:
            g.skills(config_path=config_path, skills_path=skills_path)
        else:
            _generate_skills(
                config_path=config_path,
                skills_path=skills_path,
                readme_path=output_path / "README.md",
            )
        results.append(("Skills Badges", "[green]OK[/green]"))
    except (typer.Exit, SystemExit):
        results.append(("Skills Badges", "[red]FAILED[/red]"))

    # -- supplemental metrics (optional; requires GitHub token) --
    if any(os.getenv(name) for name in ("METRICS_TOKEN", "GITHUB_TOKEN", "GH_TOKEN")):
        try:
            g.supplemental_metrics(
                config_path=config_path,
                owner=profile,
                repo=repo_name,
                output_dir=supplemental_output_dir,
                manifest_path=supplemental_manifest_path,
                x_handle=profile,
            )
            results.append(("Supplemental Metrics", "[green]OK[/green]"))
        except (typer.Exit, SystemExit):
            results.append(("Supplemental Metrics", "[red]FAILED[/red]"))
    else:
        console.print(
            "[yellow]Skipping supplemental metrics — no GitHub token found in "
            "METRICS_TOKEN, GITHUB_TOKEN, or GH_TOKEN.[/yellow]"
        )
        results.append(("Supplemental Metrics", "[yellow]SKIPPED[/yellow]"))

    # -- readme sections --
    try:
        if output_path is None:
            g.readme_sections(config_path=config_path, output_path=None)
        else:
            assert config_path is not None
            _generate_bundle_readme(config_path, output_path)
        results.append(("README Sections", "[green]OK[/green]"))
    except (typer.Exit, SystemExit):
        results.append(("README Sections", "[red]FAILED[/red]"))

    # -- generative (optional) --
    if metrics_path and metrics_path.exists():
        try:
            g.generative_art(
                config_path=config_path,
                output_path=bundle_images,
                metrics_path=metrics_path,
            )
            results.append(("Generative Art", "[green]OK[/green]"))
        except (typer.Exit, SystemExit):
            results.append(("Generative Art", "[red]FAILED[/red]"))
    else:
        console.print(
            "[yellow]Skipping generative art — --metrics-path not provided "
            "or file missing.[/yellow]"
        )
        results.append(("Generative Art", "[yellow]SKIPPED[/yellow]"))

    # -- animated (optional) --
    if history_path and history_path.exists():
        try:
            if bundle_images is None:
                g.animated(
                    config_path=config_path,
                    profile=profile,
                    output_path=None,
                    metrics_path=metrics_path,
                    history_path=history_path,
                )
            else:
                _generate_animated(
                    config_path=config_path,
                    profile=profile,
                    metrics_path=metrics_path,
                    history_path=history_path,
                    output_dir=bundle_images,
                )
            results.append(("Animated Art", "[green]OK[/green]"))
        except (typer.Exit, SystemExit):
            results.append(("Animated Art", "[red]FAILED[/red]"))
    else:
        console.print(
            "[yellow]Skipping animated art — --history-path not provided "
            "or file missing.[/yellow]"
        )
        results.append(("Animated Art", "[yellow]SKIPPED[/yellow]"))

    wakatime_key = os.getenv("WAKATIME_API_KEY", "").strip()
    if wakatime_key:
        try:
            if output_path is None:
                g.wakatime()
            else:
                g.wakatime(output_dir=output_path)
            results.append(("WakaTime", "[green]OK[/green]"))
        except (typer.Exit, SystemExit):
            results.append(("WakaTime", "[red]FAILED[/red]"))
    else:
        console.print(
            "[yellow]Skipping WakaTime — WAKATIME_API_KEY is not set.[/yellow]"
        )
        results.append(("WakaTime", "[yellow]SKIPPED[/yellow]"))

    # -- living art / timelapse (optional; requires both metrics + history) --
    missing_living_art_inputs: list[str] = []
    if not metrics_path or not metrics_path.exists():
        missing_living_art_inputs.append("--metrics-path")
    if not history_path or not history_path.exists():
        missing_living_art_inputs.append("--history-path")

    if missing_living_art_inputs:
        missing_display = ", ".join(missing_living_art_inputs)
        console.print(
            "[yellow]Skipping living art — missing required "
            f"{missing_display}.[/yellow]"
        )
        results.append(("Living Art", "[yellow]SKIPPED[/yellow]"))
    else:
        try:
            if output_path is None:
                g.living_art(
                    config_path=config_path,
                    profile=profile,
                    metrics_path=metrics_path,
                    history_path=history_path,
                )
            else:
                assert metrics_path is not None and history_path is not None
                # The living-art CLI mirrors its gallery into the current profile tree.
                metrics_path = metrics_path.resolve()
                history_path = history_path.resolve()
                with chdir(output_path):
                    g.living_art(
                        config_path=config_path,
                        profile=profile,
                        metrics_path=metrics_path,
                        history_path=history_path,
                        output_dir=_IMAGE_DIR,
                    )
            results.append(("Living Art", "[green]OK[/green]"))
        except (typer.Exit, SystemExit):
            results.append(("Living Art", "[red]FAILED[/red]"))

    # -- summary panel --
    lines = [f"  {name:<25} {status}" for name, status in results]
    summary = "\n".join(lines)
    console.print(
        Panel(
            summary,
            title="[bold]Generate All — Summary[/bold]",
            border_style="cyan",
        )
    )
    if any("FAILED" in status for _, status in results):
        raise typer.Exit(1)
