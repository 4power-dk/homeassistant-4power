"""Home Assistant with a stand-in for the 4Power cloud."""

import copy
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

import custom_components.fourpower  # noqa: F401  (ours, before the test kit's own folder)

SPA = {
    "deviceId": "AAA111", "name": "Spa", "model": "SpaControl", "online": True,
    "capabilities": {"outputControl": True},
    "controls": {"jet1": True, "jet2": True, "jet3": False, "blower": False, "fill": False},
    "state": {
        "actualTemp": 37.5, "targetTemp": 38, "heating": True, "circulation": True, "filtration": False,
        "powerSource": "calculated", "powerW": 3200, "heatingPowerW": 3000,
        "circulationPowerW": 200, "jetsPowerW": 0, "blowerPowerW": 0,
    },
}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


@pytest.fixture
def cloud():
    """The devices the cloud answers with; change them between polls."""
    return [copy.deepcopy(SPA)]


@pytest.fixture
async def setup(hass, cloud):
    """Load the integration against `cloud`."""
    api = AsyncMock()
    api.async_get_devices.side_effect = lambda: {"devices": copy.deepcopy(cloud), "minPollSeconds": 30}
    with (
        patch("custom_components.fourpower.FourPowerApi", return_value=api),
        patch("custom_components.fourpower.async_register_our_implementation"),
        patch("custom_components.fourpower.config_entry_oauth2_flow.async_get_config_entry_implementation"),
        patch("custom_components.fourpower.config_entry_oauth2_flow.OAuth2Session"),
    ):
        entry = MockConfigEntry(domain="fourpower", data={})
        entry.add_to_hass(hass)

        async def load():
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            return entry

        yield load, api
