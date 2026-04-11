from __future__ import annotations

import click

from ats_checker.core.config import get_settings


@click.group()
def main() -> None:
    """ATS CV Validator backend CLI."""


@main.command("show-config")
def show_config() -> None:
    """Display the active runtime environment."""
    settings = get_settings()
    click.echo(f"environment={settings.environment.value}")
    click.echo(f"api={settings.api_host}:{settings.api_port}")


if __name__ == "__main__":
    main()
