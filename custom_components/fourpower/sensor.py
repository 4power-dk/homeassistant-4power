"""Measured values and diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    MAX_LENGTH_STATE_STATE,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import FourPowerConfigEntry
from .const import MAX_ENERGY_GAP
from .entity import FourPowerEntity, async_add_as_reported


@dataclass(frozen=True, kw_only=True)
class FourPowerSensorDescription(SensorEntityDescription):
    """A number the spa reports."""

    state_key: str
    precision: int | None = None
    # A live figure means nothing once the spa is unreachable; a last known
    # temperature still does.
    live: bool = False


DESCRIPTIONS: tuple[FourPowerSensorDescription, ...] = (
    FourPowerSensorDescription(
        key="water_temperature", state_key="actualTemp",
        translation_key="water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    # The setpoint the Balboa controller is actually running at, read-only —
    # NOT a water temperature. It differs from the climate entity's target when
    # the energy optimizer applies a delta or the pack clamped a command. The
    # temperature device class is only there for the °C unit; no state_class,
    # because a setpoint is not a measurement. Only SpaControl reports it, so a
    # HydroBrain simply gets no entity.
    FourPowerSensorDescription(
        key="balboa_setpoint", state_key="balboaSetpoint",
        translation_key="balboa_setpoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        icon="mdi:thermostat",
        precision=1,
    ),
    FourPowerSensorDescription(
        key="ph", state_key="ph", translation_key="ph",
        device_class=SensorDeviceClass.PH,
        state_class=SensorStateClass.MEASUREMENT,
        precision=2,
    ),
    FourPowerSensorDescription(
        key="orp", state_key="orp", translation_key="orp",
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        state_class=SensorStateClass.MEASUREMENT,
        precision=0,
    ),
    FourPowerSensorDescription(
        key="wifi_rssi", state_key="wifiRssi", translation_key="wifi_rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement="dBm",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
)


def _power(key: str, state_key: str) -> FourPowerSensorDescription:
    return FourPowerSensorDescription(
        key=key, state_key=state_key, translation_key=key,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        precision=0, live=True,
    )


def _energy(key: str, state_key: str) -> FourPowerSensorDescription:
    return FourPowerSensorDescription(
        key=key, state_key=state_key, translation_key=key,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
    )


# What the spa draws now. A HydroBrain measures the whole spa with its own
# meter; a SpaControl has none, so the cloud sends each part's power while it
# runs, calculated from the sizes set in the 4Power app.
POWER: tuple[FourPowerSensorDescription, ...] = (
    _power("power", "powerW"),
    _power("heating_power", "heatingPowerW"),
    _power("circulation_power", "circulationPowerW"),
    _power("jets_power", "jetsPowerW"),
    _power("blower_power", "blowerPowerW"),
)

# The meter's own counter, where there is one.
METERED_ENERGY = _energy("energy", "energyKwh")

# Else kWh added up here from the power, for the Energy dashboard.
COUNTED_ENERGY: tuple[FourPowerSensorDescription, ...] = (
    _energy("energy", "powerW"),
    _energy("heating_energy", "heatingPowerW"),
    _energy("circulation_energy", "circulationPowerW"),
    _energy("jets_energy", "jetsPowerW"),
    _energy("blower_energy", "blowerPowerW"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: FourPowerConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create a sensor for each value the spa actually reports.

    pH and ORP only exist on a spa with an analyzer or a BlueConnect meter, and
    only once it has taken a reading — the BLE meter reads on a slow cadence to
    spare its battery. A spa without them gets no chemistry entities rather
    than entities stuck at unknown.
    """
    coordinator = entry.runtime_data

    def build() -> list[SensorEntity]:
        entities: list[SensorEntity] = []
        for device_id, device in coordinator.data.items():
            if "messages" in device:
                entities.append(FourPowerMessage(coordinator, device_id))
            state = device.get("state") or {}
            has_blower = (device.get("controls") or {}).get("blower")
            plain = (*DESCRIPTIONS, *POWER, METERED_ENERGY)
            counted = COUNTED_ENERGY if state.get("powerSource") == "calculated" else ()
            for cls, descriptions in (
                (FourPowerSensor, plain),
                (FourPowerCountedEnergy, counted),
            ):
                entities.extend(
                    cls(coordinator, device_id, d)
                    for d in descriptions
                    if d.state_key in state
                    and (d.state_key != "blowerPowerW" or has_blower)
                )
        return entities

    async_add_as_reported(entry, async_add_entities, build)


