"""Rich table formatting for iap-checker."""

from typing import Optional

from rich.console import Console
from rich.table import Table

from .exchange import ExchangeRateConverter
from .models import AppInfo, IAPInfo, PriceComparison
from .config import SUPPORTED_COUNTRIES

TYPE_ORDER = ["subscription", "consumable", "non-consumable"]


def _format_cny(amount: Optional[float]) -> str:
    """Format a CNY amount for display."""
    if amount is None:
        return "-"
    return f"¥{amount:.2f}"


def _build_app_cell(app: Optional[AppInfo], converter: Optional[ExchangeRateConverter]) -> str:
    """Build a compare cell for the base app price."""
    if app is None:
        return "-"
    if app.is_free:
        return "Free"
    if app.price is None:
        return "-"

    price_str = f"{app.price} {app.currency}"
    cny_amount = converter.to_cny(app.price, app.currency) if converter else None
    cny_str = _format_cny(cny_amount)
    return f"{price_str} ({cny_str})"


def format_price_comparison(
    comparison: PriceComparison,
    console: Console,
    converter: Optional[ExchangeRateConverter] = None,
) -> None:
    """Format and print a single compare table for app and IAP prices."""
    countries = list(comparison.results.keys())
    table = Table(
        title=f"Price Comparison: {comparison.app_name}",
        show_header=True,
        header_style="bold cyan",
    )

    table.add_column("Item", style="white", width=30, no_wrap=False)
    table.add_column("Type", justify="center", style="magenta")
    for country in countries:
        country_info = SUPPORTED_COUNTRIES.get(country, {})
        label = f"{country}\n{country_info.get('name', country)}"
        table.add_column(label, justify="center", style="cyan")

    table.add_row(
        comparison.app_name[:30],
        "App",
        *[_build_app_cell(comparison.results.get(country), converter) for country in countries],
    )

    if comparison.iap_items:
        for iap_type, iap_keys in _group_iap_keys(comparison.iap_items).items():
            table.add_row(f"--- {iap_type.upper()} ---", "", *[""] * len(countries))
            for name_lower, _ in iap_keys:
                iap_by_country = _map_iaps_by_key(comparison.iap_items, name_lower, iap_type)
                name = next(
                    iap_by_country[country].name
                    for country in countries
                    if country in iap_by_country
                )
                cells = [
                    _build_iap_cell(iap_by_country.get(country), converter)
                    for country in countries
                ]
                table.add_row(name[:30], iap_type, *cells)

    console.print(table)


def _map_iaps_by_key(
    iap_by_country: dict[str, list[IAPInfo]],
    name_lower: str,
    iap_type: str,
) -> dict[str, IAPInfo]:
    """Return country-to-IAP matches for a normalized IAP key."""
    matches = {}
    for country, iaps in iap_by_country.items():
        for iap in iaps:
            if iap.name.lower() == name_lower and iap.iap_type == iap_type:
                matches[country] = iap
    return matches


def _group_iap_keys(
    iap_by_country: dict[str, list[IAPInfo]],
) -> dict[str, list[tuple[str, str]]]:
    """Group unique IAP keys by type in display order."""
    keys = {
        (iap.name.lower(), iap.iap_type)
        for iaps in iap_by_country.values()
        for iap in iaps
    }
    by_type: dict[str, list[tuple[str, str]]] = {}
    for key in sorted(keys, key=lambda k: (k[1], k[0])):
        by_type.setdefault(key[1], []).append(key)

    ordered_types = [iap_type for iap_type in TYPE_ORDER if iap_type in by_type]
    ordered_types.extend(sorted(iap_type for iap_type in by_type if iap_type not in TYPE_ORDER))
    return {iap_type: by_type[iap_type] for iap_type in ordered_types}


def _build_iap_cell(iap: Optional[IAPInfo], converter: Optional[ExchangeRateConverter]) -> str:
    """Build a cell string: local price+currency with CNY in parentheses."""
    if iap is None:
        return "-"

    price_str = f"{iap.price} {iap.currency}" if iap.price is not None else "-"
    cny_amount = converter.to_cny(iap.price, iap.currency) if converter and iap.price is not None else None
    cny_str = _format_cny(cny_amount)
    return f"{price_str} ({cny_str})"


