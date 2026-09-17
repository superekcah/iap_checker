"""Rich table formatting for iap-checker."""

from collections import Counter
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
        display_names = _iap_display_names(comparison.iap_items)
        duplicate_names = {
            name
            for name, count in Counter(
                value.lower() for value in display_names.values()
            ).items()
            if count > 1
        }
        for iap_type, iap_keys in _group_iap_keys(comparison.iap_items).items():
            table.add_row(f"--- {iap_type.upper()} ---", "", *[""] * len(countries))
            for iap_id in iap_keys:
                iap_by_country = _map_iaps_by_key(comparison.iap_items, iap_id)
                name = display_names[iap_id]
                if name.lower() in duplicate_names:
                    name = f"{name} [{iap_id}]"
                cells = [
                    _build_iap_cell(iap_by_country.get(country), converter)
                    for country in countries
                ]
                table.add_row(name[:30], iap_type, *cells)

    console.print(table)


def _map_iaps_by_key(
    iap_by_country: dict[str, list[IAPInfo]],
    iap_id: str,
) -> dict[str, IAPInfo]:
    """Return country-to-IAP matches for a normalized IAP key."""
    matches = {}
    for country, iaps in iap_by_country.items():
        for iap in iaps:
            if iap.iap_id == iap_id:
                matches[country] = iap
    return matches


def _iap_display_names(
    iap_by_country: dict[str, list[IAPInfo]],
) -> dict[str, str]:
    """Return the first display name seen for each stable IAP key."""
    names = {}
    for iaps in iap_by_country.values():
        for iap in iaps:
            names.setdefault(iap.iap_id, iap.name)
    return names


def _group_iap_keys(
    iap_by_country: dict[str, list[IAPInfo]],
) -> dict[str, list[str]]:
    """Group unique IAP keys by type in display order."""
    display_names = _iap_display_names(iap_by_country)
    iap_types = {}
    for iaps in iap_by_country.values():
        for iap in iaps:
            iap_types.setdefault(iap.iap_id, iap.iap_type)

    by_type: dict[str, list[str]] = {}
    for iap_id in sorted(
        iap_types,
        key=lambda key: (iap_types[key], display_names[key].lower(), key),
    ):
        by_type.setdefault(iap_types[iap_id], []).append(iap_id)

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

    # Collect all unique products globally by stable product ID and type.
    # Build: dict[iap_id] -> {country: IAPInfo}
    iap_map: dict[str, dict[str, IAPInfo]] = {}
    for country, iaps in iap_by_country.items():
        for iap in iaps:
            if iap.iap_id not in iap_map:
                iap_map[iap.iap_id] = {}
            iap_map[iap.iap_id][country] = iap

    display_names = _iap_display_names(iap_by_country)
    duplicate_names = {
        name
        for name, count in Counter(
            value.lower() for value in display_names.values()
        ).items()
        if count > 1
    }

    # Sort by type and display name for consistent output.
    sorted_keys = sorted(
        iap_map.keys(),
        key=lambda key: (
            next(iter(iap_map[key].values())).iap_type,
            display_names[key].lower(),
            key,
        ),
    )

    # Separate by type
    by_type: dict[str, list] = {}
    for key in sorted_keys:
        iap_type = next(iter(iap_map[key].values())).iap_type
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

        for iap_id in by_type[iap_type]:
            name = display_names[iap_id]
            if name.lower() in duplicate_names:
                name = f"{name} [{iap_id}]"
            cells = []
            for country in countries:
                iap = iap_map[iap_id].get(country)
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
