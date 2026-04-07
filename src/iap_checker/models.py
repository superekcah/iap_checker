"""Pydantic data models for iap-checker."""

from typing import Optional
from pydantic import BaseModel


class AppInfo(BaseModel):
    """App information from iTunes API."""

    app_id: str
    bundle_id: str
    name: str
    developer: str
    version: str
    price: Optional[float]
    currency: str
    is_free: bool
    country: str
    track_view_url: Optional[str] = None


class IAPInfo(BaseModel):
    """In-app purchase information."""

    iap_id: str
    name: str
    price: Optional[float]
    currency: str
    iap_type: str  # consumable, non-consumable, subscription
    description: Optional[str] = None


class PriceComparison(BaseModel):
    """Price comparison across countries."""

    app_name: str
    bundle_id: str
    developer: str
    results: dict[str, AppInfo]
    iap_items: Optional[dict[str, list[IAPInfo]]] = None
