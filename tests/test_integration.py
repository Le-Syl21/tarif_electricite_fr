"""Config flow and entities in a running Home Assistant, network mocked."""

from datetime import date, datetime, time
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tarif_electricite_fr import async_setup, frontend_cards
from custom_components.tarif_electricite_fr.config_flow import TarifConfigFlow
from custom_components.tarif_electricite_fr.const import (
    CRE_URLS,
    DOMAIN,
    EDF_GRID_URL,
    RTE_TEMPO_URL,
)
from custom_components.tarif_electricite_fr.prices import parse_edf_tables

from .conftest import cre_text, edf_page

PARIS = ZoneInfo("Europe/Paris")


def _edf_grid(_content: bytes):
    page = edf_page()
    return parse_edf_tables(page["text"], page["tables"])


@pytest.fixture
def network(aioclient_mock: AiohttpClientMocker):
    for option, url in CRE_URLS.items():
        aioclient_mock.get(url, text=cre_text(option), headers={"Last-Modified": "x"})
    aioclient_mock.get(EDF_GRID_URL, content=b"%PDF-")
    aioclient_mock.get(
        RTE_TEMPO_URL,
        json={
            "values": {
                "2026-12-01": "RED",
                "2026-12-02": "WHITE",
                "2026-12-02-fallback": "false",
            }
        },
    )
    aioclient_mock.get(
        RTE_TEMPO_URL.replace("tempoLight", "tempo"),
        json={"values": {"2026-11-30": "BLUE", "2026-12-01": "RED"}},
    )
    with patch(
        "custom_components.tarif_electricite_fr.coordinator.parse_edf_pdf", _edf_grid
    ):
        yield aioclient_mock


async def _setup(
    hass: HomeAssistant, data: dict, options: dict | None = None
) -> MockConfigEntry:
    await hass.config.async_set_time_zone("Europe/Paris")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=data,
        options=options or {},
        unique_id=f"{data['option']}_{data['power']}",
        title="test",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_flow_hphc(hass: HomeAssistant, network) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "hphc"}
    )
    assert result["step_id"] == "power"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"power": "9", "period_source": "schedule"}
    )
    assert result["step_id"] == "schedule"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"offpeak_hours": "25:00-06:00"}
    )
    assert result["errors"] == {"offpeak_hours": "invalid_offpeak"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"offpeak_hours": "01:30-07:30, 12:30-14:30"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"option": "hphc", "power": 9}
    assert result["options"] == {"offpeak_hours": "01:30-07:30, 12:30-14:30"}
    assert result["title"] == "Tarif Bleu Heures Creuses 9 kVA"


async def test_yaml_import_creates_base_entry(hass: HomeAssistant, network) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={"option": "base", "power": 6},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Tarif Bleu Base 6 kVA"
    assert result["data"] == {"option": "base", "power": 6}


async def test_yaml_import_keeps_hphc_entity_source(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={
            "option": "hphc",
            "power": 6,
            "period_source": "entity",
            "period_entity": "input_boolean.heures_creuses",
            "offpeak_hours": "unused schedule value",
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        "period_source": "entity",
        "period_entity": "input_boolean.heures_creuses",
    }


async def test_yaml_import_without_period_source_keeps_hphc_schedule(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={
            "option": "hphc",
            "power": 6,
            "offpeak_hours": "01:00-07:00",
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {"offpeak_hours": "01:00-07:00"}


async def test_yaml_import_tempo_entity_source(hass: HomeAssistant, network) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={
            "option": "tempo",
            "power": 9,
            "period_source": "entity",
            "period_entity": "binary_sensor.tempo_offpeak",
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        "period_source": "entity",
        "period_entity": "binary_sensor.tempo_offpeak",
    }


async def test_yaml_import_tempo_schedule_keeps_fixed_hours(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={"option": "tempo", "power": 9},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {}


async def test_yaml_setup_starts_import_flow(hass: HomeAssistant) -> None:
    config = {DOMAIN: {"option": "base", "power": 6}}
    with patch.object(
        hass.config_entries.flow, "async_init", new_callable=AsyncMock
    ) as async_init:
        assert await async_setup(hass, config)
        await hass.async_block_till_done()

    async_init.assert_awaited_once_with(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data=config[DOMAIN],
    )


async def test_flow_hphc_can_follow_boolean_entity(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "hphc"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"power": "9", "period_source": "entity"}
    )
    assert result["step_id"] == "entity"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_entity": "input_boolean.heures_creuses"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        "period_source": "entity",
        "period_entity": "input_boolean.heures_creuses",
    }


async def test_flow_tempo_can_follow_boolean_entity(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "tempo"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"power": "9", "period_source": "entity"}
    )
    assert result["step_id"] == "entity"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_entity": "switch.tempo_heures_creuses"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        "period_source": "entity",
        "period_entity": "switch.tempo_heures_creuses",
    }