class FourPowerSensor(FourPowerEntity, SensorEntity):
    """A number the spa reports."""

    entity_description: FourPowerSensorDescription

    def __init__(self, coordinator, device_id: str, description) -> None:
        super().__init__(coordinator, device_id, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        # Chemistry and temperature keep their meaning while the spa is
        # unreachable: the last reading is still the last known truth, and an
        # offline spa is exactly when an owner wants to see it. So these stay
        # available as long as the spa is in the payload at all.
        if self.entity_description.live:
            return super().available
        return (
            super(FourPowerEntity, self).available
            and self._device_id in self.coordinator.data
        )

    @property
    def native_value(self) -> float | None:
        value = self._state.get(self.entity_description.state_key)
        if value is None:
            return None
        if self.entity_description.precision is not None:
            return round(float(value), self.entity_description.precision)
        return float(value)


class FourPowerMessage(FourPowerEntity, SensorEntity):
    """What the spa's controller says is wrong, the worst first."""

    _attr_translation_key = "message"
    _attr_icon = "mdi:message-alert-outline"
    # Long texts that repeat what the state says; not worth a place in the history.
    _unrecorded_attributes = frozenset({"text", "messages"})

    def __init__(self, coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "message")

    @property
    def native_value(self) -> str | None:
        if self._messages is None:
            return None
        if not self._messages:
            return "OK"
        return str(self._messages[0]["title"])[:MAX_LENGTH_STATE_STATE]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        first = self._messages[0] if self._messages else {}
        return {
            **{key: first.get(key) for key in ("code", "severity", "text", "since")},
            "messages": self._messages or [],
        }


class FourPowerCountedEnergy(FourPowerEntity, RestoreSensor):
    """kWh added up from a part's calculated power.

    Each poll's power counts until the next poll. A longer silence (Home
    Assistant stopped, the spa or the cloud unreachable) counts nothing: what
    the spa drew then is not known. The total survives a restart.
    """

    entity_description: FourPowerSensorDescription

    def __init__(self, coordinator, device_id: str, description) -> None:
        super().__init__(coordinator, device_id, description.key)
        self.entity_description = description
        self._attr_native_value = 0.0
        self._last: tuple[datetime, float] | None = None

    async def async_added_to_hass(self) -> None:
        """Pick up the stored total and count from the current power."""
        await super().async_added_to_hass()
        stored = await self.async_get_last_sensor_data()
        if stored is not None and stored.native_value is not None:
            self._attr_native_value = float(stored.native_value)
        self._last = self._sample()

    @property
    def available(self) -> bool:
        # The total stays true while the spa is unreachable.
        return (
            super(FourPowerEntity, self).available
            and self._device_id in self.coordinator.data
        )

    def _sample(self) -> tuple[datetime, float] | None:
        watts = self._state.get(self.entity_description.state_key)
        if watts is None or not self._device.get("online"):
            return None
        return dt_util.utcnow(), float(watts)

    @callback
    def _handle_coordinator_update(self) -> None:
        # A failed poll keeps the old data, which is no new sample.
        if self.coordinator.last_update_success:
            sample = self._sample()
            if self._last is not None:
                since, watts = self._last
                elapsed = dt_util.utcnow() - since
                if elapsed <= MAX_ENERGY_GAP:
                    self._attr_native_value += watts * elapsed.total_seconds() / 3_600_000
            self._last = sample
        super()._handle_coordinator_update()