def format_iap_comparison(
    iap_by_country: dict[str, list[IAPInfo]],
    console: Console,
    converter: Optional[ExchangeRateConverter] = None,
) -> None:
    """Format IAP items in a compact side-by-side table.

    Countries are columns, IAP names are rows, grouped by type.
    Each cell shows: price+currency (green) on line 1, CNY (yellow) on line 2.
    """
    if not iap_by_country:
        return

    # Collect all unique (name, type) pairs globally, keyed by name for deduplication
    # Build: dict[(name_lower, iap_type)] -> {country: IAPInfo}
    iap_map: dict[tuple[str, str], dict[str, IAPInfo]] = {}
    for country, iaps in iap_by_country.items():
        for iap in iaps:
            key = (iap.name.lower(), iap.iap_type)
            if key not in iap_map:
                iap_map[key] = {}
            iap_map[key][country] = iap

    # Sort by name for consistent display
    sorted_keys = sorted(iap_map.keys(), key=lambda k: (k[1], k[0]))

    # Separate by type
    by_type: dict[str, list] = {}
    for key in sorted_keys:
        iap_type = key[1]
        if iap_type not in by_type:
            by_type[iap_type] = []
        by_type[iap_type].append(key)

    # Countries in consistent order
    countries = list(iap_by_country.keys())

    # Build the table
    title = " | ".join(countries)
    table = Table(
        title=f"IAP Comparison: {title}",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("Name / Type", style="magenta", width=28, no_wrap=False)

    for country in countries:
        country_info = SUPPORTED_COUNTRIES.get(country, {})
        label = f"{country}\n{country_info.get('name', country)}"
        table.add_column(label, justify="center", style="cyan")

    for iap_type in TYPE_ORDER:
        if iap_type not in by_type:
            continue

        # Add a type sub-header row
        table.add_row(
            f"--- {iap_type.upper()} ---",
            *[""] * len(countries),
        )

        for name_lower, _ in by_type[iap_type]:
            name = next(iap_map[(name_lower, iap_type)][c].name for c in countries if c in iap_map[(name_lower, iap_type)])
            cells = []
            for country in countries:
                iap = iap_map[(name_lower, iap_type)].get(country)
                cells.append(_build_iap_cell(iap, converter))
            table.add_row(name[:28], *cells)

    console.print(table)


def format_search_results(
    term: str,
    country: str,
    results: list[AppInfo],
    console: Console,
    converter: Optional[ExchangeRateConverter] = None,
) -> None:
    """Format and print search results table."""
    table = Table(
        title=f'Search Results for "{term}" in {country}',
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("App ID", style="dim")
    table.add_column("Name")
    table.add_column("Developer")
    table.add_column("Price", justify="right", style="green")
    table.add_column("Price (CNY)", justify="right", style="yellow")
    table.add_column("Free", justify="center")

    for app in results:
        if app.is_free:
            price_str = "Free"
            cny_str = "Free"
        elif app.price is not None:
            price_str = f"{app.currency} {app.price}"
            cny_str = _format_cny(converter.to_cny(app.price, app.currency)) if converter else "-"
        else:
            price_str = "-"
            cny_str = "-"
        table.add_row(
            app.app_id[:12] + "...",
            app.name[:30],
            app.developer[:20],
            price_str,
            cny_str,
            "Yes" if app.is_free else "No",
        )

    console.print(table)


def format_iap_prices(
    country: str,
    iaps: list[IAPInfo],
    console: Console,
    converter: Optional[ExchangeRateConverter] = None,
) -> None:
    """Format and print IAP prices table for a single country."""
    table = Table(
        title=f"IAP Prices - {country}",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("Name")
    table.add_column("Type", justify="center")
    table.add_column("Price", justify="right", style="green")
    table.add_column("Currency", justify="center")
    table.add_column("Price (CNY)", justify="right", style="yellow")

    for iap in iaps:
        price_str = f"{iap.price}" if iap.price else "-"
        cny_str = _format_cny(converter.to_cny(iap.price, iap.currency)) if converter else "-"
        table.add_row(
            iap.name[:40],
            iap.iap_type,
            price_str,
            iap.currency,
            cny_str,
        )

    console.print(table)


def format_lookup_result(
    app: AppInfo,
    console: Console,
    converter: Optional[ExchangeRateConverter] = None,
) -> None:
    """Format and print single app lookup result."""
    table = Table(
        title=f"App Details: {app.name}",
        show_header=False,
        style="cyan",
    )
    table.add_column("Field", style="bold cyan")
    table.add_column("Value")

    table.add_row("App ID", app.app_id)
    table.add_row("Bundle ID", app.bundle_id)
    table.add_row("Developer", app.developer)
    table.add_row("Version", app.version)
    table.add_row("Price", f"{app.currency} {app.price}" if app.price else "Free")
    if converter and app.price is not None:
        cny = converter.to_cny(app.price, app.currency)
        table.add_row("Price (CNY)", _format_cny(cny))
    table.add_row("Country", app.country)
    if app.track_view_url:
        table.add_row("URL", app.track_view_url)

    console.print(table)