async def test_flow_tempo_schedule_uses_fixed_timetable(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "tempo"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"power": "9", "period_source": "schedule"}
    )
    assert result["step_id"] == "schedule"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {}


async def test_flow_boolean_entity_is_required_and_rejects_non_boolean_entity(
    hass: HomeAssistant, network
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "hphc"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"power": "9", "period_source": "entity"},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {},
    )
    assert result["errors"] == {"period_entity": "required_period_entity"}
    # The EntitySelector rejects sensor domains during schema validation,
    # before the flow's custom entity-domain validation runs.
    with pytest.raises(InvalidData):
        await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"period_entity": "sensor.zlinky_ptec"},
        )


async def test_flow_rejects_this_integrations_sensor_as_its_input(
    hass: HomeAssistant, network
) -> None:
    await _setup(hass, {"option": "hphc", "power": 6})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "hphc"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"power": "9", "period_source": "entity"},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_entity": "binary_sensor.heures_creuses"}
    )
    assert result["errors"] == {"period_entity": "invalid_period_entity"}


async def test_flow_duplicate_aborts(hass: HomeAssistant, network) -> None:
    await _setup(hass, {"option": "base", "power": 6})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"option": "base"}
    )
    assert result["step_id"] == "power"
    assert {key.schema for key in result["data_schema"].schema} == {"power"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"power": "6"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_base_18_kva_comes_from_edf(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    await _setup(hass, {"option": "base", "power": 18})
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1985"
    assert hass.states.get("sensor.source_des_prix").state == "edf"
    assert hass.states.get("sensor.abonnement_mensuel").state == "31.14"


async def test_hphc_switches_on_the_minute(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 21, 59, 30, tzinfo=PARIS))
    await _setup(hass, {"option": "hphc", "power": 6}, {"offpeak_hours": "22:00-06:00"})
    assert hass.states.get("sensor.periode_actuelle").state == "hp"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.2142"
    assert hass.states.get("sensor.source_des_prix").state == "cre"
    assert hass.states.get("sensor.abonnement_mensuel").state == "15.86"  # EDF's

    freezer.tick(40)
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "hc"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1589"


async def test_hphc_follows_boolean_entity(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    hass.states.async_set("input_boolean.heures_creuses", "on")
    await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "22:00-06:00",
            "period_source": "entity",
            "period_entity": "input_boolean.heures_creuses",
        },
    )
    assert hass.states.get("sensor.periode_actuelle").state == "hc"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1589"
    offpeak = hass.states.get("binary_sensor.heures_creuses")
    assert offpeak.state == "on"
    assert offpeak.attributes["next_change"] is None

    hass.states.async_set("input_boolean.heures_creuses", "off")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "hp"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.2142"
    assert hass.states.get("binary_sensor.heures_creuses").state == "off"

    hass.states.async_set("input_boolean.heures_creuses", "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "unknown"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "unknown"
    assert hass.states.get("binary_sensor.heures_creuses").state == "unknown"

    hass.states.async_set("input_boolean.heures_creuses", "unknown")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "unknown"
    assert hass.states.get("binary_sensor.heures_creuses").state == "unknown"

    hass.states.async_set("input_boolean.heures_creuses", "valeur_inconnue")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "unknown"
    assert hass.states.get("binary_sensor.heures_creuses").state == "unknown"

    hass.states.async_set("input_boolean.heures_creuses", "on")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "hc"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1589"
    assert hass.states.get("binary_sensor.heures_creuses").state == "on"
    assert (
        hass.states.get("binary_sensor.heures_creuses").attributes["next_change"]
        is None
    )


async def test_hphc_entity_created_after_setup(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "22:00-06:00",
            "period_source": "entity",
            "period_entity": "input_boolean.heures_creuses",
        },
    )
    assert hass.states.get("sensor.periode_actuelle").state == "unknown"
    hass.states.async_set("input_boolean.heures_creuses", "on")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "hc"


async def test_tempo_red_night(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 12, 2, 3, 0, tzinfo=PARIS))
    await _setup(hass, {"option": "tempo", "power": 9})
    # 03:00 on 2 December still belongs to the red Tempo day of 1 December.
    assert hass.states.get("sensor.couleur_du_jour").state == "rouge"
    assert hass.states.get("sensor.couleur_de_demain").state == "blanc"
    assert hass.states.get("sensor.periode_actuelle").state == "rouge_hc"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1615"
    assert hass.states.get("sensor.prix_kwh_rouge_hp").state == "0.7295"


