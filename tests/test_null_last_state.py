"""Tests for a heat pump whose last_state is null in the REST snapshot.

The cloud returns last_state as null for a unit it has no stored state for yet.
MQTT updates still arrive for it, and used to be dropped.
"""

import copy

import pytest

from emerald_hws import EmeraldHWS
from .conftest import (
    MOCK_LOGIN_RESPONSE,
    MOCK_PROPERTY_RESPONSE_SELF,
    make_mqtt_update,
    make_response,
)

HWS_ID = "hws-1111-aaaa-2222-bbbb"
PROPERTY_ID = "prop-aaaa-1111-bbbb-2222"
TOPIC = f"ep/heat_pump/from_gw/{HWS_ID}"


def _response_with_last_state(value, drop_key=False):
    body = copy.deepcopy(MOCK_PROPERTY_RESPONSE_SELF)
    heat_pump = body["info"]["property"][0]["heat_pump"][0]
    if drop_key:
        del heat_pump["last_state"]
    else:
        heat_pump["last_state"] = value
    return body


@pytest.mark.parametrize(
    "response",
    [
        _response_with_last_state(None),
        _response_with_last_state(None, drop_key=True),
    ],
    ids=["null", "missing"],
)
def test_snapshot_without_state_gets_empty_last_state(mock_requests, response):
    """A null or missing last_state is replaced with an empty dict on load."""
    mock_requests.post.return_value = make_response(MOCK_LOGIN_RESPONSE)
    mock_requests.get.return_value = make_response(response)

    client = EmeraldHWS("test@example.com", "password")
    client.getAllHWS()

    assert client._find_hws(HWS_ID)["last_state"] == {}


def test_snapshot_with_state_is_left_alone(mock_requests):
    """An existing last_state is not touched."""
    mock_requests.post.return_value = make_response(MOCK_LOGIN_RESPONSE)
    mock_requests.get.return_value = make_response(
        copy.deepcopy(MOCK_PROPERTY_RESPONSE_SELF)
    )

    client = EmeraldHWS("test@example.com", "password")
    client.getAllHWS()

    expected = MOCK_PROPERTY_RESPONSE_SELF["info"]["property"][0]["heat_pump"][0][
        "last_state"
    ]
    assert client._find_hws(HWS_ID)["last_state"] == expected


def test_mqtt_update_populates_unit_with_null_last_state():
    """An update for a unit whose last_state is None is stored, not dropped."""
    client = EmeraldHWS("test@example.com", "password")
    client.properties = copy.deepcopy(MOCK_PROPERTY_RESPONSE_SELF["info"]["property"])
    client.properties[0]["heat_pump"][0]["last_state"] = None
    client._setup_complete = True
    callback_calls = []
    client.replaceCallback(lambda: callback_calls.append(1))

    client.mqttDecodeUpdate(
        TOPIC,
        make_mqtt_update(HWS_ID, PROPERTY_ID, switch=1, mode=1, temp_current=57),
    )

    assert client.getFullStatus(HWS_ID)["last_state"] == {
        "switch": 1,
        "mode": 1,
        "temp_current": 57,
    }
    assert client.isOn(HWS_ID) is True
    assert client.currentMode(HWS_ID) == 1
    assert len(callback_calls) == 3  # one callback per updated key
