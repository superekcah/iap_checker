"""Tests for App Store scraper."""

import json
import pytest
from unittest.mock import patch, MagicMock

from iap_checker.scraper import AppStoreScraper
from iap_checker.models import IAPInfo


class TestAppStoreScraper:
    """Tests for AppStoreScraper."""

    @pytest.fixture
    def scraper(self):
        return AppStoreScraper(timeout=5)

    def test_get_app_url(self, scraper):
        """Test App Store URL generation."""
        url = scraper.get_app_url("123456789", "US")
        assert url == "https://apps.apple.com/us/app/id123456789"

    def test_get_app_url_country_code(self, scraper):
        """Test URL with different country codes."""
        url = scraper.get_app_url("123456789", "CN")
        assert url == "https://apps.apple.com/cn/app/id123456789"

    def test_parse_price_us(self, scraper):
        """Test USD price parsing."""
        price, currency = scraper._parse_price("$1.99", "US")
        assert price == 1.99
        assert currency == "USD"

    def test_parse_price_cny(self, scraper):
        """Test CNY price parsing."""
        price, currency = scraper._parse_price("¥6.00", "CN")
        assert price == 6.0
        assert currency == "CNY"

    def test_parse_price_jpy(self, scraper):
        """Test JPY price parsing."""
        price, currency = scraper._parse_price("¥120", "JP")
        assert price == 120.0
        assert currency == "JPY"

    def test_parse_price_eur(self, scraper):
        """Test EUR price parsing."""
        price, currency = scraper._parse_price("€0.89", "DE")
        assert price == 0.89
        assert currency == "EUR"

    def test_parse_price_invalid(self, scraper):
        """Test invalid price parsing."""
        price, currency = scraper._parse_price("invalid", "US")
        assert price is None

    def test_guess_iap_type_subscription(self, scraper):
        """Test subscription type detection."""
        iap_type = scraper._guess_iap_type("Premium Monthly", "Subscribe for a month")
        assert iap_type == "subscription"

    def test_guess_iap_type_subscription_from_offer_name(self, scraper):
        """Test subscription detection from Apple's offer name duration token."""
        assert scraper._guess_iap_type(
            "ChatGPT Plus", "oai_chatgpt_plus_1999_1m"
        ) == "subscription"
        assert scraper._guess_iap_type(
            "ChatGPT Plus", "oai_chatgpt_plus_20000_1y"
        ) == "subscription"

    def test_guess_iap_type_consumable(self, scraper):
        """Test consumable type detection."""
        iap_type = scraper._guess_iap_type("100 Coins", "Get 100 coins")
        assert iap_type == "consumable"

    def test_guess_iap_type_non_consumable(self, scraper):
        """Test non-consumable type detection."""
        iap_type = scraper._guess_iap_type("Remove Ads", "Removes ads")
        assert iap_type == "non-consumable"

    def test_close(self, scraper):
        """Test scraper close."""
        scraper.close()


