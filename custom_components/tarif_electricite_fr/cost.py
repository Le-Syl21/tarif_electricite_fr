"""What electricity cost over the last hour, day, week and month, subscription included.

The energy dashboard already turns the consumption into money with our price
sensor: it keeps a cost statistic for each grid connection priced by
`sensor.prix_kwh_actuel`. The change of that statistic over a sliding window is
the energy part. The recorder computes it from its 5-minute and hourly
statistics, which it keeps long after the state history is purged, so a 30-day
window works whatever `purge_keep_days` is. The subscription is added pro rata
of the window, at the same daily rate the energy dashboard fixed cost uses.
"""

from __future__ import annotations

import logging
from bisect import bisect_right
from datetime import date, datetime, time, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import OPTION_TEMPO, TEMPO_DAY_START_HOUR
from .energy import daily_cost
from .periods import tempo_day

_LOGGER = logging.getLogger(__name__)


async def async_cost_statistics(hass: HomeAssistant, entry_id: str) -> list[str]:
    """Cost statistic ids of the grid connections priced by this entry's sensors."""
    if "energy" not in hass.config.components:
        return []
    from homeassistant.components.energy.data import async_get_manager  # noqa: PLC0415

    manager = await async_get_manager(hass)
    if manager.data is None:
        return []
    ours = {
        entity.entity_id
        for entity in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
    }
    # The cost entities the energy integration created itself, by energy entity.
    generated = hass.data.get("energy", {}).get("cost_sensors", {})
    ids = []
    for source in manager.data["energy_sources"]:
        if source["type"] != "grid":
            continue
        # A grid source is flat since Home Assistant 2026.x; older preferences
        # list the imports in flow_from.
        for flow in [source, *source.get("flow_from", [])]:
            if flow.get("entity_energy_price") not in ours or not flow.get("stat_energy_from"):
                continue
            if stat := flow.get("stat_cost") or generated.get(flow["stat_energy_from"]):
                ids.append(stat)
    return ids


async def async_energy_cost(
    hass: HomeAssistant, statistic_ids: list[str], start: datetime, end: datetime
) -> float | None:
    """Sum of the change of each cost statistic between start and end, or None."""
    if "recorder" not in hass.config.components:
        return None
    from homeassistant.components.recorder import get_instance  # noqa: PLC0415
    from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
        statistic_during_period,
    )

    total = None
    for statistic_id in statistic_ids:
        result = await get_instance(hass).async_add_executor_job(
            statistic_during_period, hass, start, end, statistic_id, {"change"}, None
        )
        if (change := result.get("change")) is not None:
            total = (total or 0.0) + change
    return total


def subscription_share(subscription_monthly: float, window: timedelta) -> float:
    """The part of the subscription that falls in a window, in EUR."""
    return daily_cost(subscription_monthly) * (window / timedelta(days=1))


def current_day(option: str, now: datetime) -> date:
    """The day running at ``now``: from midnight, or from 06:00 with Tempo."""
    local = dt_util.as_local(now)
    return tempo_day(local) if option == OPTION_TEMPO else local.date()


def day_start(option: str, day: date) -> datetime:
    """When a day starts, in UTC.

    In UTC because two datetimes sharing a tzinfo subtract as wall clock times,
    which would make every day 24 hours long.
    """
    hour = TEMPO_DAY_START_HOUR if option == OPTION_TEMPO else 0
    return dt_util.as_utc(datetime.combine(day, time(hour), tzinfo=dt_util.get_default_time_zone()))


def day_bounds(option: str, now: datetime, offset: int) -> tuple[datetime, datetime, float]:
    """Start and end of a calendar day, and the share of the day's subscription it carries.

    ``offset`` 0 is the day running at ``now`` (it ends at ``now``, its
    subscription share is the elapsed part of the day), -1 the day before (a
    whole day). Times are local, so a day is 23 or 25 hours long at a clock
    change and still counts as one day of subscription.
    """
    day = current_day(option, now) + timedelta(days=offset)
    start, next_start = day_start(option, day), day_start(option, day + timedelta(days=1))
    if offset == 0:
        return start, now, (now - start) / (next_start - start)
    return start, next_start, 1.0


async def async_daily_energy_cost(
    hass: HomeAssistant, statistic_ids: list[str], option: str, days: list[date]
) -> dict[date, float]:
    """Energy cost of each of these whole, consecutive days; days without statistics are absent.

    One query on the hourly statistics, which the recorder never purges.
    """
    if "recorder" not in hass.config.components or not statistic_ids or not days:
        return {}
    from homeassistant.components.recorder import get_instance  # noqa: PLC0415
    from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
        statistics_during_period,
    )

    starts = [day_start(option, day) for day in [*days, days[-1] + timedelta(days=1)]]
    result = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        starts[0],
        starts[-1],
        set(statistic_ids),
        "hour",
        None,
        {"change"},
    )
    bounds = [start.timestamp() for start in starts]
    costs: dict[date, float] = {}
    for rows in result.values():
        for row in rows:
            index = bisect_right(bounds, row["start"]) - 1
            if row.get("change") is None or not 0 <= index < len(days):
                continue
            costs[days[index]] = costs.get(days[index], 0.0) + row["change"]
    return costs
