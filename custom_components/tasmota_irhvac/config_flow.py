from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    AVAILABLE_FAN_MODES,
    AVAILABLE_MODES,
    AVAILABLE_SWING_MODES,
    AVAILABLE_TOGGLES,
    CONF_AVAILABILITY_TOPIC,
    CONF_AWAY_TEMP,
    CONF_CELSIUS_MODE,
    CONF_COMMAND_TOPIC,
    CONF_DEFAULT_BEEP,
    CONF_DEFAULT_CLEAN,
    CONF_DEFAULT_ECONO,
    CONF_DEFAULT_FILTER,
    CONF_DEFAULT_LIGHT,
    CONF_DEFAULT_QUIET,
    CONF_DEFAULT_SLEEP,
    CONF_DEFAULT_SWINGH,
    CONF_DEFAULT_SWINGV,
    CONF_DEFAULT_TURBO,
    CONF_FAN_MODES,
    CONF_HUMIDITY_SENSOR,
    CONF_HVAC_MODEL,
    CONF_IGNORE_OFF_TEMP,
    CONF_INITIAL_OPERATION_MODE,
    CONF_KEEP_MODE,
    CONF_MAX_TEMP,
    CONF_MIN_TEMP,
    CONF_MODES,
    CONF_MQTT_DELAY,
    CONF_POWER_SENSOR,
    CONF_PRECISION,
    CONF_PROTOCOL,
    CONF_SPECIAL_MODE,
    CONF_STATE_TOPIC,
    CONF_STATE_TOPIC_2,
    CONF_SWING_MODES,
    CONF_TARGET_TEMP,
    CONF_TEMP_SENSOR,
    CONF_TOGGLE_LIST,
    CONF_VENDOR,
    DEFAULT_AWAY_TEMP,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DEFAULT_MQTT_DELAY,
    DEFAULT_PRECISION,
    DEFAULT_TARGET_TEMP,
    DOMAIN,
    ON_OFF_OPTIONS,
    SPECIAL_MODE_OPTIONS,
)

STEP1_CLEARABLE_STRINGS = (
    CONF_STATE_TOPIC,
    CONF_STATE_TOPIC_2,
    CONF_AVAILABILITY_TOPIC,
    CONF_PROTOCOL,
)
STEP1_CLEARABLE_ENTITIES = (
    CONF_TEMP_SENSOR,
    CONF_HUMIDITY_SENSOR,
    CONF_POWER_SENSOR,
)
STEP2_CLEARABLE_STRINGS = (
    CONF_DEFAULT_SWINGV,
    CONF_DEFAULT_SWINGH,
)
STEP3_CLEARABLE_STRINGS = (
    CONF_SPECIAL_MODE,
)


def _on_off_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=ON_OFF_OPTIONS,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _build_step1_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    schema: dict[Any, Any] = {
        vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, "Some Name Here")): str,
        vol.Required(
            CONF_COMMAND_TOPIC,
            default=defaults.get(CONF_COMMAND_TOPIC, "cmnd/your_tasmota_device/irhvac"),
        ): str,
        vol.Optional(
            CONF_STATE_TOPIC,
            default=defaults.get(CONF_STATE_TOPIC, "tele/your_tasmota_device/RESULT"),
        ): str,
        vol.Optional(
            CONF_STATE_TOPIC_2,
            default=defaults.get(CONF_STATE_TOPIC_2, ""),
        ): str,
        vol.Optional(
            CONF_AVAILABILITY_TOPIC,
            default=defaults.get(CONF_AVAILABILITY_TOPIC, ""),
        ): str,
        vol.Required(
            CONF_VENDOR, default=defaults.get(CONF_VENDOR, "ELECTRA_AC")
        ): str,
        vol.Optional(CONF_PROTOCOL, default=defaults.get(CONF_PROTOCOL, "")): str,
        vol.Optional(
            CONF_HVAC_MODEL, default=defaults.get(CONF_HVAC_MODEL, "-1")
        ): str,
        vol.Optional(
            CONF_CELSIUS_MODE, default=defaults.get(CONF_CELSIUS_MODE, "On")
        ): _on_off_selector(),
        vol.Optional(
            CONF_MQTT_DELAY, default=defaults.get(CONF_MQTT_DELAY, DEFAULT_MQTT_DELAY)
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=60, step=0.1, mode="box")
        ),
    }

    for entity_key, domain in (
        (CONF_TEMP_SENSOR, "sensor"),
        (CONF_HUMIDITY_SENSOR, "sensor"),
        (CONF_POWER_SENSOR, "binary_sensor"),
    ):
        current_val = defaults.get(entity_key)
        opt_marker = (
            vol.Optional(entity_key, description={"suggested_value": current_val})
            if current_val
            else vol.Optional(entity_key)
        )
        schema[opt_marker] = selector.EntitySelector(
            selector.EntitySelectorConfig(domain=domain)
        )

    return vol.Schema(schema)