async def test_tempo_follows_boolean_entity_and_keeps_rte_colour(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    # Before 06:00 on 2 December, the Tempo day and its colour are still 1 December.
    freezer.move_to(datetime(2026, 12, 2, 3, 0, tzinfo=PARIS))
    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "on")
    await _setup(
        hass,
        {"option": "tempo", "power": 9},
        {
            "period_source": "entity",
            "period_entity": "binary_sensor.zlinky_heures_creuses",
        },
    )
    assert hass.states.get("sensor.couleur_du_jour").state == "rouge"
    assert hass.states.get("sensor.periode_actuelle").state == "rouge_hc"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1615"
    assert hass.states.get("binary_sensor.heures_creuses").state == "on"
    assert (
        hass.states.get("binary_sensor.heures_creuses").attributes["next_change"]
        is None
    )

    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "off")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "rouge_hp"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.7295"
    assert hass.states.get("binary_sensor.heures_creuses").state == "off"

    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "unknown"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "unknown"
    assert hass.states.get("binary_sensor.heures_creuses").state == "unknown"

    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "on")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.periode_actuelle").state == "rouge_hc"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.1615"
    assert hass.states.get("sensor.couleur_du_jour").state == "rouge"
    assert hass.states.get("binary_sensor.heures_creuses").state == "on"
    assert (
        hass.states.get("binary_sensor.heures_creuses").attributes["next_change"]
        is None
    )


async def test_tempo_offpeak_entity_does_not_depend_on_rte_colour(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 12, 2, 3, 0, tzinfo=PARIS))
    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "on")
    entry = await _setup(
        hass,
        {"option": "tempo", "power": 9},
        {
            "period_source": "entity",
            "period_entity": "binary_sensor.zlinky_heures_creuses",
        },
    )

    coordinator = entry.runtime_data
    coordinator._colours.clear()
    coordinator.data.colours.clear()
    coordinator.async_update_listeners()
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.heures_creuses").state == "on"
    assert hass.states.get("sensor.periode_actuelle").state == "unknown"
    assert hass.states.get("sensor.prix_kwh_actuel").state == "unknown"


async def test_tempo_boolean_listener_is_removed_on_unload(
    hass: HomeAssistant, network
) -> None:
    hass.states.async_set("switch.tempo_heures_creuses", "on")
    entry = await _setup(
        hass,
        {"option": "tempo", "power": 9},
        {"period_source": "entity", "period_entity": "switch.tempo_heures_creuses"},
    )
    coordinator = entry.runtime_data
    with patch.object(coordinator, "async_update_listeners") as update_listeners:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.states.async_set("switch.tempo_heures_creuses", "off")
        await hass.async_block_till_done()
        update_listeners.assert_not_called()


