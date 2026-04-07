"""iTunes API client for iap-checker."""

import time
import httpx
from typing import Optional

from .config import ITUNES_SEARCH_URL, ITUNES_LOOKUP_URL, RATE_LIMIT_DELAY
from .errors import APIError, AppNotFoundError, RateLimitError
from .models import AppInfo

MAX_RETRIES = 3
BACKOFF_FACTOR = 2


class iTunesClient:
    """Client for iTunes Search/Lookup API."""

    def __init__(self, timeout: int = 10, delay: float = RATE_LIMIT_DELAY):
        self.timeout = timeout
        self.delay = delay
        self.client = httpx.Client(timeout=timeout)

    def _request(self, url: str, params: dict) -> dict:
        """Make HTTP request with retry logic."""
        for attempt in range(MAX_RETRIES):
            try:
                response = self.client.get(url, params=params)
                if response.status_code == 429:
                    raise RateLimitError("iTunes API rate limit exceeded")
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                if e.response.status_code >= 500:
                    time.sleep(BACKOFF_FACTOR ** attempt)
                    continue
                raise APIError(f"iTunes API error: {e.response.status_code}")
            except httpx.RequestError as e:
                if attempt < MAX_RETRIES - 1:
                    time.sleep(BACKOFF_FACTOR ** attempt)
                    continue
                raise APIError(f"Request failed: {e}")
        raise APIError(f"Request to {url} failed after {MAX_RETRIES} retries")

    def search_apps(
        self, term: str, country: str = "US", limit: int = 5
    ) -> list[AppInfo]:
        """Search for apps by name."""
        # NOTE: Synchronous rate limiting. Consider httpx.AsyncClient for parallel requests.
        time.sleep(self.delay)
        params = {
            "term": term,
            "country": country,
            "entity": "software",
            "limit": limit,
        }
        data = self._request(ITUNES_SEARCH_URL, params)
        results = []
        for item in data.get("results", []):
            results.append(
                AppInfo(
                    app_id=str(item.get("trackId", "")),
                    bundle_id=item.get("bundleId", ""),
                    name=item.get("trackName", ""),
                    developer=item.get("artistName", ""),
                    version=item.get("version", ""),
                    price=item.get("trackPrice") or item.get("price"),
                    currency=item.get("currency", ""),
                    is_free=item.get("isFree", False),
                    country=country,
                    track_view_url=item.get("trackViewUrl"),
                )
            )
        return results

    def lookup_app(
        self, identifier: str, country: str = "US", id_type: str = "bundle_id"
    ) -> Optional[AppInfo]:
        """Look up app by Bundle ID or App ID."""
        # NOTE: Synchronous rate limiting. Consider httpx.AsyncClient for parallel requests.
        time.sleep(self.delay)
        if id_type == "bundle_id":
            params = {"bundleId": identifier, "country": country}
        else:
            params = {"id": identifier, "country": country}

        data = self._request(ITUNES_LOOKUP_URL, params)
        results = data.get("results", [])
        if not results:
            return None

        item = results[0]
        if item.get("kind") != "software":
            raise AppNotFoundError(f"{identifier} is not a software app")

        return AppInfo(
            app_id=str(item.get("trackId", "")),
            bundle_id=item.get("bundleId", ""),
            name=item.get("trackName", ""),
            developer=item.get("artistName", ""),
            version=item.get("version", ""),
            price=item.get("trackPrice") or item.get("price"),
            currency=item.get("currency", ""),
            is_free=item.get("isFree", False),
            country=country,
            track_view_url=item.get("trackViewUrl"),
        )

    def close(self):
        """Close HTTP client."""
        self.client.close()