def _build_step2_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    raw_precision = str(defaults.get(CONF_PRECISION, DEFAULT_PRECISION))
    if raw_precision == "1":
        raw_precision = "1.0"

    return vol.Schema(
        {
            vol.Optional(
                CONF_MIN_TEMP, default=defaults.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=40, step=0.5, mode="box")
            ),
            vol.Optional(
                CONF_MAX_TEMP, default=defaults.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=40, step=0.5, mode="box")
            ),
            vol.Optional(
                CONF_TARGET_TEMP,
                default=defaults.get(CONF_TARGET_TEMP, DEFAULT_TARGET_TEMP),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=40, step=0.5, mode="box")
            ),
            vol.Optional(
                CONF_AWAY_TEMP, default=defaults.get(CONF_AWAY_TEMP, DEFAULT_AWAY_TEMP)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=40, step=0.5, mode="box")
            ),
            vol.Optional(
                CONF_PRECISION,
                default=raw_precision,
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["0.1", "0.5", "1.0"],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_INITIAL_OPERATION_MODE,
                default=defaults.get(CONF_INITIAL_OPERATION_MODE, "off"),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=AVAILABLE_MODES,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_MODES,
                default=defaults.get(
                    CONF_MODES, ["heat", "cool", "dry", "fan_only", "auto", "off"]
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=AVAILABLE_MODES,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_FAN_MODES,
                default=defaults.get(
                    CONF_FAN_MODES, ["min", "medium", "high", "max"]
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=AVAILABLE_FAN_MODES,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_SWING_MODES,
                default=defaults.get(CONF_SWING_MODES, ["off", "vertical"]),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=AVAILABLE_SWING_MODES,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_DEFAULT_SWINGV, default=defaults.get(CONF_DEFAULT_SWINGV, "")
            ): str,
            vol.Optional(
                CONF_DEFAULT_SWINGH, default=defaults.get(CONF_DEFAULT_SWINGH, "")
            ): str,
        }
    )


