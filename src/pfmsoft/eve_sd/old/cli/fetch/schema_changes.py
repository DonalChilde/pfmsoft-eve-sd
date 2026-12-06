"""Fetch SDE schema changelog content for a specific build."""

import json
from pathlib import Path
from typing import Annotated

import typer
from pfmsoft.eve_snippets import save_text_file
from pfmsoft.eve_snippets.httpx2.http_session_factory import client_manager
from rich.console import Console

from pfmsoft.eve_sd.old.cli.helpers import get_esd_settings_from_context
from pfmsoft.eve_sd.old.helpers.settings_factory import sde_tools_factory
from pfmsoft.eve_sd.old.settings import USER_AGENT

app = typer.Typer(no_args_is_help=True)


@app.command()
def schema_changes(
    ctx: typer.Context,
    to_directory: Annotated[
        Path,
        typer.Option(
            "--to",
            help="The path to save the SDE schema changelog information as a yaml file. "
            "Defaults to stdout.",
            file_okay=False,
            dir_okay=True,
            allow_dash=True,
            show_default=True,
        ),
    ] = Path("-"),
    build_number: Annotated[
        int | None,
        typer.Option(
            help="The build number of the SDE schema changelog to fetch. If not provided, "
            "the changelog for the latest build will be fetched.",
        ),
    ] = None,
    file_name: Annotated[
        Path | None,
        typer.Option(
            "--file-name",
            help="The file name for the SDE schema changelog. If not provided, the file "
            "name will be `sde_schema_changelog_<build_number>.yaml`.",
            file_okay=True,
        ),
    ] = None,
    overwrite: Annotated[
        bool,
        typer.Option(
            "--overwrite",
            help="Overwrite an existing output file when writing to disk.",
        ),
    ] = False,
    quiet: Annotated[
        bool,
        typer.Option(
            "--quiet",
            help="Suppress output messages.",
        ),
    ] = False,
):
    """Fetch and show the schema changelog for an SDE build."""
    if quiet:
        messenger = Console(stderr=True, quiet=True)
    else:
        messenger = Console(stderr=True)
    stdout = Console()

    messenger.print("[bold green]SDE Schema Changelog[/bold green]")
    settings = get_esd_settings_from_context(ctx)
    with client_manager(USER_AGENT) as session:
        sde_tools = sde_tools_factory(settings)
        if build_number is None:
            messenger.print(
                "No build number provided, resolving latest build number..."
            )
            latest_info = sde_tools.fetch_latest_sde_info(session=session)
            latest_info = json.loads(latest_info)
            build_number = latest_info.get("buildNumber")
            if not build_number:
                messenger.print(
                    "[bold red]Error:[/bold red] Could not resolve latest build number."
                )
                messenger.print(latest_info)
                raise typer.Exit(code=1)
            messenger.print(f"Resolved latest build number to: {build_number}")
        changelog = sde_tools.fetch_schema_changelog(
            build_number=build_number, session=session
        )
    if str(to_directory) == "-":
        messenger.print(
            f"[bold green]SDE Schema Changelog for build {build_number}:[/bold green]"
        )
        stdout.print(changelog)
        return
    if file_name is None:
        file_name = Path(f"sde_schema_changelog_{build_number}.yaml")

    path_out = save_text_file(
        text=changelog,
        directory=to_directory,
        filename=str(file_name),
        overwrite=overwrite,
    )
    messenger.print(
        f"[bold green]SDE Schema Changelog for build {build_number} saved to {path_out}[/bold green]"
    )
