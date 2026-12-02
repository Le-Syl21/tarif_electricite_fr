"""Config flow: pick the option, the subscribed power and, for HP/HC, the off-peak hours
(with, optionally, different ones in summer)."""

from __future__ import annotations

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
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_OFFPEAK,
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


def _offpeak_errors(user_input: dict[str, Any]) -> dict[str, str]:
    """Errors of the off-peak fields; the summer one may be left empty."""
    errors = {}
    if error := _offpeak_error(user_input.get(CONF_OFFPEAK, DEFAULT_OFFPEAK)):
        errors[CONF_OFFPEAK] = error
    summer = user_input.get(CONF_OFFPEAK_SUMMER, "").strip()
    if summer and (error := _offpeak_error(summer)):
        errors[CONF_OFFPEAK_SUMMER] = error
    return errors


def _offpeak_options(user_input: dict[str, Any]) -> dict[str, str]:
    options = {CONF_OFFPEAK: user_input.get(CONF_OFFPEAK, DEFAULT_OFFPEAK)}
    if summer := user_input.get(CONF_OFFPEAK_SUMMER, "").strip():
        options[CONF_OFFPEAK_SUMMER] = summer
    return options


def _offpeak_schema(offpeak: str, summer: str | None) -> dict[Any, Any]:
    # The summer hours are a suggested value, not a default, so that the
    # field can be emptied again.
    return {
        vol.Required(CONF_OFFPEAK, default=offpeak): TextSelector(),
        vol.Optional(CONF_OFFPEAK_SUMMER, description={"suggested_value": summer}): TextSelector(),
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
            schema |= _offpeak_schema(DEFAULT_OFFPEAK, None)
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
        options = self.config_entry.options
        schema = _offpeak_schema(
            options.get(CONF_OFFPEAK, DEFAULT_OFFPEAK), options.get(CONF_OFFPEAK_SUMMER)
        )
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema), errors=errors)
