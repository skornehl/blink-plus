"""Devices of cameras and systems that were removed from the Blink account."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiohttp import ClientError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.blink_plus import async_remove_config_entry_device
from custom_components.blink_plus.coordinator import listed_devices
from test_integration import (
    account as account,
    blink as blink,
    custom_integrations as custom_integrations,
    fake_camera,
)

DOMAIN = "blink_plus"


def overview(serials=("TEST123",), networks=(7,)):
    """Blink's overview (homescreen) listing these cameras and systems."""
    return {
        "networks": [
            {"id": n, "name": f"System {n}", "armed": False} for n in networks
        ],
        "sync_modules": [
            {"id": 100 + n, "network_id": n, "serial": f"SM{n}"} for n in networks
        ],
        "cameras": [
            {"id": i, "name": serial, "serial": serial, "network_id": networks[0]}
            for i, serial in enumerate(serials)
        ],
        "owls": [],
        "doorbells": [],
    }


def camera(serial, name):
    found = fake_camera()
    found.serial, found.name = serial, name
    return found


def test_overview_names_minis_doorbells_and_their_systems():
    answer = overview()
    answer["owls"] = [{"id": 5, "serial": "MINI1", "network_id": 8}]
    answer["doorbells"] = [{"id": 6, "serial": "DOOR1", "network_id": 9}]
    assert listed_devices(answer) >= {
        "TEST123",
        "MINI1",
        "DOOR1",
        "network_7",
        "network_8",
        "network_9",
    }
    # A list missing: not a full picture of the account.
    assert listed_devices({**answer, "doorbells": None}) is None
    assert listed_devices({"message": "System is busy"}) is None
    assert listed_devices(None) is None


@pytest.fixture
def system(blink):
    """The test camera and its system (network 7), both in Blink's overview."""
    blink.sync = {
        "Home": SimpleNamespace(
            name="Home", network_id="7", arm=False, async_arm=AsyncMock()
        )
    }
    blink.homescreen = overview()
    return blink


def device(hass, entry, identifier):
    return dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, identifier)},
        name=identifier,
    )


def leftover(hass, entry, serial):
    """A camera device with its camera entity, as an earlier start left them."""
    found = device(hass, entry, serial)
    er.async_get(hass).async_get_or_create(
        "camera",
        DOMAIN,
        f"{serial}_camera",
        config_entry=entry,
        device_id=found.id,
        suggested_object_id=serial.lower(),
    )
    return found


def find(hass, entry, identifier):
    """The entry's device with this identifier, or None."""
    for found in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        if (DOMAIN, identifier) in found.identifiers:
            return found
    return None


async def test_start_removes_cameras_and_systems_gone_from_the_account(
    hass, account, system
):
    leftover(hass, account, "GONE1")
    device(hass, account, "network_9")
    # Listed by Blink but not set up (its Sync Module did not answer): kept.
    device(hass, account, "BUSY1")
    system.homescreen = overview(serials=("TEST123", "BUSY1"))
    device(hass, account, f"{account.entry_id}_archive")

    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()

    assert find(hass, account, "GONE1") is None
    assert find(hass, account, "network_9") is None
    assert er.async_get(hass).async_get("camera.gone1") is None
    for kept in ("TEST123", "network_7", "BUSY1", f"{account.entry_id}_archive"):
        assert find(hass, account, kept), kept
    assert hass.states.get("camera.test_camera") is not None
    assert hass.states.get("switch.home_armed") is not None
    await hass.config_entries.async_unload(account.entry_id)


async def test_refresh_removes_a_camera_blink_no_longer_has(hass, account, system):
    system.cameras["Second camera"] = camera("SECOND", "Second camera")
    system.homescreen = overview(serials=("TEST123", "SECOND"))
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("camera.second_camera") is not None

    # blinkpy set the account up again (after a lost connection) without the camera.
    del system.cameras["Second camera"]
    system.homescreen = overview()
    await account.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert find(hass, account, "SECOND") is None
    assert hass.states.get("camera.second_camera") is None
    assert er.async_get(hass).async_get("camera.second_camera") is None
    assert hass.states.get("camera.test_camera") is not None
    await hass.config_entries.async_unload(account.entry_id)


@pytest.mark.parametrize(
    "failure", ["Blink unreachable", "incomplete overview", "no camera at all"]
)
async def test_nothing_is_removed_after_a_failed_or_partial_refresh(
    hass, account, system, failure
):
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()

    if failure == "Blink unreachable":
        system.cameras = {}
        system.sync = {}
        system.homescreen = overview(serials=(), networks=())
        system.refresh.side_effect = ClientError()
    elif failure == "incomplete overview":
        # An error answer instead of the overview; blinkpy then leaves out cameras.
        system.cameras = {"Other camera": camera("OTHER", "Other camera")}
        system.sync = {}
        system.homescreen = {"message": "System is busy"}
    else:
        system.cameras = {}
        system.sync = {}
        system.homescreen = overview(serials=(), networks=())
    coordinator = account.runtime_data
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert coordinator.last_update_success is (failure != "Blink unreachable")
    assert find(hass, account, "TEST123")
    assert find(hass, account, "network_7")
    assert hass.states.get("camera.test_camera") is not None
    await hass.config_entries.async_unload(account.entry_id)


async def test_a_device_can_be_deleted_by_hand_only_once_it_is_gone(
    hass, account, system
):
    # Without a full overview at start nothing is removed by itself.
    system.homescreen = {}
    gone = leftover(hass, account, "GONE1")
    listed = device(hass, account, "BUSY1")
    archive = device(hass, account, f"{account.entry_id}_archive")
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()
    assert account.supports_remove_device
    camera_device = find(hass, account, "TEST123")
    system_device = find(hass, account, "network_7")
    system.homescreen = overview(serials=("TEST123", "BUSY1"))

    async def removable(found):
        return await async_remove_config_entry_device(hass, account, found)

    assert not await removable(camera_device)
    assert not await removable(system_device)
    assert not await removable(listed)
    assert await removable(gone)
    assert await removable(archive)
    account.runtime_data.archive = SimpleNamespace(enabled=True)
    assert not await removable(archive)

    await hass.config_entries.async_unload(account.entry_id)
    await hass.async_block_till_done()
    assert not await removable(gone)
