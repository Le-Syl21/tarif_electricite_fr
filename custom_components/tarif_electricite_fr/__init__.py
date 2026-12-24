"""Tarif électricité FR: EDF "Tarif Bleu" regulated prices and Tempo colours."""

from __future__ import annotations

import logging

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import CONF_ENERGY_FIXED_COST, OBJECT_IDS
from .coordinator import TarifConfigEntry, TarifCoordinator
from .energy import async_remove_fixed_cost
from .frontend_cards import async_setup_frontend, async_unload_frontend
from .history import async_setup_history

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


@callback
def _rename_old_entities(hass: HomeAssistant, entry: TarifConfigEntry) -> None:
    """Move entities created before 1.0 to the fixed entity ids.

    Up to 0.2 the entity id was built from the device name and the label in the
    language of Home Assistant, which gave things like
    sensor.tarif_bleu_tempo_15_kva_prix_jour_rouge_heures_pleines. An id already
    taken by something else is left alone rather than fought over. This runs
    once, from the migration to 1.2, so an id the user changes later is kept.
    """
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        key = entity.unique_id.removeprefix(f"{entry.unique_id}_")
        if (object_id := OBJECT_IDS.get(key)) is None:
            continue
        wanted = f"{entity.domain}.{object_id}"
        if entity.entity_id == wanted or registry.async_get(wanted) is not None:
            continue
        _LOGGER.info("Renaming %s to %s", entity.entity_id, wanted)
        registry.async_update_entity(entity.entity_id, new_entity_id=wanted)


async def async_migrate_entry(hass: HomeAssistant, entry: TarifConfigEntry) -> bool:
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        _rename_old_entities(hass, entry)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TarifConfigEntry) -> bool:
    if CONF_ENERGY_FIXED_COST in entry.options:
        # before the update listener exists, so changing the options does not reload
        await _drop_fixed_cost_option(hass, entry)
    coordinator = TarifCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    coordinator.async_start()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        async_setup_history(hass)
        await async_setup_frontend(hass)
    except BaseException:
        await coordinator.async_shutdown()
        raise
    return True


async def _drop_fixed_cost_option(hass: HomeAssistant, entry: TarifConfigEntry) -> None:
    """Forget the 1.2 fixed cost option, taking back what it wrote when it was on."""
    if entry.options[CONF_ENERGY_FIXED_COST]:
        await async_remove_fixed_cost(hass, entry.entry_id)
    options = {k: v for k, v in entry.options.items() if k != CONF_ENERGY_FIXED_COST}
    hass.config_entries.async_update_entry(entry, options=options)


async def async_unload_entry(hass: HomeAssistant, entry: TarifConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
        others = [
            e
            for e in hass.config_entries.async_loaded_entries(entry.domain)
            if e.entry_id != entry.entry_id
        ]
        if not others:
            await async_unload_frontend(hass)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: TarifConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