async def test_all_sources_down_keeps_last_prices(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    entry = await _setup(hass, {"option": "base", "power": 6})
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.2001"

    network.clear_requests()
    for url in (*CRE_URLS.values(), EDF_GRID_URL):
        network.get(url, status=503)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.2001"
    assert (
        hass.states.get("sensor.prix_en_vigueur_depuis").attributes["cre_reachable"]
        is False
    )


async def test_red_tomorrow_heat_until_offpeak_ends(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    # 22:30 on a Tempo day: off-peak is on, ends at 06:00, and tomorrow's
    # colour (white in the mock) is already known.
    freezer.move_to(datetime(2026, 12, 1, 22, 30, tzinfo=PARIS))
    await _setup(hass, {"option": "tempo", "power": 9})
    offpeak = hass.states.get("binary_sensor.heures_creuses")
    assert offpeak.state == "on"
    assert offpeak.attributes["next_change"] == "2026-12-02T06:00:00+01:00"
    assert hass.states.get("sensor.couleur_de_demain").state == "blanc"


async def test_offpeak_binary_hphc_and_none_for_base(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 14, 0, tzinfo=PARIS))
    await _setup(
        hass, {"option": "hphc", "power": 6}, {"offpeak_hours": "1h/7h30 & 13h/14h30"}
    )
    offpeak = hass.states.get("binary_sensor.heures_creuses")
    assert offpeak.state == "on"
    assert offpeak.attributes["next_change"] == "2026-09-19T14:30:00+02:00"

    freezer.tick(31 * 60)
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.heures_creuses").state == "off"


async def test_offpeak_binary_always_off_for_base(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    # Base has no off-peak hours, but the sensor exists so the same automation
    # works whatever the contract.
    freezer.move_to(datetime(2026, 9, 19, 2, 0, tzinfo=PARIS))
    await _setup(hass, {"option": "base", "power": 6})
    offpeak = hass.states.get("binary_sensor.heures_creuses")
    assert offpeak.state == "off"
    assert offpeak.attributes["next_change"] is None


async def test_old_entity_ids_are_renamed(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    """An install made before 1.0 keeps its entities, under the new ids."""
    from homeassistant.helpers import entity_registry as er

    freezer.move_to(datetime(2026, 12, 1, 12, tzinfo=PARIS))  # red day in the mock
    await hass.config.async_set_time_zone("Europe/Paris")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"option": "tempo", "power": 9},
        unique_id="tempo_9",
        title="test",
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "tempo_9_price_now",
        suggested_object_id="tarif_bleu_tempo_9_kva_prix_actuel",
        config_entry=entry,
    )
    assert old.entity_id == "sensor.tarif_bleu_tempo_9_kva_prix_actuel"

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get_entity_id("sensor", DOMAIN, "tempo_9_price_now") == (
        "sensor.prix_kwh_actuel"
    )
    assert hass.states.get("sensor.prix_kwh_actuel").state == "0.7295"  # red day, peak


async def test_taken_entity_id_is_left_alone(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    """A name already used by something else is not stolen."""
    from homeassistant.helpers import entity_registry as er

    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    await hass.config.async_set_time_zone("Europe/Paris")
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor", "template", "someone_else", suggested_object_id="prix_kwh_actuel"
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"option": "tempo", "power": 9},
        unique_id="tempo_9",
        title="test",
    )
    entry.add_to_hass(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "tempo_9_price_now",
        suggested_object_id="tarif_bleu_tempo_9_kva_prix_actuel",
        config_entry=entry,
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get_entity_id("sensor", DOMAIN, "tempo_9_price_now") == (
        "sensor.tarif_bleu_tempo_9_kva_prix_actuel"
    )


def _grid(price: str, adjustment: float = 0.0) -> dict:
    return {
        "type": "grid",
        "stat_energy_from": "sensor.meter",
        "stat_energy_to": None,
        "stat_cost": None,
        "entity_energy_price": price,
        "number_energy_price": None,
        "stat_compensation": None,
        "entity_energy_price_export": None,
        "number_energy_price_export": None,
        "cost_adjustment_day": adjustment,
    }


@pytest.fixture
def energy(hass: HomeAssistant):
    """A real energy manager without the recorder the energy integration needs."""
    from homeassistant.components.energy.data import EnergyManager

    manager = EnergyManager(hass)
    manager.data = EnergyManager.default_preferences()
    hass.config.components.add("energy")

    async def get(_hass):
        return manager

    with patch("homeassistant.components.energy.data.async_get_manager", get):
        yield manager


async def test_old_fixed_cost_option_is_cleaned_up(
    hass: HomeAssistant, network, energy, freezer: FrozenDateTimeFactory
) -> None:
    """1.2 wrote cost_adjustment_day, which Home Assistant never read: 1.3 takes it back."""
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    await _setup(hass, {"option": "base", "power": 18})
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    energy.data["energy_sources"] = [
        _grid("sensor.prix_kwh_actuel", 0.7),
        _grid("sensor.someone_elses_price", 0.5),
    ]
    # as left by 1.2; the update listener reloads the entry, which runs the clean-up
    hass.config_entries.async_update_entry(entry, options={"energy_fixed_cost": True})
    await hass.async_block_till_done()
    ours, other = energy.data["energy_sources"]
    assert "cost_adjustment_day" not in ours
    assert other["cost_adjustment_day"] == 0.5
    assert entry.options == {}


async def test_old_fixed_cost_option_off_leaves_the_dashboard_alone(
    hass: HomeAssistant, network, energy, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    energy.data["energy_sources"] = [_grid("sensor.prix_kwh_actuel", 0.7)]
    entry = await _setup(
        hass, {"option": "base", "power": 18}, {"energy_fixed_cost": False}
    )
    assert energy.data["energy_sources"][0]["cost_adjustment_day"] == 0.7
    assert entry.options == {}


async def test_options_flow_can_configure_tempo_entity(
    hass: HomeAssistant, network
) -> None:
    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "on")
    entry = await _setup(
        hass,
        {"option": "tempo", "power": 9},
        {"period_source": "entity"},
    )
    assert entry.supports_options is True
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "entity"
    assert {key.schema for key in result["data_schema"].schema} == {"period_entity"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["errors"] == {"period_entity": "required_period_entity"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"period_entity": "binary_sensor.zlinky_heures_creuses"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        "period_source": "entity",
        "period_entity": "binary_sensor.zlinky_heures_creuses",
    }


async def test_options_flow_unavailable_for_tempo_fixed_schedule(
    hass: HomeAssistant, network
) -> None:
    entry = await _setup(
        hass, {"option": "tempo", "power": 12}, {"period_source": "schedule"}
    )

    assert entry.supports_options is False


async def test_reconfigure_flow_switches_period_source_and_preserves_settings(
    hass: HomeAssistant, network
) -> None:
    hass.states.async_set("input_boolean.heures_creuses", "on")
    entry = await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "22:00-06:00",
            "offpeak_hours_summer": "13:00-15:00",
            "offpeak_change_date": "2027-07-15",
            "offpeak_hours_new": "01:00-07:00",
            "offpeak_hours_new_summer": "02:00-08:00",
            "period_source": "schedule",
        },
    )
    assert TarifConfigFlow.async_supports_reconfigure(entry) is True
    context = {
        "source": config_entries.SOURCE_RECONFIGURE,
        "entry_id": entry.entry_id,
    }

    result = await hass.config_entries.flow.async_init(DOMAIN, context=context)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_source": "entity"}
    )
    assert result["step_id"] == "reconfigure_entity"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["errors"] == {"period_entity": "required_period_entity"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_entity": "binary_sensor.heures_creuses"}
    )
    assert result["errors"] == {"period_entity": "invalid_period_entity"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_entity": "input_boolean.heures_creuses"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.options == {
        "offpeak_hours": "22:00-06:00",
        "offpeak_hours_summer": "13:00-15:00",
        "offpeak_change_date": "2027-07-15",
        "offpeak_hours_new": "01:00-07:00",
        "offpeak_hours_new_summer": "02:00-08:00",
        "period_source": "entity",
        "period_entity": "input_boolean.heures_creuses",
    }

    old_coordinator = entry.runtime_data
    result = await hass.config_entries.flow.async_init(DOMAIN, context=context)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_source": "schedule"}
    )
    assert result["step_id"] == "reconfigure_schedule"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "offpeak_hours": "invalid",
            "offpeak_hours_summer": "",
            "offpeak_change_date": "",
            "offpeak_hours_new": "",
            "offpeak_hours_new_summer": "",
        },
    )
    assert result["errors"] == {"offpeak_hours": "invalid_offpeak"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "offpeak_hours": "01:00-07:00",
            "offpeak_hours_summer": "",
            "offpeak_change_date": "",
            "offpeak_hours_new": "",
            "offpeak_hours_new_summer": "",
        },
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert entry.options == {
        "offpeak_hours": "01:00-07:00",
        "offpeak_hours_summer": "",
        "offpeak_change_date": "",
        "offpeak_hours_new": "",
        "offpeak_hours_new_summer": "",
        "period_source": "schedule",
        "period_entity": "input_boolean.heures_creuses",
    }
    assert entry.runtime_data is not old_coordinator
    assert entry.runtime_data.offpeak_on(date(2027, 8, 1)) == [(time(1), time(7))]


