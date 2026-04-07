"""Rich table formatting for iap-checker."""

from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .exchange import ExchangeRateConverter
from .models import AppInfo, IAPInfo, PriceComparison
from .config import SUPPORTED_COUNTRIES


def _format_cny(amount: Optional[float]) -> str:
    """Format a CNY amount for display."""
    if amount is None:
        return "-"
    return f"¥{amount:.2f}"


def format_price_comparison(
    comparison: PriceComparison,
    console: Console,
    converter: Optional[ExchangeRateConverter] = None,
) -> None:
    """Format and print price comparison table."""
    table = Table(
        title=f"Price Comparison: {comparison.app_name}",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Country", style="cyan")
    table.add_column("App Name", style="white")
    table.add_column("Price", justify="right", style="green")
    table.add_column("Currency", justify="center")
    table.add_column("Price (CNY)", justify="right", style="yellow")
    table.add_column("Version", justify="center")

    for country, info in comparison.results.items():
        country_info = SUPPORTED_COUNTRIES.get(country, {})
        country_name = country_info.get("name", country)
        if info.is_free:
            price_str = "Free"
            cny_str = "Free"
        elif info.price is not None:
            price_str = f"{info.price}"
            cny_str = _format_cny(converter.to_cny(info.price, info.currency)) if converter else "-"
        else:
            price_str = "-"
            cny_str = "-"
        table.add_row(
            f"{country} ({country_name})",
            info.name[:30],
            price_str,
            info.currency,
            cny_str,
            info.version,
        )

    console.print(table)

    # Print IAP items if available — separate table per country
    if comparison.iap_items:
        for country, iaps in comparison.iap_items.items():
            format_iap_prices(country, iaps, console, converter)
            console.print()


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
    TYPE_ORDER = ["subscription", "consumable", "non-consumable"]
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
