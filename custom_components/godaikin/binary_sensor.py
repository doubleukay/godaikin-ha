"""Binary sensor platform for GO DAIKIN integration."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .types import Aircond, ShadowState, UniqueID

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class GodaikinBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a GO DAIKIN diagnostic binary sensor.

    ``key`` is the unique-id suffix and must never change once shipped.
    """

    label: str
    is_on_fn: Callable[[ShadowState], bool]
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    entity_registry_enabled_default: bool = False


DIAGNOSTIC_BINARY_SENSORS: tuple[GodaikinBinarySensorDescription, ...] = (
    GodaikinBinarySensorDescription(
        key="compressor_running",
        label="Compressor Running",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda state: state.Sta_CpOnOff != 0,
    ),
    GodaikinBinarySensorDescription(
        key="error",
        label="Error",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda state: state.Sta_ErrCode != 0,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GO DAIKIN binary sensor entities from a config entry."""
    coordinator: GodaikinDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        GodaikinDiagnosticBinarySensor(coordinator, unique_id, description)
        for unique_id in coordinator.data.keys()
        for description in DIAGNOSTIC_BINARY_SENSORS
    )


class GodaikinDiagnosticBinarySensor(
    CoordinatorEntity[GodaikinDataUpdateCoordinator], BinarySensorEntity
):
    """Diagnostic binary sensor derived from shadowState (disabled by default)."""

    entity_description: GodaikinBinarySensorDescription

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
        description: GodaikinBinarySensorDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self.entity_description = description
        self._attr_unique_id = f"{unique_id}_{description.key}"
        self._attr_name = f"{self.aircond.ACName} {description.label}"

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

    @property
    def is_on(self) -> bool:
        """Return the binary sensor state."""
        return self.entity_description.is_on_fn(self.aircond.shadowState)
