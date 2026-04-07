"""Configuration constants for iap-checker."""

SUPPORTED_COUNTRIES = {
    "US": {"name": "United States", "currency": "USD", "locale": "en_US"},
    "CN": {"name": "China", "currency": "CNY", "locale": "zh_CN"},
    "JP": {"name": "Japan", "currency": "JPY", "locale": "ja_JP"},
    "KR": {"name": "South Korea", "currency": "KRW", "locale": "ko_KR"},
    "HK": {"name": "Hong Kong", "currency": "HKD", "locale": "zh_HK"},
    "TW": {"name": "Taiwan", "currency": "TWD", "locale": "zh_TW"},
    "SG": {"name": "Singapore", "currency": "SGD", "locale": "en_SG"},
    "UK": {"name": "United Kingdom", "currency": "GBP", "locale": "en_GB"},
    "DE": {"name": "Germany", "currency": "EUR", "locale": "de_DE"},
    "FR": {"name": "France", "currency": "EUR", "locale": "fr_FR"},
    "AU": {"name": "Australia", "currency": "AUD", "locale": "en_AU"},
    "CA": {"name": "Canada", "currency": "CAD", "locale": "en_CA"},
    "TR": {"name": "Turkey", "currency": "TRY", "locale": "tr_TR"},
}

DEFAULT_COUNTRIES = ["US"]
COMPARE_DEFAULT_COUNTRIES = ["US", "CN", "JP", "HK", "TW", "TR"]

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
ITUNES_LOOKUP_URL = "https://itunes.apple.com/lookup"
APPSTORE_URL = "https://apps.apple.com"

RATE_LIMIT_DELAY = 0.5
CACHE_TTL_API = 3600
CACHE_TTL_SCRAPER = 86400

IAP_LABELS = {
    "US": "In-App Purchases",
    "UK": "In-App Purchases",
    "AU": "In-App Purchases",
    "CA": "In-App Purchases",
    "SG": "In-App Purchases",
    "CN": "App内购买",
    "HK": "App 內購買",
    "TW": "App內購買",
    "JP": "アプリ内購入",
    "KR": "앱 내 구입",
    "DE": "In-App-Käufe",
    "FR": "Achats intégrés",
    "TR": "Uygulama İçi Satın Almalar",
}
