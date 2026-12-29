"""The faults and explanations a spa's controller gives."""

from test_power import poll, value

FAULT = {"code": "flow_low", "severity": "fault", "title": "Low water flow",
         "text": "Clean the filter.", "since": None}
INFO = {"code": "standby", "severity": "info", "title": "Standby",
        "text": "The spa doesn't heat.", "since": None}


async def test_a_fault_comes_and_goes(hass, setup, cloud, freezer):
    load, _ = setup
    cloud[0]["messages"] = []
    entry = await load()
    assert value(hass, "binary_sensor.spa_problem") == "off"
    assert value(hass, "sensor.spa_message") == "OK"

    cloud[0]["messages"] = [FAULT, INFO]
    await poll(hass, freezer, entry)
    problem = hass.states.get("binary_sensor.spa_problem")
    assert problem.state == "on"
    assert problem.attributes["codes"] == ["flow_low"]
    message = hass.states.get("sensor.spa_message")
    assert message.state == "Low water flow"
    assert message.attributes["text"] == "Clean the filter."
    assert [m["code"] for m in message.attributes["messages"]] == ["flow_low", "standby"]

    cloud[0]["messages"] = []
    await poll(hass, freezer, entry)
    assert value(hass, "binary_sensor.spa_problem") == "off"
    assert value(hass, "sensor.spa_message") == "OK"

    # The cloud couldn't read the spa: unknown, not "OK".
    del cloud[0]["messages"]
    await poll(hass, freezer, entry)
    assert value(hass, "binary_sensor.spa_problem") == "unknown"
    assert value(hass, "sensor.spa_message") == "unknown"


async def test_an_explanation_is_no_problem(hass, setup, cloud):
    load, _ = setup
    cloud[0]["messages"] = [INFO | {"title": "x" * 300}]
    await load()
    assert value(hass, "binary_sensor.spa_problem") == "off"
    assert value(hass, "sensor.spa_message") == "x" * 255


async def test_offline_says_nothing_about_faults(hass, setup, cloud):
    load, _ = setup
    cloud[0].update(online=False, messages=[])
    await load()
    assert value(hass, "binary_sensor.spa_problem") == "unavailable"
    assert value(hass, "sensor.spa_message") == "unavailable"


async def test_a_spa_without_messages_gets_no_entities(hass, setup):
    load, _ = setup
    await load()
    assert value(hass, "binary_sensor.spa_problem") is None
    assert value(hass, "sensor.spa_message") is None
