"""Tests for CLI commands."""

import pytest
from click.testing import CliRunner
from unittest.mock import patch, MagicMock

from iap_checker.cli import cli
from iap_checker.models import AppInfo


@pytest.fixture
def runner():
    return CliRunner()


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


class TestSearchCommand:
    def test_search_basic(self, runner):
        with patch("iap_checker.cli.iTunesClient") as MockClient:
            instance = MockClient.return_value
            instance.search_apps.return_value = [_make_app()]
            result = runner.invoke(cli, ["search", "test"])
            assert result.exit_code == 0
            assert "Test App" in result.output
            instance.close.assert_called_once()

    def test_search_no_results(self, runner):
        with patch("iap_checker.cli.iTunesClient") as MockClient:
            instance = MockClient.return_value
            instance.search_apps.return_value = []
            result = runner.invoke(cli, ["search", "nonexistent"])
            assert result.exit_code == 0
            instance.close.assert_called_once()


class TestLookupCommand:
    def test_lookup_basic(self, runner):
        with patch("iap_checker.cli.iTunesClient") as MockClient:
            instance = MockClient.return_value
            instance.lookup_app.return_value = _make_app()
            result = runner.invoke(cli, ["lookup", "com.example.test"])
            assert result.exit_code == 0
            instance.close.assert_called_once()

    def test_lookup_not_found(self, runner):
        with patch("iap_checker.cli.iTunesClient") as MockClient:
            instance = MockClient.return_value
            instance.lookup_app.return_value = None
            result = runner.invoke(cli, ["lookup", "com.example.missing"])
            assert result.exit_code == 0
            assert "not found" in result.output
            instance.close.assert_called_once()


class TestInvalidCountry:
    def test_invalid_country(self, runner):
        with patch("iap_checker.cli.iTunesClient") as MockClient:
            result = runner.invoke(cli, ["search", "test", "-c", "XX"])
            assert result.exit_code == 1
            assert "Unsupported country" in result.output
            MockClient.return_value.close.assert_called_once()


class TestVersion:
    def test_version(self, runner):
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output


class TestCompareCommand:
    def test_compare_no_results(self, runner):
        with patch("iap_checker.cli.iTunesClient") as MockClient:
            instance = MockClient.return_value
            instance.search_apps.return_value = []
            result = runner.invoke(cli, ["--no-scrape", "compare", "nonexistent"])
            assert result.exit_code == 0
            assert "No apps found" in result.output
            instance.close.assert_called_once()