async def test_tempo_can_be_reconfigured_from_fixed_hours_to_entity(
    hass: HomeAssistant, network
) -> None:
    hass.states.async_set("binary_sensor.zlinky_heures_creuses", "on")
    entry = await _setup(
        hass, {"option": "tempo", "power": 9}, {"period_source": "schedule"}
    )
    assert TarifConfigFlow.async_supports_reconfigure(entry) is True
    assert entry.supports_options is False
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_source": "entity"}
    )
    assert result["step_id"] == "reconfigure_entity"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"period_entity": "binary_sensor.zlinky_heures_creuses"},
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert entry.options == {
        "period_source": "entity",
        "period_entity": "binary_sensor.zlinky_heures_creuses",
    }
    assert entry.supports_options is True
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "entity"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"period_entity": "binary_sensor.zlinky_heures_creuses"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"period_source": "schedule"}
    )
    assert result["step_id"] == "reconfigure_schedule"
    assert result["data_schema"].schema == {}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert entry.options == {
        "period_source": "schedule",
        "period_entity": "binary_sensor.zlinky_heures_creuses",
    }
    assert entry.supports_options is False


async def test_base_does_not_support_reconfiguration(
    hass: HomeAssistant, network
) -> None:
    entry = await _setup(hass, {"option": "base", "power": 6})

    assert TarifConfigFlow.async_supports_reconfigure(entry) is False


async def test_options_flow_hphc_checks_offpeak(hass: HomeAssistant, network) -> None:
    entry = await _setup(
        hass, {"option": "hphc", "power": 6}, {"offpeak_hours": "22:00-06:00"}
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    assert {key.schema for key in result["data_schema"].schema} == {
        "offpeak_hours",
        "offpeak_hours_summer",
        "offpeak_change_date",
        "offpeak_hours_new",
        "offpeak_hours_new_summer",
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"offpeak_hours": "nope"}
    )
    assert result["errors"] == {"offpeak_hours": "invalid_offpeak"}


