"""Custom exceptions for iap-checker."""


class IAPCheckerError(Exception):
    """Base exception for iap-checker."""

    pass


class AppNotFoundError(IAPCheckerError):
    """App not found in API response."""

    pass


class RateLimitError(IAPCheckerError):
    """API rate limit exceeded."""

    pass


class InvalidCountryError(IAPCheckerError):
    """Unsupported country code."""

    pass


class APIError(IAPCheckerError):
    """iTunes API returned an error."""

    pass


class ScraperError(IAPCheckerError):
    """Scraping failed."""

    pass
