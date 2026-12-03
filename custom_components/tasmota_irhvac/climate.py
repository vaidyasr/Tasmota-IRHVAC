from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from homeassistant.components import mqtt
from homeassistant.components.climate import (
    PRESET_AWAY,
    PRESET_NONE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, CONF_NAME, STATE_ON, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.restore_state import RestoreEntity

from .const import (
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
)

_LOGGER = logging.getLogger(__name__)

# Mode translation handling swapped auto/fan variants
MODE_TO_HA = {
    "off": HVACMode.OFF,
    "auto": HVACMode.AUTO,
    "cool": HVACMode.COOL,
    "heat": HVACMode.HEAT,
    "dry": HVACMode.DRY,
    "fan_only": HVACMode.FAN_ONLY,
    "auto_fan_only": HVACMode.FAN_ONLY,
    "fan_only_auto": HVACMode.AUTO,
}

HA_TO_TASMOTA_BASE = {
    HVACMode.OFF: "Off",
    HVACMode.AUTO: "Auto",
    HVACMode.COOL: "Cool",
    HVACMode.HEAT: "Heat",
    HVACMode.DRY: "Dry",
    HVACMode.FAN_ONLY: "Fan",
}

TASMOTA_TO_HA_BASE = {
    "off": HVACMode.OFF,
    "auto": HVACMode.AUTO,
    "cool": HVACMode.COOL,
    "heat": HVACMode.HEAT,
    "dry": HVACMode.DRY,
    "fan": HVACMode.FAN_ONLY,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tasmota IRHVAC climate entity from a config entry."""
    config = {**entry.data, **entry.options}
    async_add_entities([TasmotaIrhvacClimate(entry.entry_id, config)])


class TasmotaIrhvacClimate(ClimateEntity, RestoreEntity):
    """Representation of a Tasmota IRHVAC climate device."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_preset_modes = [PRESET_NONE, PRESET_AWAY]

    def __init__(self, entry_id: str, config: dict[str, Any]) -> None:
        self._entry_id = entry_id
        self._device_name: str = config[CONF_NAME]
        self._command_topic: str = config[CONF_COMMAND_TOPIC]
        self._state_topic: str = config.get(CONF_STATE_TOPIC, "")
        self._state_topic_2: str = config.get(CONF_STATE_TOPIC_2, "")
        self._availability_topic: str = config.get(CONF_AVAILABILITY_TOPIC, "")

        self._temp_sensor: str | None = config.get(CONF_TEMP_SENSOR)
        self._humidity_sensor: str | None = config.get(CONF_HUMIDITY_SENSOR)
        self._power_sensor: str | None = config.get(CONF_POWER_SENSOR)

        self._vendor: str = config[CONF_VENDOR]
        self._protocol: str = config.get(CONF_PROTOCOL, "")
        self._hvac_model: str = str(config.get(CONF_HVAC_MODEL, "-1"))
        self._celsius_mode: str = config.get(CONF_CELSIUS_MODE, "On")
        self._mqtt_delay: float = float(config.get(CONF_MQTT_DELAY, DEFAULT_MQTT_DELAY))

        self._attr_unique_id = f"{entry_id}_climate"
        self._attr_min_temp = float(config.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
        self._attr_max_temp = float(config.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
        self._default_target_temp = float(
            config.get(CONF_TARGET_TEMP, DEFAULT_TARGET_TEMP)
        )
        self._away_temp = float(config.get(CONF_AWAY_TEMP, DEFAULT_AWAY_TEMP))
        self._attr_target_temperature = self._default_target_temp
        self._saved_target_temp = self._default_target_temp
        self._attr_target_temperature_step = float(
            config.get(CONF_PRECISION, DEFAULT_PRECISION)
        )

        # Modes & swap flags
        raw_modes: list[str] = config.get(
            CONF_MODES, ["heat", "cool", "dry", "fan_only", "auto", "off"]
        )
        self._swap_auto_fan = (
            "auto_fan_only" in raw_modes or "fan_only_auto" in raw_modes
        )
        self._attr_hvac_modes = list(
            dict.fromkeys(MODE_TO_HA[m] for m in raw_modes if m in MODE_TO_HA)
        )

        initial_mode_raw = config.get(CONF_INITIAL_OPERATION_MODE, "off")
        self._attr_hvac_mode = MODE_TO_HA.get(initial_mode_raw, HVACMode.OFF)
        self._last_active_mode = next(
            (m for m in self._attr_hvac_modes if m != HVACMode.OFF), HVACMode.COOL
        )

        # Fan speeds & swap flags
        raw_fans: list[str] = config.get(CONF_FAN_MODES, ["min", "medium", "high", "max"])
        self._fan_alias_map: dict[str, str] = {}
        normalized_fans: list[str] = []
        for f in raw_fans:
            if f == "auto_max":
                normalized_fans.append("max")
                self._fan_alias_map["max"] = "Auto"
            elif f == "max_high":
                normalized_fans.append("high")
                self._fan_alias_map["high"] = "Max"
            else:
                normalized_fans.append(f)
                self._fan_alias_map[f] = f.capitalize()
        self._attr_fan_modes = list(dict.fromkeys(normalized_fans))

        # Swing modes & defaults
        self._attr_swing_modes = config.get(CONF_SWING_MODES, ["off", "vertical"])
        self._default_swingv: str = config.get(CONF_DEFAULT_SWINGV, "")
        self._default_swingh: str = config.get(CONF_DEFAULT_SWINGH, "")

        # Default feature flags
        self._quiet_mode: str = config.get(CONF_DEFAULT_QUIET, "Off")
        self._turbo_mode: str = config.get(CONF_DEFAULT_TURBO, "Off")
        self._econo_mode: str = config.get(CONF_DEFAULT_ECONO, "Off")
        self._light_mode: str = config.get(CONF_DEFAULT_LIGHT, "Off")
        self._filter_mode: str = config.get(CONF_DEFAULT_FILTER, "Off")
        self._clean_mode: str = config.get(CONF_DEFAULT_CLEAN, "Off")
        self._beep_mode: str = config.get(CONF_DEFAULT_BEEP, "Off")
        self._sleep_mode: str = str(config.get(CONF_DEFAULT_SLEEP, "-1"))

        self._keep_mode: bool = config.get(CONF_KEEP_MODE, True)
        self._ignore_off_temp: bool = config.get(CONF_IGNORE_OFF_TEMP, False)
        self._special_mode: str = config.get(CONF_SPECIAL_MODE, "")
        self._toggle_list: set[str] = set(config.get(CONF_TOGGLE_LIST, []))

        self._attr_fan_mode = (
            self._attr_fan_modes[0] if self._attr_fan_modes else "auto"
        )
        self._attr_swing_mode = (
            self._attr_swing_modes[0] if self._attr_swing_modes else "off"
        )
        self._attr_preset_mode = PRESET_NONE
        self._attr_available = True

        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.PRESET_MODE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )
        if self._attr_fan_modes:
            features |= ClimateEntityFeature.FAN_MODE
        if self._attr_swing_modes:
            features |= ClimateEntityFeature.SWING_MODE
        self._attr_supported_features = features

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=self._device_name,
            manufacturer=self._vendor,
            model=f"Tasmota IRHVAC ({self._hvac_model})",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        if (last_state := await self.async_get_last_state()) is not None:
            if last_state.state in [m.value for m in self._attr_hvac_modes]:
                self._attr_hvac_mode = HVACMode(last_state.state)
            if (temp := last_state.attributes.get(ATTR_TEMPERATURE)) is not None:
                self._attr_target_temperature = float(temp)
                self._saved_target_temp = self._attr_target_temperature
            if (fan := last_state.attributes.get("fan_mode")) in (
                self._attr_fan_modes or []
            ):
                self._attr_fan_mode = fan
            if (swing := last_state.attributes.get("swing_mode")) in (
                self._attr_swing_modes or []
            ):
                self._attr_swing_mode = swing
            if (preset := last_state.attributes.get("preset_mode")) in self._attr_preset_modes:
                self._attr_preset_mode = preset

        for topic in {self._state_topic, self._state_topic_2}:
            if topic:
                self.async_on_remove(
                    await mqtt.async_subscribe(
                        self.hass, topic, self._mqtt_message_received
                    )
                )

        if self._availability_topic:
            self.async_on_remove(
                await mqtt.async_subscribe(
                    self.hass, self._availability_topic, self._availability_received
                )
            )

        watched_entities = [
            e
            for e in (self._temp_sensor, self._humidity_sensor, self._power_sensor)
            if e
        ]
        if watched_entities:
            self._update_from_sensors()
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, watched_entities, self._sensor_state_changed
                )
            )

    @callback
    def _availability_received(self, msg: mqtt.ReceiveMessage) -> None:
        payload = msg.payload.strip().lower()
        self._attr_available = payload == "online"
        self.async_write_ha_state()

    @callback
    def _sensor_state_changed(self, event: Any) -> None:
        self._update_from_sensors()
        self.async_write_ha_state()

    def _update_from_sensors(self) -> None:
        if self._temp_sensor:
            state = self.hass.states.get(self._temp_sensor)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    self._attr_current_temperature = float(state.state)
                except ValueError:
                    pass

        if self._humidity_sensor:
            state = self.hass.states.get(self._humidity_sensor)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    self._attr_current_humidity = float(state.state)
                except ValueError:
                    pass

        if self._power_sensor:
            state = self.hass.states.get(self._power_sensor)
            if state and state.state not in ("unknown", "unavailable"):
                if state.state == STATE_ON and self._attr_hvac_mode == HVACMode.OFF:
                    self._attr_hvac_mode = self._last_active_mode
                elif state.state != STATE_ON and self._attr_hvac_mode != HVACMode.OFF:
                    self._attr_hvac_mode = HVACMode.OFF

    def _tasmota_mode_to_ha(self, mode_raw: str) -> HVACMode | None:
        mode_lower = mode_raw.lower()
        if self._swap_auto_fan:
            if mode_lower == "auto":
                return HVACMode.FAN_ONLY
            if mode_lower == "fan":
                return HVACMode.AUTO
        return TASMOTA_TO_HA_BASE.get(mode_lower)

    def _ha_mode_to_tasmota(self, mode: HVACMode) -> str:
        if self._swap_auto_fan:
            if mode == HVACMode.AUTO:
                return "Fan"
            if mode == HVACMode.FAN_ONLY:
                return "Auto"
        return HA_TO_TASMOTA_BASE.get(mode, "Cool")

    @callback
    def _mqtt_message_received(self, msg: mqtt.ReceiveMessage) -> None:
        """Sync state from tele/RESULT or stat/RESULT."""
        try:
            data = json.loads(msg.payload)
        except ValueError:
            return

        ir_hvac = data.get("IrReceived", {}).get("IRHVAC") or data.get("IRHVAC")
        if not ir_hvac:
            return

        if ir_hvac.get("Vendor", "").lower() != self._vendor.lower():
            return

        power = str(ir_hvac.get("Power", "")).lower()
        mode_raw = str(ir_hvac.get("Mode", ""))
        is_off = power == "off"

        if is_off:
            self._attr_hvac_mode = HVACMode.OFF
        else:
            mapped_mode = self._tasmota_mode_to_ha(mode_raw)
            if mapped_mode and mapped_mode in self._attr_hvac_modes:
                self._attr_hvac_mode = mapped_mode
                if mapped_mode != HVACMode.OFF:
                    self._last_active_mode = mapped_mode

        if "Temp" in ir_hvac and not (is_off and self._ignore_off_temp):
            try:
                self._attr_target_temperature = float(ir_hvac["Temp"])
            except (ValueError, TypeError):
                pass

        if "FanSpeed" in ir_hvac and self._attr_fan_modes:
            fan_raw = str(ir_hvac["FanSpeed"]).lower()
            for ha_fan, tasmota_fan in self._fan_alias_map.items():
                if tasmota_fan.lower() == fan_raw or ha_fan == fan_raw:
                    self._attr_fan_mode = ha_fan
                    break

        self.async_write_ha_state()

    def _resolve_toggle(self, prop_name: str, value: str) -> str:
        if prop_name in self._toggle_list and value == "On":
            return "Off"
        return value

    async def _send_ir_command(self, changed_prop: str | None = None) -> None:
        if self._mqtt_delay > 0:
            await asyncio.sleep(self._mqtt_delay)

        is_off = self._attr_hvac_mode == HVACMode.OFF
        power = "Off" if is_off else "On"

        if is_off and self._special_mode:
            target_mode_obj = MODE_TO_HA.get(self._special_mode, self._last_active_mode)
        elif is_off and self._keep_mode:
            target_mode_obj = self._last_active_mode
        else:
            target_mode_obj = self._attr_hvac_mode

        if self._attr_swing_mode in ("vertical", "both"):
            swing_v = self._default_swingv or "Auto"
        else:
            swing_v = "Off"

        if self._attr_swing_mode in ("horizontal", "both"):
            swing_h = self._default_swingh or "Auto"
        else:
            swing_h = "Off"

        fan_tasmota = self._fan_alias_map.get(
            self._attr_fan_mode or "auto",
            (self._attr_fan_mode or "Auto").capitalize(),
        )

        payload: dict[str, Any] = {
            "Vendor": self._vendor,
            "Model": self._hvac_model,
            "Power": power,
            "Mode": self._ha_mode_to_tasmota(target_mode_obj),
            "Celsius": self._celsius_mode,
            "Temp": self._attr_target_temperature,
            "FanSpeed": fan_tasmota,
            "SwingV": swing_v
            if changed_prop == "SwingV"
            else self._resolve_toggle("SwingV", swing_v),
            "SwingH": swing_h
            if changed_prop == "SwingH"
            else self._resolve_toggle("SwingH", swing_h),
            "Quiet": self._quiet_mode
            if changed_prop == "Quiet"
            else self._resolve_toggle("Quiet", self._quiet_mode),
            "Turbo": self._turbo_mode
            if changed_prop == "Turbo"
            else self._resolve_toggle("Turbo", self._turbo_mode),
            "Econo": self._econo_mode
            if changed_prop == "Econo"
            else self._resolve_toggle("Econo", self._econo_mode),
            "Light": self._light_mode
            if changed_prop == "Light"
            else self._resolve_toggle("Light", self._light_mode),
            "Filter": self._filter_mode
            if changed_prop == "Filter"
            else self._resolve_toggle("Filter", self._filter_mode),
            "Clean": self._clean_mode
            if changed_prop == "Clean"
            else self._resolve_toggle("Clean", self._clean_mode),
            "Beep": self._beep_mode
            if changed_prop == "Beep"
            else self._resolve_toggle("Beep", self._beep_mode),
            "Sleep": self._sleep_mode,
        }
        if self._protocol:
            payload["Protocol"] = self._protocol

        await mqtt.async_publish(self.hass, self._command_topic, json.dumps(payload))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        self._attr_hvac_mode = hvac_mode
        if hvac_mode != HVACMode.OFF:
            self._last_active_mode = hvac_mode
        await self._send_ir_command()
        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            self._attr_target_temperature = float(temp)
            if self._attr_preset_mode == PRESET_NONE:
                self._saved_target_temp = self._attr_target_temperature
            await self._send_ir_command()
            self.async_write_ha_state()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        self._attr_fan_mode = fan_mode
        await self._send_ir_command()
        self.async_write_ha_state()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        self._attr_swing_mode = swing_mode
        await self._send_ir_command(changed_prop="SwingV")
        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode == PRESET_AWAY:
            if self._attr_preset_mode != PRESET_AWAY:
                self._saved_target_temp = (
                    self._attr_target_temperature or self._default_target_temp
                )
            self._attr_preset_mode = PRESET_AWAY
            self._attr_target_temperature = self._away_temp
        else:
            self._attr_preset_mode = PRESET_NONE
            self._attr_target_temperature = self._saved_target_temp
        await self._send_ir_command()
        self.async_write_ha_state()

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(self._last_active_mode)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
