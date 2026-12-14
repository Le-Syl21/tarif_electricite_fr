"""Config flow: pick the option, subscribed power and HP/HC period source."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_OFFPEAK,
    CONF_OFFPEAK_CHANGE,
    CONF_OFFPEAK_NEW,
    CONF_OFFPEAK_NEW_SUMMER,
    CONF_OFFPEAK_SUMMER,
    CONF_OPTION,
    CONF_PERIOD_ENTITY,
    CONF_PERIOD_SOURCE,
    CONF_POWER,
    DEFAULT_OFFPEAK,
    DOMAIN,
    OPTION_HPHC,
    OPTION_TEMPO,
    OPTIONS,
    PERIOD_SOURCE_ENTITY,
    PERIOD_SOURCE_SCHEDULE,
    PERIOD_SOURCES,
    POWERS,
)
from .periods import parse_offpeak

_TITLES = {"base": "Base", "hphc": "Heures Creuses", "tempo": "Tempo"}
BINARY_ENTITY_DOMAINS = ("binary_sensor", "input_boolean", "switch")


def _offpeak_error(value: str) -> str | None:
    try:
        parse_offpeak(value)
    except ValueError:
        return "invalid_offpeak"
    return None


_OPTIONAL_HOURS = (CONF_OFFPEAK_SUMMER, CONF_OFFPEAK_NEW, CONF_OFFPEAK_NEW_SUMMER)
_OFFPEAK_OPTION_KEYS = frozenset((CONF_OFFPEAK, *_OPTIONAL_HOURS, CONF_OFFPEAK_CHANGE))


def _offpeak_errors(user_input: dict[str, Any]) -> dict[str, str]:
    """Errors of the off-peak fields; only the first one is required.

    A change date and the new hours go together, or both are left empty.
    """
    errors = {}
    if error := _offpeak_error(user_input.get(CONF_OFFPEAK, DEFAULT_OFFPEAK)):
        errors[CONF_OFFPEAK] = error
    filled = {key: user_input.get(key, "").strip() for key in _OPTIONAL_HOURS}
    for key, value in filled.items():
        if value and (error := _offpeak_error(value)):
            errors[key] = error
    change = user_input.get(CONF_OFFPEAK_CHANGE)
    if change and not filled[CONF_OFFPEAK_NEW]:
        errors.setdefault(CONF_OFFPEAK_NEW, "missing_new_offpeak")
    if not change and (filled[CONF_OFFPEAK_NEW] or filled[CONF_OFFPEAK_NEW_SUMMER]):
        errors[CONF_OFFPEAK_CHANGE] = "missing_change_date"
    return errors


def _offpeak_options(
    user_input: dict[str, Any], current: Mapping[str, Any] | None = None
) -> dict[str, str]:
    current = current or {}
    options = {
        CONF_OFFPEAK: user_input.get(
            CONF_OFFPEAK, current.get(CONF_OFFPEAK, DEFAULT_OFFPEAK)
        )
    }
    for key in (*_OPTIONAL_HOURS, CONF_OFFPEAK_CHANGE):
        if key in user_input:
            value = (user_input.get(key) or "").strip()
        else:
            value = current.get(key, "")
        if value:
            options[key] = value
    return options


def _period_errors(
    user_input: dict[str, Any],
    hass: HomeAssistant,
    current: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Validate the selected external binary entity."""
    current = current or {}
    if (
        user_input.get(
            CONF_PERIOD_SOURCE,
            current.get(CONF_PERIOD_SOURCE, PERIOD_SOURCE_SCHEDULE),
        )
        != PERIOD_SOURCE_ENTITY
    ):
        return {}
    errors = {}
    entity_id = user_input.get(CONF_PERIOD_ENTITY, current.get(CONF_PERIOD_ENTITY))
    if not entity_id:
        errors[CONF_PERIOD_ENTITY] = "required_period_entity"
    elif (
        not isinstance(entity_id, str)
        or entity_id.split(".", 1)[0] not in BINARY_ENTITY_DOMAINS
    ):
        errors[CONF_PERIOD_ENTITY] = "invalid_period_entity"
    elif (
        entity := er.async_get(hass).async_get(entity_id)
    ) is not None and entity.platform == DOMAIN:
        errors[CONF_PERIOD_ENTITY] = "invalid_period_entity"
    return errors


