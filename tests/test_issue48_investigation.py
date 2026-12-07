"""Issue #48 reproduction through native HA entity registration and reload."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
import voluptuous as vol
import yaml
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.schema_config_entry_flow import SchemaFlowError
from homeassistant.setup import async_setup_component

from custom_components.average.config_flow import (
    OPTIONS_SCHEMA,
    _yaml_config_to_options,
    suggested_options,
    validate_options,
)
from custom_components.average.sensor import PLATFORM_SCHEMA

NAME = "PM10 povpre\u010dna 24h"
UNIQUE = "pm10_average_24h"
ENTITY = "sensor.pm10_povprecna_24h"
SOURCE = "sensor.pm10_n_ii_sds0x1_pm10"


def config():
    """Return the original issue's YAML configuration."""
    return {
        "sensor": [
            {
                "platform": "average",
                "unique_id": UNIQUE,
                "name": NAME,
                "duration": {"hours": 24},
                "precision": 1,
                "entities": [SOURCE],
            }
        ]
    }


async def setup(hass, tmp_path, data):
    """Load the real integration in an isolated Core instance."""
    hass.config.config_dir = str(tmp_path)
    (tmp_path / "custom_components").symlink_to(
        Path(__file__).parents[1] / "custom_components", target_is_directory=True
    )
    path = tmp_path / "configuration.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    hass.states.async_set(SOURCE, "12.3", {"unit_of_measurement": "\u00b5g/m\u00b3"})
    assert await async_setup_component(hass, "sensor", data)
    await hass.async_block_till_done()
    await hass.async_start()
    await hass.async_block_till_done()
    return path


async def reload(hass):
    """Reload through the integration's native service."""
    await hass.services.async_call("average", "reload", {}, blocking=True)
    await hass.async_block_till_done()


async def test_exact_report_registers_name_based_id_and_supplied_unique_id(
    hass, tmp_path
):
    """Unchanged YAML retains its original naming behavior."""
    await setup(hass, tmp_path, config())
    registry = er.async_get(hass)
    row = registry.async_get(ENTITY)
    assert row is not None
    assert row.unique_id == UNIQUE
    assert registry.async_get_entity_id("sensor", "average", UNIQUE) == ENTITY
    assert hass.states.get(ENTITY) is not None
    assert hass.states.get("sensor.pm2_5_povprecna_24h") is None
    assert hass.states.get("sensor.pm10_average_24h") is None
    entries = hass.config_entries.async_entries("average")
    assert len(entries) == 1
    assert entries[0].options["unique_id"] == UNIQUE


async def test_display_name_change_preserves_registered_identity(hass, tmp_path):
    """A display-label edit must not replace the existing registry entry."""
    data = config()
    path = await setup(hass, tmp_path, data)
    registry = er.async_get(hass)
    before = registry.async_get(ENTITY)
    entry_id = before.config_entry_id
    data["sensor"][0]["name"] = "PM10 renamed display label"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    await reload(hass)
    after = registry.async_get(ENTITY)
    assert (after.id, after.unique_id, after.config_entry_id) == (
        before.id,
        UNIQUE,
        entry_id,
    )
    assert hass.states.get(ENTITY) is not None
    assert len(hass.config_entries.async_entries("average")) == 1


async def test_user_entity_id_override_survives_reload(hass, tmp_path):
    """A user rename overrides the configured initial address on reload."""
    data = config()
    data["sensor"][0]["default_entity_id"] = ENTITY
    await setup(hass, tmp_path, data)
    registry = er.async_get(hass)
    before = registry.async_get(ENTITY)
    custom = "sensor.pm10_average_24h"
    registry.async_update_entity(ENTITY, new_entity_id=custom)
    await hass.async_block_till_done()
    await reload(hass)
    row = registry.async_get(custom)
    assert (row.id, row.unique_id) == (before.id, UNIQUE)
    assert hass.states.get(custom) is not None
    assert registry.async_get(ENTITY) is None


