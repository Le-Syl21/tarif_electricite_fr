"""Binary sensor: on during off-peak hours (HP/HC and Tempo)."""

from __future__ import annotations

from datetime import date, time
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import OBJECT_IDS
from .coordinator import TarifConfigEntry, TarifCoordinator
from .entity import device_info
from .periods import next_change, offpeak_ranges


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TarifConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    # Created for every option, including Base where it stays off: a dashboard
    # or an automation written for one contract then works on the others.
    async_add_entities([OffpeakBinarySensor(entry.runtime_data)])


class OffpeakBinarySensor(CoordinatorEntity[TarifCoordinator], BinarySensorEntity):
    """On during off-peak hours; knows when they end or start next.

    It stays independent of price-source health. With configured hours it uses
    the clock; with an external HP/HC entity it follows that entity's state.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "offpeak"

    def __init__(self, coordinator: TarifCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_offpeak"
        self.entity_id = f"binary_sensor.{OBJECT_IDS['offpeak']}"
        self._attr_device_info = device_info(coordinator)

    @property
    def available(self) -> bool:
        return True

    def _ranges_on(self, day: date) -> list[tuple[time, time]]:
        return offpeak_ranges(self.coordinator.option, self.coordinator.offpeak_on(day))

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.offpeak_now()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.coordinator.uses_period_entity:
            return {"next_change": None}
        change = next_change(dt_util.now(), self._ranges_on)
        return {"next_change": change.isoformat() if change else None}
