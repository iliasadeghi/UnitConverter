"""Live currency exchange rates, with an offline cache.

Rates come from https://open.er-api.com (free, no API key). Each successful
download is saved to a JSON file with a timestamp. If the internet is down,
we fall back to the last saved rates, so the app always has *something* to
show.

Threading
---------
A network request can take seconds. If we did it on the UI thread, the
window would freeze ("Not responding") until it finished. So the UI calls
:meth:`CurrencyService.get_rates` from a background thread. That method only
does network and file work and never touches Tk widgets, which is what makes
it safe to run on another thread.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import requests

from core.storage import atomic_write_json, read_json

API_URL = "https://open.er-api.com/v6/latest/USD"
REQUEST_TIMEOUT_SECONDS = 10


class CurrencyError(RuntimeError):
    """Raised when rates can't be downloaded *and* there is no cache."""


@dataclass
class RatesSnapshot:
    """A set of exchange rates and where/when they came from.

    Attributes:
        rates: Units of each currency per 1 USD, e.g. ``{"EUR": 0.92}``.
        fetched_at: When *we* downloaded them (Unix timestamp, seconds).
        provider_updated: When the provider last updated them (Unix timestamp).
        from_cache: True if these came from the local file, not the internet.
        error: If a live fetch failed and we fell back to the cache, why it failed.
    """

    rates: dict[str, float]
    fetched_at: float
    provider_updated: float | None = None
    from_cache: bool = False
    error: str | None = None

    @property
    def updated_text(self) -> str:
        """Local time of the provider's last update (or our download), for the UI."""
        stamp = self.provider_updated or self.fetched_at
        return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")

    def age_seconds(self, now: float | None = None) -> float:
        """How many seconds ago we downloaded these rates."""
        return (now if now is not None else time.time()) - self.fetched_at


# Type of the function used to make HTTP GET requests. Tests pass a fake one.
HttpGet = Callable[..., Any]


class CurrencyService:
    """Downloads exchange rates and caches them on disk."""

    def __init__(self, cache_file: Path, url: str = API_URL, http_get: HttpGet = requests.get) -> None:
        self.cache_file = cache_file
        self.url = url
        self._http_get = http_get

    # -- cache ---------------------------------------------------------------
    def load_cache(self) -> RatesSnapshot | None:
        """Return the cached rates, or None if there's no valid cache file."""
        data = read_json(self.cache_file, default=None)
        if not isinstance(data, dict):
            return None
        rates = data.get("rates")
        fetched_at = data.get("fetched_at")
        if not isinstance(rates, dict) or not rates or not isinstance(fetched_at, (int, float)):
            return None
        return RatesSnapshot(rates=_clean_rates(rates), fetched_at=float(fetched_at),
                             provider_updated=data.get("provider_updated"), from_cache=True)

    def _save_cache(self, snapshot: RatesSnapshot) -> None:
        atomic_write_json(self.cache_file, {
            "base": "USD",
            "rates": snapshot.rates,
            "fetched_at": snapshot.fetched_at,
            "provider_updated": snapshot.provider_updated,
        })

    # -- network -------------------------------------------------------------
    def fetch_live(self) -> RatesSnapshot:
        """Download fresh rates and save them to the cache.

        Raises:
            CurrencyError: on any network or data problem.
        """
        try:
            response = self._http_get(self.url, timeout=REQUEST_TIMEOUT_SECONDS)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            raise CurrencyError(f"Couldn't reach the rates server ({type(exc).__name__}).") from exc
        except ValueError as exc:  # response wasn't valid JSON
            raise CurrencyError("The rates server sent an invalid response.") from exc

        if not isinstance(payload, dict) or payload.get("result") != "success":
            raise CurrencyError("The rates server returned an error.")
        rates = payload.get("rates")
        if not isinstance(rates, dict) or not rates:
            raise CurrencyError("The rates server returned no rates.")

        snapshot = RatesSnapshot(rates=_clean_rates(rates), fetched_at=time.time(),
                                 provider_updated=payload.get("time_last_update_unix"))
        try:
            self._save_cache(snapshot)
        except OSError:
            pass  # not being able to cache is not fatal; we still have the rates
        return snapshot

    def get_rates(self) -> RatesSnapshot:
        """Try a live download; if that fails, fall back to the cache.

        Raises:
            CurrencyError: only if the download failed AND there's no cache.
        """
        try:
            return self.fetch_live()
        except CurrencyError as exc:
            cached = self.load_cache()
            if cached is None:
                raise CurrencyError(f"{exc} No saved rates are available yet.") from exc
            cached.error = str(exc)
            return cached


def _clean_rates(rates: dict[str, Any]) -> dict[str, float]:
    """Keep only valid ``code -> positive number`` entries."""
    return {str(code).upper(): float(rate) for code, rate in rates.items()
            if isinstance(rate, (int, float)) and rate > 0}