async def test_options_flow_entity_does_not_validate_inactive_hours(
    hass: HomeAssistant, network
) -> None:
    hass.states.async_set("input_boolean.heures_creuses", "on")
    entry = await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "unused schedule value",
            "period_source": "entity",
            "period_entity": "input_boolean.heures_creuses",
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "entity"
    assert {key.schema for key in result["data_schema"].schema} == {"period_entity"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"period_entity": "input_boolean.heures_creuses"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["offpeak_hours"] == "unused schedule value"
    assert entry.options["period_source"] == "entity"


async def test_options_flow_schedule_does_not_validate_inactive_entity(
    hass: HomeAssistant, network
) -> None:
    entry = await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "22:00-06:00",
            "period_source": "schedule",
            "period_entity": "sensor.not_a_period_entity",
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    assert {key.schema for key in result["data_schema"].schema}.isdisjoint(
        {"period_source", "period_entity"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"offpeak_hours": "01:00-07:00"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        "offpeak_hours": "01:00-07:00",
        "period_source": "schedule",
        "period_entity": "sensor.not_a_period_entity",
    }


async def test_options_flow_summer_offpeak(hass: HomeAssistant, network) -> None:
    entry = await _setup(
        hass, {"option": "hphc", "power": 6}, {"offpeak_hours": "22:00-06:00"}
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"offpeak_hours": "22:00-06:00", "offpeak_hours_summer": "le midi"},
    )
    assert result["errors"] == {"offpeak_hours_summer": "invalid_offpeak"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "offpeak_hours": "HC (1H00-7H00;13H00-15H00)",
            "offpeak_hours_summer": " HC (2H00-7H00;11H00-14H00) ",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()  # the entry reloads
    assert entry.options == {
        "offpeak_hours": "HC (1H00-7H00;13H00-15H00)",
        "offpeak_hours_summer": "HC (2H00-7H00;11H00-14H00)",
        "period_source": "schedule",
    }
    # emptied again: the same hours all year
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"offpeak_hours": "22:00-06:00"}
    )
    await hass.async_block_till_done()
    assert entry.options == {
        "offpeak_hours": "22:00-06:00",
        "period_source": "schedule",
    }


async def test_options_flow_can_clear_optional_hours(
    hass: HomeAssistant, network
) -> None:
    entry = await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "22:00-06:00",
            "offpeak_hours_summer": "13:00-15:00",
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"offpeak_hours_summer": ""}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        "offpeak_hours": "22:00-06:00",
        "period_source": "schedule",
    }


async def test_offpeak_binary_follows_the_season(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2027, 7, 15, 12, 0, tzinfo=PARIS))
    await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            "offpeak_hours": "HC (1H00-7H00;13H00-15H00)",
            "offpeak_hours_summer": "HC (2H00-7H00;11H00-14H00)",
        },
    )
    offpeak = hass.states.get("binary_sensor.heures_creuses")
    # noon in July: summer hours (11:00-14:00), off-peak; winter ones would say peak
    assert offpeak.state == "on"
    assert offpeak.attributes["next_change"] == "2027-07-15T14:00:00+02:00"


NEW_HOURS = {
    "offpeak_hours": "22:00-06:00",
    "offpeak_change_date": "2027-07-15",
    "offpeak_hours_new": "HC (1H00-7H00;13H00-15H00)",
    "offpeak_hours_new_summer": "HC (2H00-7H00;11H00-14H00)",
}


async def test_options_flow_new_offpeak(hass: HomeAssistant, network) -> None:
    entry = await _setup(
        hass, {"option": "hphc", "power": 6}, {"offpeak_hours": "22:00-06:00"}
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    for missing, error in (
        ("offpeak_hours_new", {"offpeak_hours_new": "missing_new_offpeak"}),
        ("offpeak_change_date", {"offpeak_change_date": "missing_change_date"}),
    ):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {k: v for k, v in NEW_HOURS.items() if k != missing}
        )
        assert result["errors"] == error
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], NEW_HOURS
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {**NEW_HOURS, "period_source": "schedule"}


async def test_options_flow_opens_saved_source_and_preserves_other_settings(
    hass: HomeAssistant, network
) -> None:
    entry = await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {**NEW_HOURS, "period_source": "schedule"},
    )
    hass.states.async_set("input_boolean.heures_creuses", "on")

    # Changing the saved source makes the gear open its editor directly instead
    # of displaying a source selector.
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "period_source": "entity",
            "period_entity": "input_boolean.heures_creuses",
        },
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "entity"
    assert {key.schema for key in result["data_schema"].schema} == {"period_entity"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"period_entity": "input_boolean.heures_creuses"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        **NEW_HOURS,
        "period_source": "entity",
        "period_entity": "input_boolean.heures_creuses",
    }

    old_coordinator = entry.runtime_data
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "period_source": "schedule"}
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], NEW_HOURS
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        **NEW_HOURS,
        "period_source": "schedule",
        "period_entity": "input_boolean.heures_creuses",
    }
    with patch.object(old_coordinator, "async_update_listeners") as update_listeners:
        hass.states.async_set("input_boolean.heures_creuses", "off")
        await hass.async_block_till_done()
        update_listeners.assert_not_called()

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "period_source": "entity"}
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "entity"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        **NEW_HOURS,
        "period_source": "entity",
        "period_entity": "input_boolean.heures_creuses",
    }


