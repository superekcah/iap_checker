"""Tests for Rich table formatting."""

from unittest.mock import MagicMock

from iap_checker.models import AppInfo, IAPInfo, PriceComparison
from iap_checker.table import format_price_comparison


class StaticConverter:
    def to_cny(self, amount, currency):
        if amount is None:
            return None
        if currency == "USD":
            return amount * 7
        if currency == "CNY":
            return amount
        return None


def _make_app(**overrides):
    defaults = dict(
        app_id="123456789",
        bundle_id="com.example.test",
        name="Test App",
        developer="Test Developer",
        version="1.0",
        price=0.99,
        currency="USD",
        is_free=False,
        country="US",
    )
    defaults.update(overrides)
    return AppInfo(**defaults)


def _make_iap(**overrides):
    defaults = dict(
        iap_id="iap_1",
        name="Coins",
        price=0.99,
        currency="USD",
        iap_type="consumable",
    )
    defaults.update(overrides)
    return IAPInfo(**defaults)


def _printed_table_for(comparison):
    console = MagicMock()
    format_price_comparison(comparison, console, StaticConverter())
    console.print.assert_called_once()
    return console.print.call_args.args[0]


def test_price_comparison_prints_one_table_without_iaps():
    comparison = PriceComparison(
        app_name="Test App",
        bundle_id="com.example.test",
        developer="Test Developer",
        results={
            "US": _make_app(country="US", price=None, is_free=True),
            "CN": _make_app(country="CN", price=6.0, currency="CNY"),
        },
        iap_items=None,
    )

    table = _printed_table_for(comparison)

    assert table.title == "Price Comparison: Test App"
    assert [column.header for column in table.columns] == [
        "Item",
        "Type",
        "US\nUnited States",
        "CN\nChina",
    ]
    assert table.columns[0]._cells == ["Test App"]
    assert table.columns[1]._cells == ["App"]
    assert table.columns[2]._cells == ["Free"]
    assert table.columns[3]._cells == ["6.0 CNY (¥6.00)"]


def test_price_comparison_combines_app_and_iap_rows_by_country():
    comparison = PriceComparison(
        app_name="Test App",
        bundle_id="com.example.test",
        developer="Test Developer",
        results={
            "US": _make_app(country="US", price=0.99, currency="USD"),
            "CN": _make_app(country="CN", price=6.0, currency="CNY"),
        },
        iap_items={
            "US": [
                _make_iap(name="Coins", price=0.99, currency="USD", iap_type="consumable"),
                _make_iap(
                    iap_id="iap_2",
                    name="Monthly",
                    price=4.99,
                    currency="USD",
                    iap_type="subscription",
                ),
            ],
            "CN": [
                _make_iap(name="Coins", price=6.0, currency="CNY", iap_type="consumable"),
            ],
        },
    )

    table = _printed_table_for(comparison)

    assert table.columns[0]._cells == [
        "Test App",
        "--- SUBSCRIPTION ---",
        "Monthly",
        "--- CONSUMABLE ---",
        "Coins",
    ]
    assert table.columns[1]._cells == ["App", "", "subscription", "", "consumable"]
    assert table.columns[2]._cells == [
        "0.99 USD (¥6.93)",
        "",
        "4.99 USD (¥34.93)",
        "",
        "0.99 USD (¥6.93)",
    ]
    assert table.columns[3]._cells == [
        "6.0 CNY (¥6.00)",
        "",
        "-",
        "",
        "6.0 CNY (¥6.00)",
    ]