def _period_options(
    user_input: dict[str, Any],
    current: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Save an external entity only when selected; schedules remain the default."""
    current = current or {}
    source = user_input.get(
        CONF_PERIOD_SOURCE, current.get(CONF_PERIOD_SOURCE, PERIOD_SOURCE_SCHEDULE)
    )
    if source != PERIOD_SOURCE_ENTITY:
        # Distinguish an omitted selector (retain the last entity) from an
        # explicitly cleared selector (forget it).
        if CONF_PERIOD_ENTITY in user_input:
            entity_id = user_input[CONF_PERIOD_ENTITY]
            if entity_id:
                return {
                    CONF_PERIOD_SOURCE: PERIOD_SOURCE_SCHEDULE,
                    CONF_PERIOD_ENTITY: entity_id,
                }
            return {CONF_PERIOD_SOURCE: PERIOD_SOURCE_SCHEDULE}
        # Remember the last selected entity while schedules are active, so a
        # switch back does not require selecting it again.
        if entity_id := current.get(CONF_PERIOD_ENTITY):
            return {
                CONF_PERIOD_SOURCE: PERIOD_SOURCE_SCHEDULE,
                CONF_PERIOD_ENTITY: entity_id,
            }
        return {}
    entity_id = user_input.get(CONF_PERIOD_ENTITY, current.get(CONF_PERIOD_ENTITY))
    if not entity_id:
        return {CONF_PERIOD_SOURCE: PERIOD_SOURCE_ENTITY}
    return {
        CONF_PERIOD_SOURCE: PERIOD_SOURCE_ENTITY,
        CONF_PERIOD_ENTITY: entity_id,
    }


def _offpeak_schema(current: Mapping[str, Any]) -> dict[Any, Any]:
    # The optional ones are suggested values, not defaults, so that the fields
    # can be emptied again.
    def optional(key: str) -> vol.Optional:
        return vol.Optional(key, description={"suggested_value": current.get(key)})

    return {
        vol.Required(
            CONF_OFFPEAK, default=current.get(CONF_OFFPEAK, DEFAULT_OFFPEAK)
        ): TextSelector(),
        optional(CONF_OFFPEAK_SUMMER): TextSelector(),
        optional(CONF_OFFPEAK_CHANGE): DateSelector(),
        optional(CONF_OFFPEAK_NEW): TextSelector(),
        optional(CONF_OFFPEAK_NEW_SUMMER): TextSelector(),
    }


def _period_source_schema(current: Mapping[str, Any]) -> dict[Any, Any]:
    return {
        vol.Required(
            CONF_PERIOD_SOURCE,
            default=current.get(CONF_PERIOD_SOURCE, PERIOD_SOURCE_SCHEDULE),
        ): SelectSelector(
            SelectSelectorConfig(
                options=list(PERIOD_SOURCES),
                translation_key=CONF_PERIOD_SOURCE,
                mode=SelectSelectorMode.LIST,
            )
        )
    }


def _entity_schema(current: Mapping[str, Any]) -> dict[Any, Any]:
    return {
        vol.Optional(
            CONF_PERIOD_ENTITY,
            description={"suggested_value": current.get(CONF_PERIOD_ENTITY)},
        ): EntitySelector(EntitySelectorConfig(domain=list(BINARY_ENTITY_DOMAINS))),
    }


class TarifConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._option: str | None = None
        self._power: int | None = None

    async def async_step_import(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        """Create an entry from YAML configuration."""
        option = user_input.get(CONF_OPTION)
        try:
            power = int(user_input[CONF_POWER])
        except (KeyError, TypeError, ValueError):
            return self.async_abort(reason="invalid_import")

        if option not in OPTIONS or power not in POWERS[option]:
            return self.async_abort(reason="invalid_import")

        self._option = option
        self._power = power
        options: dict[str, str] = {}
        if option in (OPTION_HPHC, OPTION_TEMPO):
            source = user_input.get(CONF_PERIOD_SOURCE, PERIOD_SOURCE_SCHEDULE)
            if source not in PERIOD_SOURCES:
                return self.async_abort(reason="invalid_import")
            if source == PERIOD_SOURCE_SCHEDULE:
                if option == OPTION_HPHC:
                    if _offpeak_errors(user_input):
                        return self.async_abort(reason="invalid_import")
                    options = _offpeak_options(user_input)
            else:
                if _period_errors(user_input, self.hass):
                    return self.async_abort(reason="invalid_import")
                options |= _period_options(user_input)
        return await self._async_create_entry(options)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._option = user_input[CONF_OPTION]
            return await self.async_step_power()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_OPTION): SelectSelector(
                        SelectSelectorConfig(
                            options=list(OPTIONS),
                            translation_key=CONF_OPTION,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    async def async_step_power(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._option is not None
        if user_input is not None:
            self._power = int(user_input[CONF_POWER])
            if self._option not in (OPTION_HPHC, OPTION_TEMPO):
                return await self._async_create_entry({})
            if user_input[CONF_PERIOD_SOURCE] == PERIOD_SOURCE_ENTITY:
                return await self.async_step_entity()
            return await self.async_step_schedule()

        schema: dict[Any, Any] = {
            vol.Required(
                CONF_POWER, default="6" if self._option != "tempo" else "9"
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[str(p) for p in POWERS[self._option]],
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
        if self._option in (OPTION_HPHC, OPTION_TEMPO):
            schema |= _period_source_schema({})
        return self.async_show_form(step_id="power", data_schema=vol.Schema(schema))

    async def async_step_entity(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select the external entity that reports the current HP/HC period."""
        errors: dict[str, str] = {}
        if user_input is not None:
            period_input = {
                CONF_PERIOD_SOURCE: PERIOD_SOURCE_ENTITY,
                **user_input,
            }
            errors = _period_errors(period_input, self.hass)
            if not errors:
                return await self._async_create_entry(_period_options(period_input))
        return self.async_show_form(
            step_id="entity",
            data_schema=vol.Schema(_entity_schema({})),
            errors=errors,
        )

    async def async_step_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure the off-peak timetable, or confirm Tempo's fixed timetable."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._option == OPTION_HPHC:
                errors = _offpeak_errors(user_input)
            if not errors:
                options = (
                    _offpeak_options(user_input) if self._option == OPTION_HPHC else {}
                )
                options |= _period_options({CONF_PERIOD_SOURCE: PERIOD_SOURCE_SCHEDULE})
                return await self._async_create_entry(options)

        schema = _offpeak_schema({}) if self._option == OPTION_HPHC else {}
        return self.async_show_form(
            step_id="schedule", data_schema=vol.Schema(schema), errors=errors
        )

    async def _async_create_entry(self, options: dict[str, str]) -> ConfigFlowResult:
        assert self._option is not None and self._power is not None
        await self.async_set_unique_id(f"{self._option}_{self._power}")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"Tarif Bleu {_TITLES[self._option]} {self._power} kVA",
            data={CONF_OPTION: self._option, CONF_POWER: self._power},
            options=options,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TarifOptionsFlow()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        option = config_entry.data[CONF_OPTION]
        # Tempo's fixed timetable has no editable settings; entity mode does.
        return option == OPTION_HPHC or (
            option == OPTION_TEMPO
            and config_entry.options.get(CONF_PERIOD_SOURCE) == PERIOD_SOURCE_ENTITY
        )

    @classmethod
    @callback
    def async_supports_reconfigure(cls, config_entry: ConfigEntry) -> bool:
        """Expose source changes in the config-entry overflow menu."""
        return config_entry.data[CONF_OPTION] in (OPTION_HPHC, OPTION_TEMPO)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose which period source to configure from the overflow menu."""
        entry = self._get_reconfigure_entry()
        if entry.data[CONF_OPTION] not in (OPTION_HPHC, OPTION_TEMPO):
            return self.async_abort(reason="reconfigure_not_supported")
        if user_input is not None:
            if user_input[CONF_PERIOD_SOURCE] == PERIOD_SOURCE_ENTITY:
                return await self.async_step_reconfigure_entity()
            return await self.async_step_reconfigure_schedule()

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(_period_source_schema(entry.options)),
        )

    async def async_step_reconfigure_entity(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select and save the external entity from the reconfigure flow."""
        entry = self._get_reconfigure_entry()
        current = entry.options
        errors: dict[str, str] = {}
        if user_input is not None:
            period_input = {
                CONF_PERIOD_SOURCE: PERIOD_SOURCE_ENTITY,
                **user_input,
            }
            errors = _period_errors(period_input, self.hass, current)
            if not errors:
                options = dict(current)
                options.update(_period_options(period_input, current))
                # The config-entry update listener reloads the integration.
                self.hass.config_entries.async_update_entry(entry, options=options)
                return self.async_abort(reason="reconfigure_successful")

        return self.async_show_form(
            step_id="reconfigure_entity",
            data_schema=vol.Schema(_entity_schema(user_input or current)),
            errors=errors,
        )

    async def async_step_reconfigure_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure and save the timetable from the reconfigure flow."""
        entry = self._get_reconfigure_entry()
        current = entry.options
        errors: dict[str, str] = {}
        if user_input is not None:
            if entry.data[CONF_OPTION] == OPTION_TEMPO:
                options = dict(current)
            else:
                errors = _offpeak_errors(user_input)
                options = {
                    key: value
                    for key, value in current.items()
                    if key not in _OFFPEAK_OPTION_KEYS
                }
                options.update(_offpeak_options(user_input, current))
                # Reconfigure applies option updates as a merge; blank out
                # optional values explicitly erased on this form.
                options.update(
                    {
                        key: ""
                        for key in _OPTIONAL_HOURS + (CONF_OFFPEAK_CHANGE,)
                        if key in current and key not in options
                    }
                )
            if not errors:
                options[CONF_PERIOD_SOURCE] = PERIOD_SOURCE_SCHEDULE
                # The config-entry update listener reloads the integration.
                self.hass.config_entries.async_update_entry(entry, options=options)
                return self.async_abort(reason="reconfigure_successful")

        schema = (
            _offpeak_schema(user_input or current)
            if entry.data[CONF_OPTION] == OPTION_HPHC
            else {}
        )
        return self.async_show_form(
            step_id="reconfigure_schedule",
            data_schema=vol.Schema(schema),
            errors=errors,
        )


class TarifOptionsFlow(OptionsFlow):
    """Edit settings for the period source already selected."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        current = self.config_entry.options
        if (
            current.get(CONF_PERIOD_SOURCE, PERIOD_SOURCE_SCHEDULE)
            == PERIOD_SOURCE_ENTITY
        ):
            return await self.async_step_entity()
        return await self.async_step_schedule()

    async def async_step_entity(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure only the entity used to determine the current period."""
        current = self.config_entry.options
        errors: dict[str, str] = {}
        if user_input is not None:
            period_input = {
                CONF_PERIOD_SOURCE: PERIOD_SOURCE_ENTITY,
                **user_input,
            }
            errors = _period_errors(period_input, self.hass, current)
            if not errors:
                options = dict(current)
                options.update(_period_options(period_input, current))
                return self.async_create_entry(data=options)

        return self.async_show_form(
            step_id="entity",
            data_schema=vol.Schema(_entity_schema(user_input or current)),
            errors=errors,
        )

    async def async_step_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure only the HP/HC timetable."""
        current = self.config_entry.options
        errors: dict[str, str] = {}
        if user_input is not None:
            if self.config_entry.data[CONF_OPTION] == OPTION_TEMPO:
                return self.async_create_entry(
                    data={**current, CONF_PERIOD_SOURCE: PERIOD_SOURCE_SCHEDULE}
                )
            errors = _offpeak_errors(user_input)
            if not errors:
                options = {
                    key: value
                    for key, value in current.items()
                    if key not in _OFFPEAK_OPTION_KEYS
                }
                options.update(_offpeak_options(user_input, current))
                options[CONF_PERIOD_SOURCE] = PERIOD_SOURCE_SCHEDULE
                return self.async_create_entry(data=options)

        return self.async_show_form(
            step_id="schedule",
            data_schema=vol.Schema(_offpeak_schema(user_input or current)),
            errors=errors,
        )
