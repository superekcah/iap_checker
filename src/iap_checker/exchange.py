"""Exchange rate conversion utility."""

from typing import Optional

import httpx

EXCHANGE_RATE_API_URL = "https://open.er-api.com/v6/latest/CNY"


class ExchangeRateConverter:
    """Converts prices to CNY using live exchange rates."""

    def __init__(self):
        self._rates: Optional[dict[str, float]] = None

    def _fetch_rates(self) -> None:
        """Fetch exchange rates from API. Rates are relative to 1 CNY."""
        try:
            response = httpx.get(EXCHANGE_RATE_API_URL, timeout=10)
            response.raise_for_status()
            data = response.json()
            if data.get("result") == "success":
                self._rates = data.get("rates", {})
            else:
                self._rates = {}
        except Exception:
            self._rates = {}

    def to_cny(self, amount: Optional[float], currency: str) -> Optional[float]:
        """Convert an amount to CNY.

        Args:
            amount: The price amount to convert.
            currency: The source currency code (e.g. "USD", "JPY").

        Returns:
            The equivalent amount in CNY, or None if conversion is not possible.
        """
        if amount is None:
            return None

        if currency == "CNY":
            return amount

        if self._rates is None:
            self._fetch_rates()

        rate = self._rates.get(currency)
        if not rate:
            return None

        # rates are "1 CNY = X currency", so CNY = amount / rate
        return round(amount / rate, 2)
