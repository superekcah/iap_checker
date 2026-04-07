"""Tests for exchange rate converter."""

import pytest
from unittest.mock import patch, MagicMock

from iap_checker.exchange import ExchangeRateConverter


class TestExchangeRateConverter:

    def _mock_response(self, rates):
        resp = MagicMock()
        resp.json.return_value = {"result": "success", "rates": rates}
        resp.raise_for_status = MagicMock()
        return resp

    def test_to_cny_usd(self):
        converter = ExchangeRateConverter()
        with patch("iap_checker.exchange.httpx.get") as mock_get:
            mock_get.return_value = self._mock_response({"USD": 0.145, "CNY": 1})
            result = converter.to_cny(1.0, "USD")
            assert result == round(1.0 / 0.145, 2)

    def test_to_cny_already_cny(self):
        converter = ExchangeRateConverter()
        result = converter.to_cny(100.0, "CNY")
        assert result == 100.0

    def test_to_cny_none_amount(self):
        converter = ExchangeRateConverter()
        result = converter.to_cny(None, "USD")
        assert result is None

    def test_to_cny_unknown_currency(self):
        converter = ExchangeRateConverter()
        with patch("iap_checker.exchange.httpx.get") as mock_get:
            mock_get.return_value = self._mock_response({"USD": 0.145})
            result = converter.to_cny(10.0, "XYZ")
            assert result is None

    def test_api_failure_returns_none(self):
        converter = ExchangeRateConverter()
        with patch("iap_checker.exchange.httpx.get", side_effect=Exception("timeout")):
            result = converter.to_cny(10.0, "USD")
            assert result is None

    def test_rates_cached(self):
        converter = ExchangeRateConverter()
        with patch("iap_checker.exchange.httpx.get") as mock_get:
            mock_get.return_value = self._mock_response({"USD": 0.145})
            converter.to_cny(1.0, "USD")
            converter.to_cny(2.0, "USD")
            # API should only be called once
            assert mock_get.call_count == 1

    def test_jpy_conversion(self):
        converter = ExchangeRateConverter()
        with patch("iap_checker.exchange.httpx.get") as mock_get:
            mock_get.return_value = self._mock_response({"JPY": 23.19})
            result = converter.to_cny(120.0, "JPY")
            assert result == round(120.0 / 23.19, 2)
