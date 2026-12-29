"""The cover alarm the cloud works out from the heat loss."""

from test_power import poll, value

ON = {"off": False, "name": "Is the cover on?", "message": "Check the cover."}


async def test_the_cover_comes_off_and_back_on(hass, setup, cloud, freezer):
    load, _ = setup
    cloud[0]["cover"] = ON
    entry = await load()
    assert value(hass, "binary_sensor.spa_cover") == "off"
    assert "text" not in hass.states.get("binary_sensor.spa_cover").attributes

    cloud[0]["cover"] = ON | {"off": True}
    await poll(hass, freezer, entry)
    cover = hass.states.get("binary_sensor.spa_cover")
    assert cover.state == "on"
    assert cover.attributes["text"] == "Check the cover."
    assert cover.attributes["device_class"] == "problem"

    # The cloud couldn't read it: unknown, not "the cover is on".
    del cloud[0]["cover"]
    await poll(hass, freezer, entry)
    assert value(hass, "binary_sensor.spa_cover") == "unknown"


async def test_a_spa_that_is_not_judged_gets_no_sensor(hass, setup):
    load, _ = setup
    await load()
    assert value(hass, "binary_sensor.spa_cover") is None
