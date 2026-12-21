"""Register the Tarif électricité FR Lovelace card.

The card JS is served from the integration and added as a Lovelace resource,
with a hash of its content in the URL so browsers drop a cached old card. In
YAML mode, where resources are read-only, it is loaded as an extra frontend
module instead.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_STATIC_KEY = "frontend_static"
_SCHEDULED_KEY = "frontend_resource_scheduled"
_RESOURCE_ID_KEY = "frontend_resource_id"
_EXTRA_JS_KEY = "frontend_extra_js"

CARD_URL = "/tarif_electricite_fr/tarif-electricite-card.js"
CARD_PATH = Path(__file__).parent / "frontend" / "tarif-electricite-card.js"


def versioned_url() -> str:
    """The card URL with a hash of the JS (the static path is cached for long)."""
    try:
        digest = hashlib.sha256(CARD_PATH.read_bytes()).hexdigest()[:12]
    except OSError:
        return CARD_URL
    return f"{CARD_URL}?v={digest}"


async def _async_register_resource(hass: HomeAssistant, url: str) -> str | None:
    """Add or update the Lovelace resource, None when resources can't be changed."""
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None)
    # YAML mode resources are read-only
    if resources is None or not hasattr(resources, "async_create_item"):
        return None
    try:
        # Creating an item in a collection not loaded yet would overwrite the
        # stored resources
        if hasattr(resources, "loaded") and not resources.loaded:
            await resources.async_load()
            resources.loaded = True
        for item in resources.async_items():
            if item.get("url", "").split("?", 1)[0] != CARD_URL:
                continue
            if item.get("url") != url:
                await resources.async_update_item(item["id"], {"res_type": "module", "url": url})
            return item["id"]
        item = await resources.async_create_item({"res_type": "module", "url": url})
        return item["id"]
    except Exception as err:  # noqa: BLE001 - never fail the setup for the card
        _LOGGER.warning("Unable to register the card as a Lovelace resource: %s", err)
        return None


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Serve the card and register it; safe to call for every entry."""
    data = hass.data.setdefault(DOMAIN, {})
    # Without the web server (some test setups) there is nothing to serve
    if hass.http is None:
        return
    if not data.get(_STATIC_KEY):
        # Marked before the await: entries set up together at startup would
        # otherwise both register the route, and the second one fails (#12)
        data[_STATIC_KEY] = True
        try:
            await hass.http.async_register_static_paths(
                [StaticPathConfig(CARD_URL, str(CARD_PATH), True)]
            )
        except RuntimeError as err:
            # Already served (the route outlives a reload of the integration)
            _LOGGER.debug("The card is already served: %s", err)
    if data.get(_SCHEDULED_KEY):
        return
    data[_SCHEDULED_KEY] = True

    async def _register(_event: Any = None) -> None:
        url = await hass.async_add_executor_job(versioned_url)
        if resource_id := await _async_register_resource(hass, url):
            data[_RESOURCE_ID_KEY] = resource_id
        elif not data.get(_EXTRA_JS_KEY):
            try:
                add_extra_js_url(hass, url)
            except Exception as err:  # noqa: BLE001 - frontend not set up
                _LOGGER.debug("Unable to load the card as an extra module: %s", err)
                return
            data[_EXTRA_JS_KEY] = url

    # The resource collection may not be loaded yet while Home Assistant starts
    if hass.state is CoreState.running:
        await _register()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _register)


async def async_unload_frontend(hass: HomeAssistant) -> None:
    """Remove the resource once the last entry is gone."""
    data: dict[str, Any] = hass.data.get(DOMAIN, {})
    data.pop(_SCHEDULED_KEY, None)
    if resource_id := data.pop(_RESOURCE_ID_KEY, None):
        resources = getattr(hass.data.get("lovelace"), "resources", None)
        try:
            await resources.async_delete_item(resource_id)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Unable to remove the Lovelace resource: %s", err)
    if url := data.pop(_EXTRA_JS_KEY, None):
        try:
            remove_extra_js_url(hass, url)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Unable to remove the card extra module: %s", err)