class TestExtractIAPsFromJSON:
    """Tests for JSON-based IAP extraction."""

    @pytest.fixture
    def scraper(self):
        return AppStoreScraper(timeout=5)

    def _make_page_with_json(self, json_data):
        """Create a mock page with serialized-server-data script element."""
        mock_page = MagicMock()
        script_el = MagicMock()
        script_el.inner_text.return_value = json.dumps(json_data)
        mock_page.query_selector.return_value = script_el
        return mock_page

    def test_extract_from_text_pairs(self, scraper):
        """Test extraction from textPairs in shelfMapping."""
        data = [{
            "data": {
                "shelfMapping": {
                    "inAppPurchases": {
                        "textPairs": [
                            ["ChatGPT Plus", "$19.99"],
                            ["100 Credits", "$4.00"],
                        ]
                    }
                }
            }
        }]
        page = self._make_page_with_json(data)
        items = scraper._extract_iaps_from_json(page, "US")

        assert len(items) == 2
        assert items[0].name == "ChatGPT Plus"
        assert items[0].price == 19.99
        assert items[0].currency == "USD"
        assert items[1].name == "100 Credits"
        assert items[1].price == 4.0
        assert items[1].iap_type == "consumable"

    def test_extract_from_subscriptions_shelf(self, scraper):
        """Test extraction from subscriptions shelf."""
        data = [{
            "data": {
                "shelfMapping": {
                    "subscriptions": {
                        "textPairs": [
                            ["Premium Monthly", "$9.99"],
                        ]
                    }
                }
            }
        }]
        page = self._make_page_with_json(data)
        items = scraper._extract_iaps_from_json(page, "US")

        assert len(items) == 1
        assert items[0].name == "Premium Monthly"
        assert items[0].iap_type == "subscription"

    def test_extract_deduplicates(self, scraper):
        """Test that duplicate entries are removed."""
        data = [{
            "data": {
                "shelfMapping": {
                    "inAppPurchases": {
                        "textPairs": [
                            ["Item A", "$1.99"],
                            ["Item A", "$1.99"],
                        ]
                    }
                }
            }
        }]
        page = self._make_page_with_json(data)
        items = scraper._extract_iaps_from_json(page, "US")
        assert len(items) == 1

    def test_no_script_element(self, scraper):
        """Test graceful handling when no script element exists."""
        mock_page = MagicMock()
        mock_page.query_selector.return_value = None
        items = scraper._extract_iaps_from_json(mock_page, "US")
        assert items == []

    def test_invalid_json(self, scraper):
        """Test graceful handling of invalid JSON."""
        mock_page = MagicMock()
        script_el = MagicMock()
        script_el.inner_text.return_value = "not valid json"
        mock_page.query_selector.return_value = script_el
        items = scraper._extract_iaps_from_json(mock_page, "US")
        assert items == []

    def test_extract_with_different_country(self, scraper):
        """Test currency mapping for different countries."""
        data = [{
            "data": {
                "shelfMapping": {
                    "inAppPurchases": {
                        "textPairs": [
                            ["Premium", "¥120"],
                        ]
                    }
                }
            }
        }]
        page = self._make_page_with_json(data)
        items = scraper._extract_iaps_from_json(page, "JP")
        assert len(items) == 1
        assert items[0].currency == "JPY"

    def test_same_name_different_prices_get_distinct_fallback_ids(self, scraper):
        """Fallback extraction must preserve multiple products with one display name."""
        data = [{
            "data": {
                "shelfMapping": {
                    "subscriptions": {
                        "textPairs": [
                            ["ChatGPT Plus", "$19.99"],
                            ["ChatGPT Plus", "$200.00"],
                        ]
                    }
                }
            }
        }]
        page = self._make_page_with_json(data)

        items = scraper._extract_iaps_from_json(page, "US")

        assert [item.iap_id for item in items] == [
            "chatgpt-plus",
            "chatgpt-plus--2",
        ]


class TestExtractIAPsFromDOM:
    """Tests for DOM-based IAP extraction."""

    @pytest.fixture
    def scraper(self):
        return AppStoreScraper(timeout=5)

    def test_extract_from_dom(self, scraper):
        """Test DOM-based extraction with proper structure."""
        mock_page = MagicMock()

        # Mock dt elements
        dt_iap = MagicMock()
        dt_iap.inner_text.return_value = "In-App Purchases"

        # Mock dd element with details/summary
        mock_dd = MagicMock()
        mock_details = MagicMock()
        mock_summary = MagicMock()
        mock_dd.query_selector.return_value = mock_details
        mock_details.query_selector.return_value = mock_summary

        # Mock evaluate_handle to return dd
        mock_handle = MagicMock()
        mock_handle.as_element.return_value = mock_dd
        dt_iap.evaluate_handle.return_value = mock_handle

        mock_page.query_selector_all.return_value = [dt_iap]

        # Mock li items with spans
        li1 = MagicMock()
        li1.query_selector.return_value = None  # no <a> link
        span1_name = MagicMock()
        span1_name.inner_text.return_value = "ChatGPT Plus"
        span1_price = MagicMock()
        span1_price.inner_text.return_value = "$19.99"
        li1.query_selector_all.return_value = [span1_name, span1_price]

        li2 = MagicMock()
        li2.query_selector.return_value = None
        span2_name = MagicMock()
        span2_name.inner_text.return_value = "100 Credits"
        span2_price = MagicMock()
        span2_price.inner_text.return_value = "$4.00"
        li2.query_selector_all.return_value = [span2_name, span2_price]

        # "Learn More" link item - should be skipped
        li_link = MagicMock()
        li_link.query_selector.return_value = MagicMock()  # has <a>

        mock_dd.query_selector_all.return_value = [li1, li2, li_link]

        items = scraper._extract_iaps_from_dom(mock_page, "US")

        assert len(items) == 2
        assert items[0].name == "ChatGPT Plus"
        assert items[0].price == 19.99
        assert items[0].currency == "USD"
        assert items[1].name == "100 Credits"
        assert items[1].price == 4.0
        assert items[1].iap_type == "consumable"

    def test_no_iap_section(self, scraper):
        """Test when no In-App Purchases dt exists."""
        mock_page = MagicMock()
        dt_other = MagicMock()
        dt_other.inner_text.return_value = "Seller"
        mock_page.query_selector_all.return_value = [dt_other]

        items = scraper._extract_iaps_from_dom(mock_page, "US")
        assert items == []

    def test_localized_iap_label(self, scraper):
        """Test DOM extraction with localized IAP label (e.g. Japanese)."""
        mock_page = MagicMock()

        # Japanese label "アプリ内購入"
        dt_iap = MagicMock()
        dt_iap.inner_text.return_value = "アプリ内購入"

        mock_dd = MagicMock()
        mock_details = MagicMock()
        mock_summary = MagicMock()
        mock_dd.query_selector.return_value = mock_details
        mock_details.query_selector.return_value = mock_summary

        mock_handle = MagicMock()
        mock_handle.as_element.return_value = mock_dd
        dt_iap.evaluate_handle.return_value = mock_handle

        mock_page.query_selector_all.return_value = [dt_iap]

        li1 = MagicMock()
        li1.query_selector.return_value = None
        span_name = MagicMock()
        span_name.inner_text.return_value = "プレミアム"
        span_price = MagicMock()
        span_price.inner_text.return_value = "¥3,000"
        li1.query_selector_all.return_value = [span_name, span_price]

        mock_dd.query_selector_all.return_value = [li1]

        # Country is JP - should match Japanese label
        items = scraper._extract_iaps_from_dom(mock_page, "JP")

        assert len(items) == 1
        assert items[0].name == "プレミアム"
        assert items[0].price == 3000.0
        assert items[0].currency == "JPY"


