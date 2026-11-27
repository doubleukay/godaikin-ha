"""Tests for the GO DAIKIN binary sensor platform."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.helpers.entity import EntityCategory

from custom_components.godaikin.binary_sensor import (
    DIAGNOSTIC_BINARY_SENSORS,
    GodaikinDiagnosticBinarySensor,
    async_setup_entry,
)
from custom_components.godaikin.const import PLATFORMS
from custom_components.godaikin.types import Aircond, ShadowState

UID = "device-a"
BY_KEY = {d.key: d for d in DIAGNOSTIC_BINARY_SENSORS}


def make_coordinator(connected: bool = True, **state):
    aircond = Aircond(
        ACName="Living",
        ThingName=UID,
        shadowState=ShadowState(
            eventType="connected" if connected else "disconnected", **state
        ),
    )
    coord = MagicMock(name="coordinator")
    coord.data = {UID: aircond}
    coord.last_update_success = True
    return coord


def make(coord, key):
    return GodaikinDiagnosticBinarySensor(coord, UID, BY_KEY[key])


def test_diagnostic_and_disabled_by_default():
    assert set(BY_KEY) == {"compressor_running", "error"}
    coord = make_coordinator()
    for key in BY_KEY:
        ent = make(coord, key)
        assert ent.entity_category is EntityCategory.DIAGNOSTIC
        assert ent.entity_registry_enabled_default is False


def test_compressor_running_both_ways():
    ent = make(make_coordinator(Sta_CpOnOff=1), "compressor_running")
    assert ent.is_on is True
    assert ent.device_class is BinarySensorDeviceClass.RUNNING
    assert ent.name == "Living Compressor Running"
    assert make(make_coordinator(Sta_CpOnOff=0), "compressor_running").is_on is False


def test_error_both_ways():
    ent = make(make_coordinator(Sta_ErrCode=5), "error")
    assert ent.is_on is True
    assert ent.device_class is BinarySensorDeviceClass.PROBLEM
    assert make(make_coordinator(Sta_ErrCode=0), "error").is_on is False


def test_unavailable_when_disconnected():
    assert make(make_coordinator(connected=False), "error").available is False
    assert make(make_coordinator(), "error").available is True


@pytest.mark.asyncio
async def test_setup_unique_ids():
    coord = make_coordinator()
    hass = MagicMock()
    hass.data = {"godaikin": {"e1": coord}}
    added = []
    await async_setup_entry(hass, MagicMock(entry_id="e1"), lambda e: added.extend(e))
    assert sorted(e.unique_id for e in added) == [
        f"{UID}_compressor_running",
        f"{UID}_error",
    ]


def test_platforms_registered():
    assert "binary_sensor" in PLATFORMS
    assert "sensor" in PLATFORMS
