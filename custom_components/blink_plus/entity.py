"""Shared entity identity and availability."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN


class BlinkEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, camera, key, name, translation_key=None):
        super().__init__(coordinator)
        self.camera = camera
        self._attr_unique_id = f"{camera.serial}_{key}"
        if name is None:
            # The camera itself carries the device name.
            self._attr_name = None
        else:
            # The name comes from translations/<language>.json (entity.<platform>.<key>);
            # without a translation Home Assistant shows the English text of en.json.
            self._attr_translation_key = translation_key or key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(camera.serial))},
            name=camera.name,
            manufacturer="Blink",
            model=camera.product_type or camera.camera_type,
            serial_number=camera.serial,
            sw_version=camera.version,
        )