class TestExtractIAPsFromAPI:
    """Tests for storefront API extraction."""

    @pytest.fixture
    def scraper(self):
        return AppStoreScraper(timeout=5)

    def test_extracts_stable_ids_and_preserves_same_name_subscriptions(self, scraper):
        response = MagicMock(status_code=200)
        response.json.return_value = {
            "pageData": {
                "addOns": [
                    {
                        "name": "ChatGPT Plus",
                        "price": "₺999,99",
                        "buyParams": (
                            "productType=A&salableAdamId=6448311597&"
                            "offerName=oai_chatgpt_plus_1999_1m"
                        ),
                    },
                    {
                        "name": "ChatGPT Plus",
                        "price": "₺9.999,99",
                        "buyParams": (
                            "productType=A&salableAdamId=6745416289&"
                            "offerName=oai_chatgpt_plus_20000_1y"
                        ),
                    },
                ]
            }
        }

        with patch("iap_checker.scraper.httpx.get", return_value=response):
            items = scraper._extract_iaps_from_api("6448311069", "TR")

        assert [item.iap_id for item in items] == ["6448311597", "6745416289"]
        assert [item.price for item in items] == [999.99, 9999.99]
        assert [item.iap_type for item in items] == [
            "subscription",
            "subscription",
        ]


class TestScrapeIAPsFallback:
    """Tests for the scrape_iaps fallback chain."""

    @pytest.fixture
    def scraper(self):
        return AppStoreScraper(timeout=5)

    def test_json_success_skips_dom(self, scraper):
        """When JSON extraction succeeds, DOM extraction is not attempted."""
        json_items = [IAPInfo(
            iap_id="test", name="Test", price=1.99,
            currency="USD", iap_type="non-consumable",
        )]

        with patch.object(scraper, "_ensure_browser"), \
             patch.object(scraper, "_extract_iaps_from_json", return_value=json_items) as mock_json, \
             patch.object(scraper, "_extract_iaps_from_dom") as mock_dom:
            scraper._page = MagicMock()
            items = scraper.scrape_iaps("123", "US")

            assert items == json_items
            mock_json.assert_called_once()
            mock_dom.assert_not_called()

    def test_json_empty_falls_back_to_dom(self, scraper):
        """When JSON extraction returns empty, DOM extraction is tried."""
        dom_items = [IAPInfo(
            iap_id="test", name="Test", price=1.99,
            currency="USD", iap_type="non-consumable",
        )]

        with patch.object(scraper, "_ensure_browser"), \
             patch.object(scraper, "_extract_iaps_from_json", return_value=[]) as mock_json, \
             patch.object(scraper, "_extract_iaps_from_dom", return_value=dom_items) as mock_dom:
            scraper._page = MagicMock()
            items = scraper.scrape_iaps("123", "US")

            assert items == dom_items
            mock_json.assert_called_once()
            mock_dom.assert_called_once()
