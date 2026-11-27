"""Sensor platform for GO DAIKIN integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .types import Aircond, UniqueID

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GO DAIKIN sensor entities from a config entry."""
    coordinator: GodaikinDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SensorEntity] = []

    for unique_id in coordinator.data.keys():
        entities.extend(
            [
                GodaikinPowerSensor(coordinator, unique_id),
                GodaikinIndoorTempSensor(coordinator, unique_id),
                GodaikinOutdoorTempSensor(coordinator, unique_id),
                GodaikinEnergySensor(coordinator, unique_id),
                GodaikinMoldProofRemainingSensor(coordinator, unique_id),
            ]
        )
        entities.extend(
            GodaikinDiagnosticSensor(coordinator, unique_id, description)
            for description in DIAGNOSTIC_SENSORS
        )

    async_add_entities(entities)


class GodaikinSensorBase(
    CoordinatorEntity[GodaikinDataUpdateCoordinator], SensorEntity
):
    """Base class for GO DAIKIN sensors."""

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
        sensor_type: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self._sensor_type = sensor_type
        self._attr_unique_id = f"{unique_id}_{sensor_type}"

    @property
    def aircond(self) -> Aircond:
        """Return the air conditioner data."""
        return self.coordinator.data[self._unique_id]

    @property
    def device_info(self):
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self._unique_id)},
        }

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self.coordinator.last_update_success and self.aircond.is_connected


class GodaikinPowerSensor(GodaikinSensorBase):
    """Power consumption sensor for GO DAIKIN air conditioner."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the power sensor."""
        super().__init__(coordinator, unique_id, "power")
        self._attr_name = f"{self.aircond.ACName} Power"

    @property
    def native_value(self) -> float | None:
        """Return the power consumption."""
        return self.aircond.shadowState.Sta_ODPwrCon


class GodaikinIndoorTempSensor(GodaikinSensorBase):
    """Indoor temperature sensor for GO DAIKIN air conditioner."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the indoor temperature sensor."""
        super().__init__(coordinator, unique_id, "indoor_temperature")
        self._attr_name = f"{self.aircond.ACName} Indoor Temperature"

    @property
    def native_value(self) -> float | None:
        """Return the indoor temperature."""
        return self.aircond.shadowState.Sta_IDRoomTemp


class GodaikinOutdoorTempSensor(GodaikinSensorBase):
    """Outdoor temperature sensor for GO DAIKIN air conditioner."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the outdoor temperature sensor."""
        super().__init__(coordinator, unique_id, "outdoor_temperature")
        self._attr_name = f"{self.aircond.ACName} Outdoor Temperature"

    @property
    def native_value(self) -> float | None:
        """Return the outdoor temperature."""
        return self.aircond.shadowState.Sta_ODAirTemp


class GodaikinEnergySensor(GodaikinSensorBase):
    """Energy consumption sensor for GO DAIKIN air conditioner."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the energy sensor."""
        super().__init__(coordinator, unique_id, "energy")
        self._attr_name = f"{self.aircond.ACName} Energy"

    @property
    def native_value(self) -> float | None:
        """Return the energy consumption."""
        return round(self.coordinator.get_energy_usage(self._unique_id), 2)


class GodaikinMoldProofRemainingSensor(GodaikinSensorBase):
    """Mold-proof remaining time sensor for GO DAIKIN air conditioner."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the mold-proof remaining sensor."""
        super().__init__(coordinator, unique_id, "mold_proof_remaining")
        self._attr_name = f"{self.aircond.ACName} Mold-proof remaining"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        if not self.coordinator.last_update_success or not self.aircond.is_connected:
            return False
        if not self.coordinator.mold_proof:
            return False
        return self.coordinator.mold_proof.is_active(self._unique_id)

    @property
    def native_value(self) -> float | None:
        """Return the remaining mold-proof time in minutes."""
        if not self.coordinator.mold_proof:
            return None
        if not self.coordinator.mold_proof.is_active(self._unique_id):
            return None
        remaining_seconds = self.coordinator.mold_proof.get_remaining_time(
            self._unique_id
        )
        return round(remaining_seconds / 60, 1)


@dataclass(frozen=True, kw_only=True)
class GodaikinDiagnosticSensorDescription(SensorEntityDescription):
    """Describes a raw shadowState.Sta_* diagnostic sensor.

    ``key`` is the unique-id suffix and must never change once shipped.
    """

    field: str
    label: str
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    entity_registry_enabled_default: bool = False


_MEASUREMENT = SensorStateClass.MEASUREMENT

DIAGNOSTIC_SENSORS: tuple[GodaikinDiagnosticSensorDescription, ...] = (
    GodaikinDiagnosticSensorDescription(
        key="compressor_frequency",
        field="Sta_ODCpFreq",
        label="Compressor Frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="compressor_run_time",
        field="Sta_CpRT",
        label="Compressor Run Time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="discharge_temperature",
        field="Sta_ODDiscTemp",
        label="Discharge Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="outdoor_coil_temperature",
        field="Sta_ODCoilTemp",
        label="Outdoor Coil Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="indoor_coil_temperature",
        field="Sta_IDCoilTemp",
        label="Indoor Coil Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="expansion_valve_position",
        field="Sta_ODEXVPulse",
        label="Expansion Valve Position",
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="dc_bus_voltage",
        field="Sta_DCBus",
        label="DC Bus Voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="error_code",
        field="Sta_ErrCode",
        label="Error Code",
    ),
    GodaikinDiagnosticSensorDescription(
        key="indoor_fan_speed",
        field="Sta_IDRPM",
        label="Indoor Fan Speed",
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="outdoor_fan_speed",
        field="Sta_ODRPM",
        label="Outdoor Fan Speed",
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="indoor_humidity",
        field="Sta_IDRh",
        label="Indoor Humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=_MEASUREMENT,
    ),
    GodaikinDiagnosticSensorDescription(
        key="outdoor_current_raw",
        field="Sta_ODCurrConsp",
        label="Outdoor Current (raw)",
    ),
    GodaikinDiagnosticSensorDescription(
        key="human_detection_raw",
        field="Sta_HumanDct",
        label="Human Detection (raw)",
    ),
    GodaikinDiagnosticSensorDescription(
        key="cmode_raw",
        field="Sta_Cmode",
        label="Cmode (raw)",
    ),
    GodaikinDiagnosticSensorDescription(
        key="cmode_c_raw",
        field="Sta_Cmode_C",
        label="Cmode C (raw)",
    ),
    GodaikinDiagnosticSensorDescription(
        key="autom_raw",
        field="Sta_AutoM",
        label="AutoM (raw)",
    ),
    GodaikinDiagnosticSensorDescription(
        key="faht_raw",
        field="Sta_Faht",
        label="Faht (raw)",
    ),
    GodaikinDiagnosticSensorDescription(
        key="coil_clean_raw",
        field="Sta_CoilCln",
        label="Coil Clean (raw)",
    ),
)


class GodaikinDiagnosticSensor(GodaikinSensorBase):
    """Raw shadowState.Sta_* diagnostic sensor (disabled by default)."""

    entity_description: GodaikinDiagnosticSensorDescription

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
        description: GodaikinDiagnosticSensorDescription,
    ) -> None:
        """Initialize the diagnostic sensor."""
        super().__init__(coordinator, unique_id, description.key)
        self.entity_description = description
        self._attr_name = f"{self.aircond.ACName} {description.label}"

    @property
    def native_value(self) -> int | None:
        """Return the raw field value."""
        return getattr(self.aircond.shadowState, self.entity_description.field)
