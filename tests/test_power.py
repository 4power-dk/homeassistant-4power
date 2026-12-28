"""The circulation, filter cycle, power and energy a spa shows."""

from datetime import timedelta

from homeassistant.core import State
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)


def value(hass, name):
    state = hass.states.get(name)
    return None if state is None else state.state


async def poll(hass, freezer, entry, seconds=60):
    freezer.tick(timedelta(seconds=seconds))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_a_spacontrol_shows_what_runs_and_what_it_draws(hass, setup):
    load, _ = setup
    await load()
    assert value(hass, "binary_sensor.spa_circulation_pump") == "on"
    assert value(hass, "binary_sensor.spa_filter_cycle") == "off"
    assert value(hass, "sensor.spa_power") == "3200.0"
    assert value(hass, "sensor.spa_circulation_power") == "200.0"
    assert value(hass, "sensor.spa_circulation_energy") == "0.0"
    assert hass.states.get("sensor.spa_energy").attributes["state_class"] == "total_increasing"
    # No blower on this spa, so none of its figures.
    assert value(hass, "sensor.spa_blower_power") is None
    assert value(hass, "sensor.spa_blower_energy") is None


async def test_energy_counts_each_poll_and_skips_silence(hass, setup, cloud, freezer):
    load, api = setup
    entry = await load()
    for _ in range(3):
        await poll(hass, freezer, entry)
    assert round(float(value(hass, "sensor.spa_energy")), 4) == round(3.2 * 3 / 60, 4)

    # Off: the last minute before it still counts, nothing after.
    cloud[0]["state"].update(powerW=0, heatingPowerW=0, circulationPowerW=0)
    await poll(hass, freezer, entry)
    await poll(hass, freezer, entry)
    assert round(float(value(hass, "sensor.spa_energy")), 4) == round(3.2 * 4 / 60, 4)

    # An hour without a poll is not guessed.
    cloud[0]["state"].update(powerW=3200)
    await poll(hass, freezer, entry)
    before = value(hass, "sensor.spa_energy")
    await poll(hass, freezer, entry, 3600)
    assert value(hass, "sensor.spa_energy") == before

    # A failed poll is not a sample, and one missed minute is still counted.
    good = api.async_get_devices.side_effect
    api.async_get_devices.side_effect = RuntimeError("cloud down")
    await poll(hass, freezer, entry)
    api.async_get_devices.side_effect = good
    await poll(hass, freezer, entry)
    assert round(float(value(hass, "sensor.spa_energy")) - float(before), 4) == round(3.2 * 2 / 60, 4)


async def test_offline_power_is_unavailable_and_energy_stays(hass, setup, cloud, freezer):
    load, _ = setup
    entry = await load()
    await poll(hass, freezer, entry)
    for key in [k for k in cloud[0]["state"] if "ower" in k]:
        del cloud[0]["state"][key]
    cloud[0]["online"] = False
    await poll(hass, freezer, entry)
    kept = value(hass, "sensor.spa_energy")
    assert float(kept) > 0
    assert value(hass, "sensor.spa_power") == "unavailable"
    assert value(hass, "sensor.spa_water_temperature") == "37.5"
    await poll(hass, freezer, entry)
    assert value(hass, "sensor.spa_energy") == kept


async def test_a_reading_that_comes_later_gets_its_entity(hass, setup, cloud, freezer):
    load, _ = setup
    full = dict(cloud[0]["state"])
    cloud[0]["state"] = {"actualTemp": 37.5, "heating": True}
    entry = await load()
    assert value(hass, "binary_sensor.spa_circulation_pump") is None
    cloud[0]["state"] = full
    await poll(hass, freezer, entry)
    assert value(hass, "binary_sensor.spa_circulation_pump") == "on"
    assert value(hass, "sensor.spa_power") == "3200.0"


async def test_the_total_survives_a_restart(hass, setup, freezer):
    load, _ = setup
    mock_restore_cache_with_extra_data(hass, [(
        State("sensor.spa_energy", "12.5"),
        {"native_value": 12.5, "native_unit_of_measurement": "kWh"},
    )])
    entry = await load()
    await poll(hass, freezer, entry)
    assert round(float(value(hass, "sensor.spa_energy")), 4) == round(12.5 + 3.2 / 60, 4)


async def test_a_hydrobrain_shows_its_meter(hass, setup, cloud, freezer):
    load, _ = setup
    cloud[0].update(model="HydroBrain", state={"powerSource": "measured", "powerW": 9123, "energyKwh": 12.5})
    entry = await load()
    assert value(hass, "sensor.spa_power") == "9123.0"
    assert value(hass, "sensor.spa_energy") == "12.5"
    await poll(hass, freezer, entry)
    assert value(hass, "sensor.spa_energy") == "12.5"
    assert value(hass, "sensor.spa_heating_energy") is None
