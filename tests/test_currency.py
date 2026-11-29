"""Tests for core/currency.py. The network is faked, so these run offline."""

import pytest
import requests

from core.currency import CurrencyError, CurrencyService


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")

    def json(self):
        return self._payload


GOOD_PAYLOAD = {
    "result": "success",
    "base_code": "USD",
    "time_last_update_unix": 1_764_374_400,
    "rates": {"USD": 1, "EUR": 0.86, "CAD": 1.4},
}


def offline_get(*_args, **_kwargs):
    raise requests.ConnectionError("no internet")


def test_live_fetch_writes_cache(tmp_path):
    cache = tmp_path / "currency_cache.json"
    service = CurrencyService(cache, http_get=lambda *a, **k: FakeResponse(GOOD_PAYLOAD))
    snap = service.get_rates()
    assert snap.rates["EUR"] == 0.86
    assert not snap.from_cache
    assert cache.exists()

    cached = service.load_cache()
    assert cached is not None and cached.from_cache
    assert cached.rates == snap.rates
    assert cached.provider_updated == GOOD_PAYLOAD["time_last_update_unix"]


def test_offline_falls_back_to_cache(tmp_path):
    cache = tmp_path / "currency_cache.json"
    CurrencyService(cache, http_get=lambda *a, **k: FakeResponse(GOOD_PAYLOAD)).get_rates()

    offline = CurrencyService(cache, http_get=offline_get)
    snap = offline.get_rates()
    assert snap.from_cache
    assert snap.error and "reach" in snap.error
    assert snap.rates["CAD"] == 1.4
    assert snap.updated_text  # something printable for "Rates last updated: ..."


def test_offline_without_cache_raises(tmp_path):
    service = CurrencyService(tmp_path / "missing.json", http_get=offline_get)
    with pytest.raises(CurrencyError):
        service.get_rates()


@pytest.mark.parametrize("payload", [
    {"result": "error", "error-type": "unsupported-code"},
    {"result": "success", "rates": {}},
    ["not", "a", "dict"],
])
def test_bad_server_data(tmp_path, payload):
    service = CurrencyService(tmp_path / "c.json", http_get=lambda *a, **k: FakeResponse(payload))
    with pytest.raises(CurrencyError):
        service.fetch_live()


def test_http_error(tmp_path):
    service = CurrencyService(tmp_path / "c.json", http_get=lambda *a, **k: FakeResponse({}, status=503))
    with pytest.raises(CurrencyError):
        service.fetch_live()


def test_corrupt_cache_is_ignored(tmp_path):
    cache = tmp_path / "currency_cache.json"
    cache.write_text("{ this is not json", encoding="utf-8")
    assert CurrencyService(cache, http_get=offline_get).load_cache() is None