async def test_same_name_distinct_unique_ids_are_distinct_sensors(hass, tmp_path):
    """Names never replace distinct registry identities."""
    data = config()
    second = deepcopy(data["sensor"][0])
    second["unique_id"] = "another_pm10_average"
    data["sensor"].append(second)
    await setup(hass, tmp_path, data)
    registry = er.async_get(hass)
    first = registry.async_get_entity_id("sensor", "average", UNIQUE)
    other = registry.async_get_entity_id("sensor", "average", second["unique_id"])
    assert first == ENTITY
    assert other == ENTITY + "_2"
    assert len(hass.config_entries.async_entries("average")) == 2


def test_default_entity_id_is_a_supported_average_yaml_option():
    """Accept the new YAML option without interpreting it as unique_id."""
    data = config()["sensor"][0]
    data["default_entity_id"] = "sensor.pm10_average_24h"
    assert PLATFORM_SCHEMA(data)["default_entity_id"] == "sensor.pm10_average_24h"


async def test_explicit_default_entity_id_sets_initial_address(hass, tmp_path):
    """Create the requested address with the original label and unique ID."""
    data = config()
    data["sensor"][0]["default_entity_id"] = "sensor.pm10_average_24h"
    await setup(hass, tmp_path, data)
    row = er.async_get(hass).async_get("sensor.pm10_average_24h")
    assert row is not None
    assert row.unique_id == UNIQUE
    assert row.original_name == NAME
    assert er.async_get(hass).async_get(ENTITY) is None


async def test_new_hint_never_renames_existing_entity(hass, tmp_path):
    """Adding the option to an existing definition preserves its address."""
    data = config()
    path = await setup(hass, tmp_path, data)
    before = er.async_get(hass).async_get(ENTITY)
    data["sensor"][0]["default_entity_id"] = "sensor.a_different_id"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    await reload(hass)
    assert er.async_get(hass).async_get(ENTITY).id == before.id
    assert er.async_get(hass).async_get("sensor.a_different_id") is None


async def test_collision_gets_suffix_without_overwriting(hass, tmp_path):
    """Core resolves occupied addresses without altering unrelated entities."""
    registry = er.async_get(hass)
    existing = registry.async_get_or_create(
        "sensor", "other", "unrelated", suggested_object_id="pm10_average_24h"
    )
    data = config()
    data["sensor"][0]["default_entity_id"] = existing.entity_id
    await setup(hass, tmp_path, data)
    created = registry.async_get_entity_id("sensor", "average", UNIQUE)
    assert created == "sensor.pm10_average_24h_2"
    assert registry.async_get(existing.entity_id).id == existing.id


@pytest.mark.parametrize(
    "value", ["switch.pm10", "pm10", "sensor.bad id", "", "sensor."]
)
def test_invalid_initial_id_is_rejected(value):
    """Reject malformed IDs and non-sensor domains."""
    data = config()["sensor"][0]
    data["default_entity_id"] = value
    with pytest.raises(vol.Invalid):
        PLATFORM_SCHEMA(data)


async def test_initial_id_roundtrips_ui_and_can_be_cleared():
    """UI edits retain the suggestion until explicitly cleared."""
    data = config()["sensor"][0]
    data["default_entity_id"] = "sensor.pm10_average_24h"
    options = _yaml_config_to_options(PLATFORM_SCHEMA(data))
    handler = SimpleNamespace(options=dict(options))
    form = await suggested_options(handler)
    assert form["advanced"]["default_entity_id"] == data["default_entity_id"]
    form.pop("unique_id")
    form.pop("name")
    saved = await validate_options(handler, OPTIONS_SCHEMA(form))
    assert saved["default_entity_id"] == data["default_entity_id"]
    handler = SimpleNamespace(options={**options, **saved})
    form = await suggested_options(handler)
    form.pop("unique_id")
    form.pop("name")
    form["advanced"]["default_entity_id"] = ""
    saved = await validate_options(handler, OPTIONS_SCHEMA(form))
    assert "default_entity_id" not in saved
    assert "default_entity_id" not in handler.options


async def test_ui_rejects_non_sensor_initial_id():
    """UI validation rejects addresses from a different domain."""
    with pytest.raises(SchemaFlowError):
        await validate_options(
            SimpleNamespace(options={}),
            {
                "name": NAME,
                "entities": [SOURCE],
                "advanced": {"default_entity_id": "switch.pm10"},
            },
        )
