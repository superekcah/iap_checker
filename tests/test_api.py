"""Tests for iTunes API client."""

import pytest
from unittest.mock import patch, MagicMock

from iap_checker.api import iTunesClient
from iap_checker.errors import APIError, AppNotFoundError, RateLimitError


class TestiTunesClient:
    """Tests for iTunesClient."""

    @pytest.fixture
    def client(self):
        return iTunesClient(timeout=5)

    def test_search_apps_success(self, client):
        """Test successful app search."""
        mock_response = {
            "resultCount": 2,
            "results": [
                {
                    "trackId": 123456,
                    "bundleId": "com.example.app1",
                    "trackName": "Test App 1",
                    "artistName": "Developer 1",
                    "version": "1.0",
                    "trackPrice": 0.99,
                    "currency": "USD",
                    "isFree": False,
                    "trackViewUrl": "https://apps.apple.com/app/123456",
                },
                {
                    "trackId": 789012,
                    "bundleId": "com.example.app2",
                    "trackName": "Test App 2",
                    "artistName": "Developer 2",
                    "version": "2.0",
                    "trackPrice": None,
                    "currency": "USD",
                    "isFree": True,
                    "trackViewUrl": "https://apps.apple.com/app/789012",
                },
            ],
        }

        with patch.object(client, "_request", return_value=mock_response):
            results = client.search_apps("test", "US", 5)

        assert len(results) == 2
        assert results[0].app_id == "123456"
        assert results[0].bundle_id == "com.example.app1"
        assert results[0].name == "Test App 1"
        assert results[0].price == 0.99
        assert results[0].is_free is False
        assert results[1].is_free is True

    def test_search_apps_empty(self, client):
        """Test search with no results."""
        mock_response = {"resultCount": 0, "results": []}

        with patch.object(client, "_request", return_value=mock_response):
            results = client.search_apps("nonexistent", "US", 5)

        assert len(results) == 0

    def test_lookup_app_success(self, client):
        """Test successful app lookup."""
        mock_response = {
            "resultCount": 1,
            "results": [
                {
                    "trackId": 123456,
                    "bundleId": "com.example.app",
                    "trackName": "Test App",
                    "artistName": "Developer",
                    "version": "1.0",
                    "trackPrice": 2.99,
                    "currency": "USD",
                    "isFree": False,
                    "kind": "software",
                    "trackViewUrl": "https://apps.apple.com/app/123456",
                }
            ],
        }

        with patch.object(client, "_request", return_value=mock_response):
            result = client.lookup_app("com.example.app", "US", "bundle_id")

        assert result is not None
        assert result.app_id == "123456"
        assert result.bundle_id == "com.example.app"
        assert result.price == 2.99

    def test_lookup_app_not_found(self, client):
        """Test lookup with no results."""
        mock_response = {"resultCount": 0, "results": []}

        with patch.object(client, "_request", return_value=mock_response):
            result = client.lookup_app("com.nonexistent", "US", "bundle_id")

        assert result is None

    def test_lookup_app_not_software(self, client):
        """Test lookup returns None for non-software."""
        mock_response = {
            "resultCount": 1,
            "results": [{"kind": "song", "trackName": "Test Song"}],
        }

        with patch.object(client, "_request", return_value=mock_response):
            with pytest.raises(AppNotFoundError):
                client.lookup_app("123", "US", "app_id")

    def test_api_error(self, client):
        """Test API error handling."""
        with pytest.raises(APIError):
            client._request("https://itunes.apple.com/invalid", {})

    def test_close(self, client):
        """Test client close."""
        client.close()
