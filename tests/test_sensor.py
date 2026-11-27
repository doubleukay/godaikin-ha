"""Tests for the GO DAIKIN sensor platform (diagnostic sensors)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.helpers.entity import EntityCategory

from custom_components.godaikin.sensor import (
    DIAGNOSTIC_SENSORS,
    GodaikinDiagnosticSensor,
    GodaikinEnergySensor,
    GodaikinIndoorTempSensor,
    GodaikinMoldProofRemainingSensor,
    GodaikinOutdoorTempSensor,
    GodaikinPowerSensor,
    async_setup_entry,
)
from custom_components.godaikin.types import Aircond, ShadowState

UID = "device-a"

RUNNING = dict(
    Sta_ODCpFreq=34,
    Sta_CpRT=600,
    Sta_CpOnOff=1,
    Sta_ODDiscTemp=52,
    Sta_ODCoilTemp=34,
    Sta_IDCoilTemp=13,
    Sta_ODEXVPulse=325,
    Sta_DCBus=320,
    Sta_ErrCode=0,
)

BY_KEY = {d.key: d for d in DIAGNOSTIC_SENSORS}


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


def make_diag(coord, key):
    return GodaikinDiagnosticSensor(coord, UID, BY_KEY[key])


def test_all_diagnostic_and_disabled_by_default():
    assert len(DIAGNOSTIC_SENSORS) == 18
    coord = make_coordinator()
    for desc in DIAGNOSTIC_SENSORS:
        ent = GodaikinDiagnosticSensor(coord, UID, desc)
        assert ent.entity_category is EntityCategory.DIAGNOSTIC, desc.key
        assert ent.entity_registry_enabled_default is False, desc.key


@pytest.mark.parametrize(
    "key,expected",
    [
        ("compressor_frequency", 34),
        ("compressor_run_time", 600),
        ("discharge_temperature", 52),
        ("outdoor_coil_temperature", 34),
        ("indoor_coil_temperature", 13),
        ("expansion_valve_position", 325),
        ("dc_bus_voltage", 320),
        ("error_code", 0),
    ],
)
def test_value_mapping(key, expected):
    ent = make_diag(make_coordinator(**RUNNING), key)
    assert ent.native_value == expected


def test_raw_fields_map_to_their_state():
    coord = make_coordinator(
        Sta_ODCurrConsp=1,
        Sta_HumanDct=2,
        Sta_Cmode=3,
        Sta_Cmode_C=4,
        Sta_AutoM=5,
        Sta_Faht=6,
        Sta_CoilCln=7,
        Sta_IDRPM=800,
        Sta_ODRPM=900,
        Sta_IDRh=55,
    )
    expected = {
        "outdoor_current_raw": 1,
        "human_detection_raw": 2,
        "cmode_raw": 3,
        "cmode_c_raw": 4,
        "autom_raw": 5,
        "faht_raw": 6,
        "coil_clean_raw": 7,
        "indoor_fan_speed": 800,
        "outdoor_fan_speed": 900,
        "indoor_humidity": 55,
    }
    for key, value in expected.items():
        assert make_diag(coord, key).native_value == value, key


def test_classes_units_and_names():
    coord = make_coordinator()
    freq = make_diag(coord, "compressor_frequency")
    assert freq.device_class is SensorDeviceClass.FREQUENCY
    assert freq.native_unit_of_measurement == "Hz"
    assert freq.state_class is SensorStateClass.MEASUREMENT
    assert freq.name == "Living Compressor Frequency"

    err = make_diag(coord, "error_code")
    assert err.device_class is None
    assert err.native_unit_of_measurement is None
    assert err.state_class is None

    rpm = make_diag(coord, "indoor_fan_speed")
    assert rpm.native_unit_of_measurement == "rpm"
    assert rpm.device_class is None

    assert (
        make_diag(coord, "indoor_humidity").device_class is SensorDeviceClass.HUMIDITY
    )
    assert make_diag(coord, "dc_bus_voltage").native_unit_of_measurement == "V"

    for key in (
        "outdoor_current_raw",
        "human_detection_raw",
        "cmode_raw",
        "cmode_c_raw",
        "autom_raw",
        "faht_raw",
        "coil_clean_raw",
    ):
        ent = make_diag(coord, key)
        assert ent.device_class is None
        assert ent.native_unit_of_measurement is None
        assert ent.state_class is None


def test_unavailable_when_disconnected():
    coord = make_coordinator(connected=False, **RUNNING)
    assert make_diag(coord, "compressor_frequency").available is False
    assert make_diag(make_coordinator(**RUNNING), "compressor_frequency").available


@pytest.mark.asyncio
async def test_setup_unique_ids_unique_and_existing_unchanged():
    coord = make_coordinator(**RUNNING)
    hass = MagicMock()
    entry = MagicMock(entry_id="e1")
    hass.data = {"godaikin": {"e1": coord}}
    added = []
    await async_setup_entry(hass, entry, lambda ents: added.extend(ents))

    ids = [e.unique_id for e in added]
    assert len(ids) == len(set(ids))
    expected_suffixes = {
        "power",
        "indoor_temperature",
        "outdoor_temperature",
        "energy",
        "mold_proof_remaining",
        "compressor_frequency",
        "compressor_run_time",
        "discharge_temperature",
        "outdoor_coil_temperature",
        "indoor_coil_temperature",
        "expansion_valve_position",
        "dc_bus_voltage",
        "error_code",
        "indoor_fan_speed",
        "outdoor_fan_speed",
        "indoor_humidity",
        "outdoor_current_raw",
        "human_detection_raw",
        "cmode_raw",
        "cmode_c_raw",
        "autom_raw",
        "faht_raw",
        "coil_clean_raw",
    }
    assert set(ids) == {f"{UID}_{s}" for s in expected_suffixes}
    assert len(added) == 5 + len(DIAGNOSTIC_SENSORS)

    existing = (
        GodaikinPowerSensor,
        GodaikinIndoorTempSensor,
        GodaikinOutdoorTempSensor,
        GodaikinEnergySensor,
        GodaikinMoldProofRemainingSensor,
    )
    old = [e for e in added if isinstance(e, existing)]
    assert len(old) == 5
    assert {e.unique_id for e in old} >= {
        f"{UID}_power",
        f"{UID}_indoor_temperature",
        f"{UID}_outdoor_temperature",
    }
    for e in old:
        assert e.entity_category is None
        assert e.entity_registry_enabled_default is True
