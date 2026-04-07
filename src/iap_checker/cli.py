"""CLI interface for iap-checker."""

import sys

import click
from rich.console import Console

from . import __version__
from .api import iTunesClient
from .exchange import ExchangeRateConverter
from .config import (
    SUPPORTED_COUNTRIES,
    DEFAULT_COUNTRIES,
    COMPARE_DEFAULT_COUNTRIES,
)
from .errors import IAPCheckerError, InvalidCountryError
from .models import PriceComparison
from .scraper import AppStoreScraper
from .table import (
    format_price_comparison,
    format_search_results,
    format_lookup_result,
    format_iap_comparison,
    format_iap_prices,
)


console = Console()


def validate_countries(countries_str: str) -> list[str]:
    """Validate and parse country codes."""
    countries = [c.strip().upper() for c in countries_str.split(",")]
    for country in countries:
        if country not in SUPPORTED_COUNTRIES:
            raise InvalidCountryError(
                f"Unsupported country: {country}. "
                f"Supported: {', '.join(SUPPORTED_COUNTRIES.keys())}"
            )
    return countries


@click.group()
@click.version_option(version=__version__)
@click.option("--timeout", default=10, help="HTTP timeout in seconds")
@click.option("--verbose", "-v", is_flag=True, help="Verbose output")
@click.option("--no-scrape", is_flag=True, help="Disable web scraping for IAP prices")
@click.pass_context
def cli(ctx, timeout, verbose, no_scrape):
    """iOS App Price Checker - Compare app prices across App Stores."""
    ctx.ensure_object(dict)
    ctx.obj["timeout"] = timeout
    ctx.obj["verbose"] = verbose
    ctx.obj["no_scrape"] = no_scrape
    ctx.obj["converter"] = ExchangeRateConverter()


@cli.command()
@click.argument("term")
@click.option(
    "-c",
    "--countries",
    default=",".join(DEFAULT_COUNTRIES),
    help="Countries to search in (comma-separated)",
)
@click.option("-l", "--limit", default=5, help="Max results per country")
@click.pass_context
def search(ctx, term, countries, limit):
    """Search for apps by name."""
    client = iTunesClient(timeout=ctx.obj["timeout"])
    try:
        countries = validate_countries(countries)

        for country in countries:
            if ctx.obj["verbose"]:
                console.print(f"[dim]Searching in {country}...[/dim]")

            results = client.search_apps(term, country, limit)
            format_search_results(term, country, results, console, ctx.obj["converter"])

    except IAPCheckerError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()


@cli.command()
@click.argument("identifier")
@click.option(
    "-c",
    "--countries",
    default=",".join(DEFAULT_COUNTRIES),
    help="Countries to look up in (comma-separated)",
)
@click.option(
    "--id-type",
    type=click.Choice(["bundle_id", "app_id"]),
    default="bundle_id",
    help="Type of identifier",
)
@click.pass_context
def lookup(ctx, identifier, countries, id_type):
    """Look up app details by Bundle ID or App ID."""
    client = iTunesClient(timeout=ctx.obj["timeout"])
    try:
        countries = validate_countries(countries)

        for country in countries:
            if ctx.obj["verbose"]:
                console.print(f"[dim]Looking up in {country}...[/dim]")

            app = client.lookup_app(identifier, country, id_type)
            if app:
                format_lookup_result(app, console, ctx.obj["converter"])
            else:
                console.print(f"[yellow]App not found in {country}[/yellow]")

    except IAPCheckerError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()


@cli.command()
@click.argument("term")
@click.option(
    "-c",
    "--countries",
    default=",".join(COMPARE_DEFAULT_COUNTRIES),
    help="Countries to compare (comma-separated)",
    required=True,
)
@click.option("-l", "--limit", default=3, help="Max apps to compare")
@click.pass_context
def compare(ctx, term, countries, limit):
    """Compare app prices across multiple countries."""
    client = iTunesClient(timeout=ctx.obj["timeout"])
    scraper = None
    if not ctx.obj["no_scrape"]:
        scraper = AppStoreScraper(timeout=30)
    try:
        countries = validate_countries(countries)

        # Search first to find apps
        if ctx.obj["verbose"]:
            console.print(f"[dim]Searching for apps matching '{term}'...[/dim]")

        first_country = countries[0]
        search_results = client.search_apps(term, first_country, limit)

        if not search_results:
            console.print(f"[yellow]No apps found for '{term}'[/yellow]")
            return

        # Use first result for comparison
        app = search_results[0]

        if ctx.obj["verbose"]:
            console.print(f"[dim]Comparing prices for: {app.name}[/dim]")

        comparison = PriceComparison(
            app_name=app.name,
            bundle_id=app.bundle_id,
            developer=app.developer,
            results={},
            iap_items={} if not ctx.obj["no_scrape"] else None,
        )

        # Get price in each country
        for country in countries:
            if ctx.obj["verbose"]:
                console.print(f"[dim]Fetching {country}...[/dim]")

            app_info = client.lookup_app(app.app_id, country, "app_id")
            if app_info:
                comparison.results[country] = app_info

            # Scrape IAP prices if enabled
            if scraper and app_info:
                try:
                    iaps = scraper.scrape_iaps(app.app_id, country)
                    if iaps:
                        comparison.iap_items[country] = iaps
                except Exception as e:
                    if ctx.obj["verbose"]:
                        console.print(f"[dim]Could not scrape IAPs for {country}: {e}[/dim]")

        format_price_comparison(comparison, console, ctx.obj["converter"])

    except IAPCheckerError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()
        if scraper:
            scraper.close()


@cli.command()
@click.argument("identifier")
@click.option(
    "-c",
    "--countries",
    default=",".join(DEFAULT_COUNTRIES),
    help="Countries to query IAPs (comma-separated)",
)
@click.option(
    "--id-type",
    type=click.Choice(["app_id", "bundle_id"]),
    default="app_id",
    help="Type of identifier",
)
@click.pass_context
def iap(ctx, identifier, countries, id_type):
    """Query in-app purchase prices for an app."""
    client = iTunesClient(timeout=ctx.obj["timeout"])
    scraper = AppStoreScraper(timeout=30)
    try:
        countries = validate_countries(countries)

        # If bundle_id, first lookup to get app_id
        app_id = identifier
        if id_type == "bundle_id":
            app = client.lookup_app(identifier, countries[0], "bundle_id")
            if not app:
                console.print(f"[yellow]App not found: {identifier}[/yellow]")
                return
            app_id = app.app_id
            if ctx.obj["verbose"]:
                console.print(f"[dim]App ID: {app_id}[/dim]")

        # Scrape IAPs for each country and collect
        all_iaps: dict[str, list] = {}
        for country in countries:
            if ctx.obj["verbose"]:
                console.print(f"[dim]Fetching IAPs for {country}...[/dim]")

            try:
                iaps = scraper.scrape_iaps(app_id, country)
                if iaps:
                    all_iaps[country] = iaps
                else:
                    if ctx.obj["verbose"]:
                        console.print(f"[dim]No IAPs found in {country}[/dim]")
            except Exception as e:
                if ctx.obj["verbose"]:
                    console.print(f"[dim]Could not fetch IAPs for {country}: {e}[/dim]")

        if all_iaps:
            for country, iaps in all_iaps.items():
                format_iap_prices(country, iaps, console, ctx.obj["converter"])
                console.print()

    except IAPCheckerError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()
        scraper.close()


if __name__ == "__main__":
    cli()
