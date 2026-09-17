"""App Store web scraper for IAP prices using Playwright."""

import json
import time
import re
from typing import Optional
from urllib.parse import parse_qs

import httpx

from .config import APPSTORE_URL, IAP_LABELS, RATE_LIMIT_DELAY, STOREFRONT_IDS, SUPPORTED_COUNTRIES, URL_COUNTRY_CODES
from .errors import ScraperError
from .models import IAPInfo


class AppStoreScraper:
    """Scraper for App Store web pages to get IAP prices using Playwright."""

    def __init__(self, timeout: float = 30, delay: float = RATE_LIMIT_DELAY):
        """Args: timeout: Timeout in seconds for Playwright operations."""
        self.timeout_ms = int(timeout * 1000)
        self.delay = delay
        self._playwright = None
        self._browser = None
        self._page = None

    def _ensure_browser(self):
        """Lazily start Playwright browser."""
        if self._browser is None:
            from playwright.sync_api import sync_playwright
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=True)
            self._page = self._browser.new_page()

    def get_app_url(self, identifier: str, country: str) -> str:
        """Get App Store URL for an app."""
        return f"{APPSTORE_URL}/{country.lower()}/app/id{identifier}"

    def _parse_price(self, price_text: str, country: str) -> tuple:
        """Parse price text into amount and currency."""
        if not price_text:
            return None, ""
        # Remove currency symbols and parse
        price_text = price_text.replace("$", "").replace("¥", "").replace("£", "").replace("€", "")
        price_text = price_text.replace("₩", "").replace("HK$", "").replace("NT$", "").replace("A$", "").replace("C$", "")
        price_text = price_text.replace("S$", "").replace("TRY", "").replace("元", "")
        price_text = re.sub(r"[^\d.,]", "", price_text)

        if not price_text:
            return None, ""

        # Handle different decimal separators
        if "," in price_text and "." in price_text:
            if price_text.rfind(",") > price_text.rfind("."):
                price_text = price_text.replace(".", "").replace(",", ".")
            else:
                price_text = price_text.replace(",", "")
        elif "," in price_text:
            # If comma is followed by exactly 3 digits at end, it's a thousands
            # separator (e.g. JPY "3,000", KRW "1,000"). Otherwise it's decimal.
            if re.search(r",\d{3}$", price_text):
                price_text = price_text.replace(",", "")
            else:
                price_text = price_text.replace(",", ".")

        try:
            return float(price_text), SUPPORTED_COUNTRIES.get(country, {}).get("currency", country)
        except ValueError:
            return None, ""

    def _guess_iap_type(self, name: str, description: Optional[str]) -> str:
        """Guess IAP type from name/description."""
        text = f"{name} {description or ''}".lower()
        duration_token = re.search(
            r"(?:^|[_-])\d+(?:m|mo|month|y|yr|year)s?(?:$|[_-])",
            text,
        )
        if "subscription" in text or "month" in text or "year" in text or duration_token:
            return "subscription"
        if "pack" in text or "coin" in text or "gem" in text or "credit" in text:
            return "consumable"
        return "non-consumable"

    def _fallback_iap_id(self, name: str, occurrences: dict[str, int]) -> str:
        """Build an ordered fallback ID when Apple does not expose a product ID."""
        base_id = name.lower().replace(" ", "-")
        occurrences[base_id] = occurrences.get(base_id, 0) + 1
        occurrence = occurrences[base_id]
        return base_id if occurrence == 1 else f"{base_id}--{occurrence}"

    def _find_text_pairs(self, obj) -> list[list[str]]:
        """Recursively search JSON for textPairs arrays near IAP context."""
        results = []
        if isinstance(obj, dict):
            # Check if this dict has textPairs directly
            if "textPairs" in obj:
                pairs = obj["textPairs"]
                if isinstance(pairs, list) and pairs and isinstance(pairs[0], list):
                    results.extend(pairs)
            # Check for items_V3 style with leadingText/trailingText
            if "$kind" in obj and obj.get("$kind") == "textPair":
                leading = obj.get("leadingText", "")
                trailing = obj.get("trailingText", "")
                if leading and trailing:
                    results.append([leading, trailing])
            # Recurse into values
            for key, val in obj.items():
                results.extend(self._find_text_pairs(val))
        elif isinstance(obj, list):
            for item in obj:
                results.extend(self._find_text_pairs(item))
        return results

    def _extract_iaps_from_json(self, page, country: str) -> list[IAPInfo]:
        """Extract IAP items from embedded JSON data in the page.

        The App Store embeds structured data in script tags. We try
        <script id="serialized-server-data"> first, then fall back to
        scanning all <script type="application/json"> tags.
        """
        try:
            data = None

            # Try the known script ID first
            script_el = page.query_selector("script#serialized-server-data")
            if script_el:
                raw = script_el.inner_text()
                data = json.loads(raw)

            # Fall back to scanning all application/json script tags
            if not data:
                script_els = page.query_selector_all('script[type="application/json"]')
                for el in script_els:
                    try:
                        raw = el.inner_text()
                        if not raw or len(raw) < 100:
                            continue
                        candidate = json.loads(raw)
                        # Check if this JSON has the expected structure
                        if isinstance(candidate, list) and candidate:
                            first = candidate[0]
                            if isinstance(first, dict) and "data" in first:
                                data = candidate
                                break
                    except (json.JSONDecodeError, Exception):
                        continue

            if not data:
                return []

            # The JSON structure nests IAP data under shelfMapping.
            # We search recursively for textPairs near IAP-related keys.
            iap_pairs = []

            # Try to find IAP data via known paths
            if isinstance(data, list):
                for entry in data:
                    d = entry.get("data", {}) if isinstance(entry, dict) else {}
                    shelf_mapping = d.get("shelfMapping", {}) if isinstance(d, dict) else {}
                    # Look in inAppPurchases and subscriptions shelves
                    for shelf_key in ("inAppPurchases", "subscriptions"):
                        shelf = shelf_mapping.get(shelf_key)
                        if shelf:
                            iap_pairs.extend(self._find_text_pairs(shelf))

            # If path-based search found nothing, do a broader recursive search
            if not iap_pairs:
                all_pairs = self._find_text_pairs(data)
                # Filter to pairs that look like IAP items (second element looks like a price)
                price_pattern = re.compile(r"[\$€£¥₩]|^\d")
                iap_pairs = [p for p in all_pairs if len(p) >= 2 and price_pattern.search(p[1])]

            if not iap_pairs:
                return []

            # Deduplicate while preserving order
            seen = set()
            items = []
            occurrences: dict[str, int] = {}
            for pair in iap_pairs:
                name, price_text = pair[0], pair[1]
                key = (name, price_text)
                if key in seen:
                    continue
                seen.add(key)

                price, currency = self._parse_price(price_text, country)
                items.append(IAPInfo(
                    iap_id=self._fallback_iap_id(name, occurrences),
                    name=name,
                    price=price,
                    currency=currency,
                    iap_type=self._guess_iap_type(name, None),
                ))
            return items

        except Exception:
            return []

    def _extract_iaps_from_dom(self, page, country: str) -> list[IAPInfo]:
        """Extract IAP items from DOM elements.

        The App Store Information section has a <dt> with a localized
        "In-App Purchases" label, followed by a <dd> containing a
        <details>/<summary> with <li> items, each having two <span>
        children: name and price.
        """
        try:
            # Build list of labels to match: localized label + English fallback
            labels = set()
            localized = IAP_LABELS.get(country)
            if localized:
                labels.add(localized)
            labels.add("In-App Purchases")  # always try English as fallback

            # Find the dt element matching any known IAP label
            dt_elements = page.query_selector_all("dt")
            target_dd = None
            for dt in dt_elements:
                dt_text = (dt.inner_text() or "").strip()
                if any(label in dt_text for label in labels):
                    target_dd = dt.evaluate_handle(
                        "el => el.closest('div')?.querySelector('dd')"
                    ).as_element()
                    break

            if not target_dd:
                return []

            # Expand the details element if present
            details = target_dd.query_selector("details")
            if details:
                summary = details.query_selector("summary")
                if summary:
                    summary.click()
                    # Brief wait for expansion
                    page.wait_for_timeout(500)

            # Get all li items
            li_items = target_dd.query_selector_all("li")
            items = []
            seen = set()
            occurrences: dict[str, int] = {}
            for li in li_items:
                # Skip "Learn More" link items
                if li.query_selector("a"):
                    continue

                spans = li.query_selector_all("span")
                if len(spans) >= 2:
                    name = spans[0].inner_text().strip()
                    price_text = spans[-1].inner_text().strip()

                    if not name or not price_text:
                        continue

                    key = (name, price_text)
                    if key in seen:
                        continue
                    seen.add(key)

                    price, currency = self._parse_price(price_text, country)
                    items.append(IAPInfo(
                        iap_id=self._fallback_iap_id(name, occurrences),
                        name=name,
                        price=price,
                        currency=currency,
                        iap_type=self._guess_iap_type(name, None),
                    ))

            return items

        except Exception:
            return []

    def _extract_iaps_from_api(self, app_id: str, country: str) -> list[IAPInfo]:
        """Extract IAP items via Apple's JSON API using the storefront header."""
        storefront = STOREFRONT_IDS.get(country.upper())
        if not storefront:
            return []

        url_cc = URL_COUNTRY_CODES.get(country.upper(), country.lower())
        url = f"{APPSTORE_URL}/{url_cc}/app/id{app_id}"
        headers = {"X-Apple-Store-Front": storefront}

        try:
            resp = httpx.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return []

            data = resp.json()
            addons = data.get("pageData", {}).get("addOns", [])
            if not addons:
                return []

            items = []
            seen = set()
            occurrences: dict[str, int] = {}
            for addon in addons:
                name = addon.get("name", "")
                price_text = addon.get("price", "")
                if not name:
                    continue

                buy_params = parse_qs(addon.get("buyParams", ""))
                product_id = buy_params.get("salableAdamId", [None])[0]
                offer_name = buy_params.get("offerName", [None])[0]

                key = (product_id, name, price_text)
                if key in seen:
                    continue
                seen.add(key)

                iap_id = product_id or self._fallback_iap_id(name, occurrences)

                price, currency = self._parse_price(price_text, country)
                items.append(IAPInfo(
                    iap_id=iap_id,
                    name=name,
                    price=price,
                    currency=currency,
                    iap_type=self._guess_iap_type(name, offer_name),
                ))
            return items
        except Exception:
            return []

    def scrape_iaps(self, app_id: str, country: str = "US") -> list[IAPInfo]:
        """Scrape IAP prices for an app from its App Store web page.

        Uses three extraction strategies:
        1. Direct API with storefront header (fastest, bypasses geo-redirect)
        2. Embedded JSON in <script id="serialized-server-data">
        3. DOM-based extraction from the Information section (fallback)
        """
        time.sleep(self.delay)

        # Strategy 1: Direct API (no browser needed)
        items = self._extract_iaps_from_api(app_id, country)
        if items:
            return items

        # Strategy 2 & 3: Playwright-based extraction (fallback)
        self._ensure_browser()

        url = self.get_app_url(app_id, country)

        try:
            self._page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            self._page.wait_for_load_state("networkidle", timeout=self.timeout_ms)

            items = self._extract_iaps_from_json(self._page, country)
            if items:
                return items

            return self._extract_iaps_from_dom(self._page, country)

        except Exception as e:
            raise ScraperError(f"Failed to scrape IAPs: {e}")

    def close(self):
        """Close browser and playwright."""
        if self._browser:
            self._browser.close()
        if self._playwright:
            self._playwright.stop()
