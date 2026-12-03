"""Config flow: pick the option, the subscribed power and, for HP/HC, the off-peak hours
(with, optionally, different ones in summer)."""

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
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    DateSelector,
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
    CONF_POWER,
    DEFAULT_OFFPEAK,
    DOMAIN,
    OPTION_HPHC,
    OPTIONS,
    POWERS,
)
from .periods import parse_offpeak

_TITLES = {"base": "Base", "hphc": "Heures Creuses", "tempo": "Tempo"}


def _offpeak_error(value: str) -> str | None:
    try:
        parse_offpeak(value)
    except ValueError:
        return "invalid_offpeak"
    return None


_OPTIONAL_HOURS = (CONF_OFFPEAK_SUMMER, CONF_OFFPEAK_NEW, CONF_OFFPEAK_NEW_SUMMER)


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


def _offpeak_options(user_input: dict[str, Any]) -> dict[str, str]:
    options = {CONF_OFFPEAK: user_input.get(CONF_OFFPEAK, DEFAULT_OFFPEAK)}
    for key in (*_OPTIONAL_HOURS, CONF_OFFPEAK_CHANGE):
        if value := (user_input.get(key) or "").strip():
            options[key] = value
    return options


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


class TarifConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._option: str | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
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

    async def async_step_power(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._option is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            power = int(user_input[CONF_POWER])
            if self._option == OPTION_HPHC:
                errors = _offpeak_errors(user_input)
            if not errors:
                await self.async_set_unique_id(f"{self._option}_{power}")
                self._abort_if_unique_id_configured()
                options = _offpeak_options(user_input) if self._option == OPTION_HPHC else {}
                return self.async_create_entry(
                    title=f"Tarif Bleu {_TITLES[self._option]} {power} kVA",
                    data={CONF_OPTION: self._option, CONF_POWER: power},
                    options=options,
                )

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
        if self._option == OPTION_HPHC:
            schema |= _offpeak_schema(user_input or {})
        return self.async_show_form(step_id="power", data_schema=vol.Schema(schema), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TarifOptionsFlow()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        # the only settings left are the off-peak hours
        return config_entry.data[CONF_OPTION] == OPTION_HPHC


class TarifOptionsFlow(OptionsFlow):
    """The off-peak hours of an HP/HC contract."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _offpeak_errors(user_input)
            if not errors:
                return self.async_create_entry(data=_offpeak_options(user_input))
        # after an error, what was typed
        schema = _offpeak_schema(user_input or self.config_entry.options)
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema), errors=errors)