async def test_options_flow_schedule_keeps_entity_and_can_clear_hours(
    hass: HomeAssistant, network
) -> None:
    entry = await _setup(
        hass,
        {"option": "hphc", "power": 6},
        {
            **NEW_HOURS,
            "period_source": "schedule",
            "period_entity": "input_boolean.heures_creuses",
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "schedule"
    assert {key.schema for key in result["data_schema"].schema}.isdisjoint(
        {"period_source", "period_entity"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**NEW_HOURS, "offpeak_hours_new_summer": ""}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {
        **{
            key: value
            for key, value in NEW_HOURS.items()
            if key != "offpeak_hours_new_summer"
        },
        "period_source": "schedule",
        "period_entity": "input_boolean.heures_creuses",
    }


@pytest.mark.parametrize(
    ("now", "state", "change"),
    [
        # the evening before: old hours, cut at midnight (the new ones start at 02:00)
        (datetime(2027, 7, 14, 23, 0, tzinfo=PARIS), "on", "2027-07-15T00:00:00+02:00"),
        (
            datetime(2027, 7, 14, 12, 0, tzinfo=PARIS),
            "off",
            "2027-07-14T22:00:00+02:00",
        ),
        (datetime(2027, 7, 15, 12, 0, tzinfo=PARIS), "on", "2027-07-15T14:00:00+02:00"),
        (datetime(2027, 11, 2, 14, 0, tzinfo=PARIS), "on", "2027-11-02T15:00:00+01:00"),
    ],
)
async def test_offpeak_binary_moves_to_the_new_hours(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory, now, state, change
) -> None:
    freezer.move_to(now)
    await _setup(hass, {"option": "hphc", "power": 6}, NEW_HOURS)
    offpeak = hass.states.get("binary_sensor.heures_creuses")
    assert (offpeak.state, offpeak.attributes["next_change"]) == (state, change)


def _cost_grid(**flow) -> dict:
    return {**_grid("sensor.prix_kwh_actuel"), **flow}


async def test_cost_statistics_of_our_grid_sources(
    hass: HomeAssistant, network, energy, freezer: FrozenDateTimeFactory
) -> None:
    from custom_components.tarif_electricite_fr.cost import async_cost_statistics

    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    hass.data["energy"] = {"cost_sensors": {"sensor.meter": "sensor.meter_cost"}}
    energy.data["energy_sources"] = [
        _cost_grid(),  # cost generated by the energy integration
        _cost_grid(stat_energy_from="sensor.meter2", stat_cost="sensor.own_cost"),
        {**_grid("sensor.someone_elses_price"), "stat_energy_from": "sensor.meter3"},
        # Preferences saved before the flat grid source: imports in flow_from.
        {
            "type": "grid",
            "flow_from": [
                {
                    "stat_energy_from": "sensor.meter4",
                    "stat_cost": "sensor.old_cost",
                    "entity_energy_price": "sensor.prix_kwh_actuel",
                }
            ],
            "flow_to": [],
        },
    ]
    entry = await _setup(hass, {"option": "base", "power": 18})
    assert await async_cost_statistics(hass, entry.entry_id) == [
        "sensor.meter_cost",
        "sensor.own_cost",
        "sensor.old_cost",
    ]


async def test_cost_sensors_add_the_subscription_pro_rata(
    hass: HomeAssistant, network, energy, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    hass.data["energy"] = {"cost_sensors": {"sensor.meter": "sensor.meter_cost"}}
    energy.data["energy_sources"] = [_cost_grid()]
    windows = []

    async def energy_cost(_hass, statistic_ids, start, end):
        assert statistic_ids == ["sensor.meter_cost"]
        windows.append(end - start)
        return 1.5

    with patch(
        "custom_components.tarif_electricite_fr.sensor.async_energy_cost", energy_cost
    ):
        await _setup(hass, {"option": "base", "power": 18})
    day = round(31.14 * 12 / 365, 4)
    for entity_id, days in [
        ("sensor.cout_derniere_heure", 1 / 24),
        ("sensor.cout_24_heures", 1),
        ("sensor.cout_7_jours", 7),
        ("sensor.cout_30_jours", 30),
        ("sensor.cout_du_jour", 0.5),
        ("sensor.cout_de_la_veille", 1),
        ("sensor.cout_de_l_avant_veille", 1),
    ]:
        state = hass.states.get(entity_id)
        assert float(state.state) == round(1.5 + day * days, 2), entity_id
        assert state.attributes["energy_cost"] == 1.5
        assert state.attributes["subscription_share"] == round(day * days, 2)
        assert state.attributes["unit_of_measurement"] == "€"
    assert sorted(w.total_seconds() for w in windows) == [
        3600,
        12 * 3600,
        86400,
        86400,
        86400,
        7 * 86400,
        30 * 86400,
    ]
    assert hass.states.get("sensor.cout_de_la_veille").attributes["until"] == (
        "2026-09-19T00:00+02:00"
    )


async def test_cost_sensors_unknown_without_energy_dashboard(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(datetime(2026, 9, 19, 12, tzinfo=PARIS))
    await _setup(hass, {"option": "base", "power": 18})
    assert hass.states.get("sensor.cout_30_jours").state == "unknown"


async def test_colours_of_last_season(
    hass: HomeAssistant, network, freezer: FrozenDateTimeFactory
) -> None:
    """The graph goes a year back: last season's colours are fetched as well."""
    freezer.move_to(datetime(2026, 12, 2, 12, tzinfo=PARIS))
    asked = []

    async def fetch_season(_session, day):
        asked.append(day)
        return {day: "blanc"}

    with patch(
        "custom_components.tarif_electricite_fr.tempo.fetch_season", fetch_season
    ):
        entry = await _setup(hass, {"option": "tempo", "power": 9})
    assert asked == [date(2026, 12, 2), date(2025, 12, 2)]
    assert entry.runtime_data.data.colours[date(2025, 12, 2)] == "blanc"


async def _daily_costs(client, device_id: str, **extra) -> dict:
    await client.send_json_auto_id(
        {"type": "tarif_electricite_fr/daily_costs", "device_id": device_id, **extra}
    )
    return await client.receive_json()


async def test_daily_costs(
    hass: HomeAssistant,
    network,
    energy,
    hass_ws_client,
    hass_admin_user,
    hass_access_token,
    freezer: FrozenDateTimeFactory,
) -> None:
    from homeassistant.helpers import entity_registry as er

    # 05:00 on 3 December: the Tempo day running is still the 2nd
    freezer.move_to(datetime(2026, 12, 3, 5, tzinfo=PARIS))
    hass.data["energy"] = {"cost_sensors": {"sensor.meter": "sensor.meter_cost"}}
    energy.data["energy_sources"] = [_cost_grid()]
    entry = await _setup(hass, {"option": "tempo", "power": 9})
    # The fixture's token dates from before the clock moved
    refresh_token = next(iter(hass_admin_user.refresh_tokens.values()))
    client = await hass_ws_client(
        hass, hass.auth.async_create_access_token(refresh_token)
    )
    entry.runtime_data.data.colours[date(2026, 12, 1)] = "blanc"
    entry.runtime_data.data.colours[date(2026, 12, 2)] = "rouge"
    device_id = er.async_get(hass).async_get("sensor.prix_kwh_actuel").device_id

    def rows(_hass, start, end, ids, period, units, types):
        assert (ids, period, types) == ({"sensor.meter_cost"}, "hour", {"change"})
        at = lambda d, h: datetime(2026, 12, d, h, tzinfo=PARIS).timestamp()
        return {
            "sensor.meter_cost": [
                {"start": at(1, 6), "change": 1.0},
                {"start": at(1, 23), "change": None},
                {"start": at(2, 5), "change": 2.0},  # still the day of the 1st
            ]
        }

    async def energy_cost(*_args):
        return 4.0

    hass.config.components.add("recorder")
    path = "custom_components.tarif_electricite_fr"
    instance = Mock(async_add_executor_job=AsyncMock(side_effect=lambda f, *a: f(*a)))
    with (
        patch(f"{path}.history.async_energy_cost", energy_cost),
        patch("homeassistant.components.recorder.get_instance", return_value=instance),
        patch(
            "homeassistant.components.recorder.statistics.statistics_during_period",
            side_effect=rows,
        ),
    ):
        answer = await _daily_costs(client, device_id)
    hass.config.components.remove("recorder")
    share = entry.runtime_data.data.tariff.subscription_monthly * 12 / 365
    result = answer["result"]
    assert [(d["date"], d["colour"], d["running"]) for d in result["days"]] == [
        ("2026-12-01", "blanc", False),
        ("2026-12-02", "rouge", True),
    ]
    assert result["days"][0]["cost"] == pytest.approx(3 + share, abs=0.01)
    assert result["days"][1]["cost"] == pytest.approx(4 + share * 23 / 24, abs=0.01)


async def test_daily_costs_errors(hass: HomeAssistant, network, hass_ws_client) -> None:
    await _setup(hass, {"option": "base", "power": 18})
    client = await hass_ws_client(hass)
    answer = await _daily_costs(client, "nope")
    assert answer["error"]["code"] == "not_found"
    answer = await _daily_costs(client, "nope", days=0)
    assert answer["error"]["code"] == "invalid_format"


async def test_card_is_served_and_loaded(
    hass: HomeAssistant, network, hass_client
) -> None:
    """The card JS is served, and without a storage dashboard it is loaded as a module."""
    assert await async_setup_component(hass, "http", {})
    with patch.object(frontend_cards, "add_extra_js_url") as add_js:
        entry = await _setup(hass, {"option": "tempo", "power": 15})
    url = frontend_cards.versioned_url()
    assert url.startswith(f"{frontend_cards.CARD_URL}?v=")
    add_js.assert_called_once_with(hass, url)

    # after the setup: the test client freezes the router
    client = await hass_client()
    response = await client.get(frontend_cards.CARD_URL)
    assert response.status == 200
    assert "tarif-electricite-card" in await response.text()

    with patch.object(frontend_cards, "remove_extra_js_url") as remove_js:
        assert await hass.config_entries.async_unload(entry.entry_id)
    remove_js.assert_called_once_with(hass, url)
