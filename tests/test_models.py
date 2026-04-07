"""Tests for data models."""

import pytest
from pydantic import ValidationError

from iap_checker.models import AppInfo, IAPInfo, PriceComparison


class TestAppInfo:
    """Tests for AppInfo model."""

    def test_valid_app_info(self):
        """Test valid AppInfo creation."""
        app = AppInfo(
            app_id="123456",
            bundle_id="com.example.app",
            name="Test App",
            developer="Developer",
            version="1.0",
            price=0.99,
            currency="USD",
            is_free=False,
            country="US",
        )
        assert app.app_id == "123456"
        assert app.price == 0.99
        assert app.is_free is False

    def test_free_app(self):
        """Test free app."""
        app = AppInfo(
            app_id="123456",
            bundle_id="com.example.app",
            name="Test App",
            developer="Developer",
            version="1.0",
            price=None,
            currency="USD",
            is_free=True,
            country="US",
        )
        assert app.price is None
        assert app.is_free is True

    def test_optional_fields(self):
        """Test optional fields."""
        app = AppInfo(
            app_id="123456",
            bundle_id="com.example.app",
            name="Test App",
            developer="Developer",
            version="1.0",
            price=0,
            currency="USD",
            is_free=False,
            country="US",
        )
        assert app.track_view_url is None


class TestIAPInfo:
    """Tests for IAPInfo model."""

    def test_valid_iap_info(self):
        """Test valid IAPInfo creation."""
        iap = IAPInfo(
            iap_id="remove-ads",
            name="Remove Ads",
            price=1.99,
            currency="USD",
            iap_type="non-consumable",
            description="Remove all advertisements",
        )
        assert iap.iap_id == "remove-ads"
        assert iap.price == 1.99
        assert iap.iap_type == "non-consumable"

    def test_subscription_iap(self):
        """Test subscription IAP."""
        iap = IAPInfo(
            iap_id="premium-monthly",
            name="Premium Monthly",
            price=4.99,
            currency="USD",
            iap_type="subscription",
        )
        assert iap.iap_type == "subscription"


class TestPriceComparison:
    """Tests for PriceComparison model."""

    def test_valid_price_comparison(self):
        """Test valid PriceComparison creation."""
        app1 = AppInfo(
            app_id="123",
            bundle_id="com.example.app",
            name="Test App",
            developer="Dev",
            version="1.0",
            price=0.99,
            currency="USD",
            is_free=False,
            country="US",
        )
        app2 = AppInfo(
            app_id="123",
            bundle_id="com.example.app",
            name="Test App",
            developer="Dev",
            version="1.0",
            price=6.0,
            currency="CNY",
            is_free=False,
            country="CN",
        )

        comparison = PriceComparison(
            app_name="Test App",
            bundle_id="com.example.app",
            developer="Dev",
            results={"US": app1, "CN": app2},
        )

        assert comparison.app_name == "Test App"
        assert len(comparison.results) == 2
        assert comparison.iap_items is None

    def test_with_iap_items(self):
        """Test PriceComparison with IAP items."""
        iap = IAPInfo(
            iap_id="coins-100",
            name="100 Coins",
            price=0.99,
            currency="USD",
            iap_type="consumable",
        )

        comparison = PriceComparison(
            app_name="Test Game",
            bundle_id="com.example.game",
            developer="Dev",
            results={},
            iap_items={"US": [iap]},
        )

        assert comparison.iap_items is not None
        assert len(comparison.iap_items["US"]) == 1
