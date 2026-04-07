# iOS App Price Checker

CLI tool for querying iOS app information and comparing prices across App Store regions.

## Features

- Search iOS apps by name
- Look up app details by Bundle ID or App ID
- Compare app prices across multiple countries
- Web scraping for IAP (in-app purchase) prices

## Installation

```bash
uv sync
```

## Usage

```bash
# Search for apps
uv run iap-checker search "Angry Birds" -c US,CN,JP

# Lookup by Bundle ID
uv run iap-checker lookup com.rovio.angrybirds -c US,CN,JP

# Compare prices across countries
uv run iap-checker compare "Angry Birds" -c US,CN,JP,KR,HK,TW,TR
```

## Supported Countries

US, CN, JP, KR, HK, TW, SG, UK, DE, FR, AU, CA, TR
