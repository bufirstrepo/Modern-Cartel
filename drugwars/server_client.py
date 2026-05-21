"""
server_client.py — Master server HTTP client with offline fallback.

Design rules (DESIGN.md §14.1):
  - Single global master server.
  - Every client attempts to connect on launch.
  - Offline fallback: if unreachable, launch in offline mode with local cache.
  - Profile syncs back to server on next successful connection.
  - Zero third-party networking libs — stdlib urllib only.
  - Zero pygame imports.

Usage:
    client = ServerClient(base_url="https://myserver.replit.app", profile_id=pid, save_dir="/path")
    if client.connect():
        t3 = client.fetch_t3()          # live T3 map
    else:
        t3 = client.load_cache()        # offline fallback

    client.report_trade("nyc", "marijuana", qty=10, is_buy=True)  # fire-and-forget
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Optional

from systems.server_sync import (
    load_server_cache,
    merge_server_response,
    save_server_cache,
)

_TIMEOUT = 4       # seconds — keep UI responsive
_API_VER = "/api"


class ServerClient:
    """
    Manages the connection to the Drug Wars Global master server.

    All methods are safe to call when disconnected — they silently fall back
    to cached or default data rather than raising exceptions.
    """

    def __init__(
        self,
        base_url: str,
        profile_id: str,
        save_dir: str,
        player_name: str = "Player",
        portrait_id: int = 1,
    ) -> None:
        """
        Args:
            base_url:    Master server root URL (no trailing slash).
            profile_id:  UUID from PlayerProfile — used as server identity.
            save_dir:    Path to platformdirs save directory for cache files.
            player_name: Display name (synced to server on connect).
            portrait_id: Portrait selection (1-24).
        """
        self.base_url    = base_url.rstrip("/")
        self.profile_id  = profile_id
        self.save_dir    = save_dir
        self.player_name = player_name
        self.portrait_id = portrait_id

        self._connected  = False
        self._t3_cache: dict[str, dict[str, float]] = {}

    # ── connection ────────────────────────────────────────────────────────────

    @property
    def is_connected(self) -> bool:
        return self._connected

    def connect(self) -> bool:
        """
        Attempt to register the profile on the master server.

        Returns:
            True if the server is reachable and profile registration succeeds.
            False on any network error (game launches offline).
        """
        try:
            self._post(
                "/profile/register",
                {
                    "profile_id":  self.profile_id,
                    "player_name": self.player_name,
                    "portrait_id": self.portrait_id,
                },
            )
            self._connected = True
            # Seed T3 cache from server on successful connect
            self._t3_cache = self._fetch_t3_raw()
            return True
        except Exception:
            self._connected = False
            self._t3_cache  = self.load_cache()
            return False

    def disconnect(self) -> None:
        """Save T3 cache to disk and mark as disconnected."""
        if self._t3_cache:
            save_server_cache(self._t3_cache, self.save_dir)
        self._connected = False

    # ── T3 market sync ────────────────────────────────────────────────────────

    def fetch_t3(self) -> dict[str, dict[str, float]]:
        """
        Return the current T3 factor map.

        If connected: fetches live data from server, updates cache.
        If offline:   returns the last cached map (or empty dict → all 1.0).

        Called by GameState.sync_t3() every ~5 minutes.
        """
        if not self._connected:
            return self._t3_cache

        try:
            fresh = self._fetch_t3_raw()
            self._t3_cache = fresh
            save_server_cache(fresh, self.save_dir)
            return fresh
        except Exception:
            # Network glitch — use cache, don't mark disconnected
            return self._t3_cache

    def _fetch_t3_raw(self) -> dict[str, dict[str, float]]:
        """GET /api/market/t3 — may raise on network error."""
        data = self._get("/market/t3")
        return merge_server_response(data)

    def report_trade(
        self,
        city_id: str,
        drug_id: str,
        qty:     int,
        is_buy:  bool,
    ) -> None:
        """
        Fire-and-forget trade report.  Swallows all errors silently.

        Calling this when offline is safe — the call returns immediately.
        """
        if not self._connected:
            return
        try:
            self._post(
                "/market/trade",
                {
                    "profile_id": self.profile_id,
                    "city_id":    city_id,
                    "drug_id":    drug_id,
                    "qty":        qty,
                    "is_buy":     is_buy,
                },
            )
        except Exception:
            pass

    # ── zone queries ──────────────────────────────────────────────────────────

    def fetch_zones(self) -> list[dict]:
        """
        Return list of active War Zones.

        Returns [] when offline or on any error.
        """
        if not self._connected:
            return []
        try:
            data = self._get("/zones")
            return data.get("zones", []) if isinstance(data, dict) else []
        except Exception:
            return []

    # ── cache helpers ─────────────────────────────────────────────────────────

    def load_cache(self) -> dict[str, dict[str, float]]:
        """Load cached T3 map from disk (called on startup when offline)."""
        return load_server_cache(self.save_dir)

    def save_cache(self) -> None:
        """Explicitly flush T3 cache to disk."""
        save_server_cache(self._t3_cache, self.save_dir)

    # ── HTTP helpers ──────────────────────────────────────────────────────────

    def _get(self, path: str) -> dict:
        """Perform a GET request.  Raises on network or HTTP error."""
        url = self.base_url + _API_VER + path
        req = urllib.request.Request(url, method="GET")
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
        return json.loads(raw)

    def _post(self, path: str, payload: dict) -> dict:
        """Perform a POST request with JSON body.  Raises on network or HTTP error."""
        url  = self.base_url + _API_VER + path
        body = json.dumps(payload).encode("utf-8")
        req  = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept",       "application/json")
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw.strip() else {}