def _build_step3_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Optional(
                CONF_DEFAULT_QUIET, default=defaults.get(CONF_DEFAULT_QUIET, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_TURBO, default=defaults.get(CONF_DEFAULT_TURBO, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_ECONO, default=defaults.get(CONF_DEFAULT_ECONO, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_LIGHT, default=defaults.get(CONF_DEFAULT_LIGHT, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_FILTER, default=defaults.get(CONF_DEFAULT_FILTER, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_CLEAN, default=defaults.get(CONF_DEFAULT_CLEAN, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_BEEP, default=defaults.get(CONF_DEFAULT_BEEP, "Off")
            ): _on_off_selector(),
            vol.Optional(
                CONF_DEFAULT_SLEEP, default=defaults.get(CONF_DEFAULT_SLEEP, "-1")
            ): str,
            vol.Optional(
                CONF_KEEP_MODE, default=defaults.get(CONF_KEEP_MODE, True)
            ): bool,
            vol.Optional(
                CONF_IGNORE_OFF_TEMP, default=defaults.get(CONF_IGNORE_OFF_TEMP, False)
            ): bool,
            vol.Optional(
                CONF_SPECIAL_MODE, default=defaults.get(CONF_SPECIAL_MODE, "")
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=SPECIAL_MODE_OPTIONS,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_TOGGLE_LIST, default=defaults.get(CONF_TOGGLE_LIST, [])
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=AVAILABLE_TOGGLES,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


class TasmotaIrhvacConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a 3-step config flow for Tasmota IRHVAC."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            if not user_input[CONF_COMMAND_TOPIC].strip():
                errors[CONF_COMMAND_TOPIC] = "invalid_topic"
            elif not user_input[CONF_VENDOR].strip():
                errors[CONF_VENDOR] = "invalid_vendor"
            else:
                unique_id = (
                    f"{user_input[CONF_COMMAND_TOPIC]}_{user_input[CONF_VENDOR]}".lower()
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                self._data.update(user_input)
                return await self.async_step_climate()

        return self.async_show_form(
            step_id="user",
            data_schema=_build_step1_schema(),
            errors=errors,
        )

    async def async_step_climate(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            user_input[CONF_PRECISION] = float(user_input[CONF_PRECISION])
            self._data.update(user_input)
            return await self.async_step_advanced()

        return self.async_show_form(
            step_id="climate",
            data_schema=_build_step2_schema(),
        )

    async def async_step_advanced(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(
                title=self._data[CONF_NAME],
                data=self._data,
            )

        return self.async_show_form(
            step_id="advanced",
            data_schema=_build_step3_schema(),
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> TasmotaIrhvacOptionsFlow:
        return TasmotaIrhvacOptionsFlow()


class TasmotaIrhvacOptionsFlow(config_entries.OptionsFlow):
    """Handle editing all 3 steps from the UI Configure button."""

    def __init__(self) -> None:
        self._updated: dict[str, Any] = {}

    def _current_values(self) -> dict[str, Any]:
        return {**self.config_entry.data, **self.config_entry.options, **self._updated}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            if not user_input.get(CONF_COMMAND_TOPIC, "").strip():
                errors[CONF_COMMAND_TOPIC] = "invalid_topic"
            elif not user_input.get(CONF_VENDOR, "").strip():
                errors[CONF_VENDOR] = "invalid_vendor"
            else:
                for key in STEP1_CLEARABLE_STRINGS:
                    self._updated[key] = user_input.get(key, "")
                for key in STEP1_CLEARABLE_ENTITIES:
                    self._updated[key] = user_input.get(key)
                self._updated.update(user_input)
                return await self.async_step_climate()

        return self.async_show_form(
            step_id="init",
            data_schema=_build_step1_schema(self._current_values()),
            errors=errors,
        )

    async def async_step_climate(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            user_input[CONF_PRECISION] = float(user_input[CONF_PRECISION])
            for key in STEP2_CLEARABLE_STRINGS:
                self._updated[key] = user_input.get(key, "")
            self._updated.update(user_input)
            return await self.async_step_advanced()

        return self.async_show_form(
            step_id="climate",
            data_schema=_build_step2_schema(self._current_values()),
        )

    async def async_step_advanced(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            for key in STEP3_CLEARABLE_STRINGS:
                self._updated[key] = user_input.get(key, "")
            self._updated.update(user_input)

            final_options = self._current_values()
            new_title = final_options.get(CONF_NAME)
            if new_title and new_title != self.config_entry.title:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=new_title
                )

            return self.async_create_entry(title="", data=final_options)

        return self.async_show_form(
            step_id="advanced",
            data_schema=_build_step3_schema(self._current_values()),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Allow reconfiguring from the three-dot menu."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            self._data = {**entry.data, **entry.options, **user_input}
            return await self.async_step_reconfigure_climate()

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_build_step1_schema({**entry.data, **entry.options}),
        )

