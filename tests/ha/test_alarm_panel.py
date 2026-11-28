"""Each Blink system as an alarm panel, next to its Armed switch (option, off by default)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

from homeassistant.helpers import entity_registry as er

from test_integration import (
    account as account,
)
from test_integration import (
    blink as blink,
)
from test_integration import (
    custom_integrations as custom_integrations,
)

PANEL = "alarm_control_panel.garten"


def garten(arm=True):
    return SimpleNamespace(
        name="Garten", network_id=11, arm=arm, async_arm=AsyncMock(return_value=True)
    )


def with_panel(hass, account, on=True):
    hass.config_entries.async_update_entry(account, options={"alarm_panel": on})


async def test_alarm_panel_arms_and_disarms(hass, account, blink):
    sync = garten()
    blink.sync = {"Garten": sync}
    with_panel(hass, account)
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(PANEL).state == "armed_away"
    assert hass.states.get("switch.garten_armed").state == "on"

    await hass.services.async_call(
        "alarm_control_panel", "alarm_disarm", {"entity_id": PANEL}, blocking=True
    )
    sync.async_arm.assert_awaited_with(False)
    sync.arm = False
    await account.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(PANEL).state == "disarmed"

    await hass.services.async_call(
        "alarm_control_panel", "alarm_arm_away", {"entity_id": PANEL}, blocking=True
    )
    sync.async_arm.assert_awaited_with(True)
    await hass.config_entries.async_unload(account.entry_id)


async def test_unknown_arm_state(hass, account, blink):
    blink.sync = {"Garten": garten(arm=None)}
    with_panel(hass, account)
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(PANEL).state == "unknown"
    await hass.config_entries.async_unload(account.entry_id)


async def test_no_alarm_panel_by_default(hass, account, blink):
    blink.sync = {"Garten": garten()}
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(PANEL) is None
    assert hass.states.get("switch.garten_armed").state == "on"
    await hass.config_entries.async_unload(account.entry_id)


async def test_turning_the_option_off_removes_the_panel(hass, account, blink):
    blink.sync = {"Garten": garten()}
    with_panel(hass, account)
    assert await hass.config_entries.async_setup(account.entry_id)
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get(PANEL) is not None
    with_panel(hass, account, on=False)  # the options listener reloads the entry
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get(PANEL) is None
    assert hass.states.get(PANEL) is None
    await hass.config_entries.async_unload(account.entry_id)
