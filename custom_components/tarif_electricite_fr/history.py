"""Websocket command behind the card's history: what each day cost."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .const import DOMAIN, OPTION_TEMPO
from .coordinator import TarifConfigEntry
from .cost import (
    async_cost_statistics,
    async_daily_energy_cost,
    async_energy_cost,
    current_day,
    day_bounds,
    subscription_share,
)


@callback
def async_setup_history(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_daily_costs)


def _entry(hass: HomeAssistant, device_id: str) -> TarifConfigEntry | None:
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        return None
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.entry_id in device.config_entries:
            return entry
    return None


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/daily_costs",
        vol.Required("device_id"): str,
        vol.Optional("days", default=30): vol.All(int, vol.Range(min=1, max=366)),
    }
)
@websocket_api.async_response
async def ws_daily_costs(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Cost (subscription included) and Tempo colour of each of the last days, oldest first.

    The subscription is today's: its past values are not kept.
    """
    entry = _entry(hass, msg["device_id"])
    if entry is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown device")
        return
    coordinator = entry.runtime_data
    option, data = coordinator.option, coordinator.data
    now = dt_util.utcnow()
    today = current_day(option, now)
    past = [today - timedelta(days=n) for n in range(msg["days"] - 1, 0, -1)]

    statistics = await async_cost_statistics(hass, entry.entry_id)
    tariff = data.tariff
    days = []
    if tariff is not None and statistics:
        monthly = tariff.subscription_monthly
        costs = await async_daily_energy_cost(hass, statistics, option, past)
        shares = dict.fromkeys(costs, 1.0)
        start, end, share = day_bounds(option, now, 0)
        if (energy := await async_energy_cost(hass, statistics, start, end)) is not None:
            costs[today], shares[today] = energy, share
        for day in sorted(costs):
            subscription = subscription_share(monthly, timedelta(days=shares[day]))
            days.append(
                {
                    "date": day.isoformat(),
                    "cost": round(costs[day] + subscription, 2),
                    "colour": data.colours.get(day) if option == OPTION_TEMPO else None,
                    "running": day == today,
                }
            )
    connection.send_result(msg["id"], {"days": days})
