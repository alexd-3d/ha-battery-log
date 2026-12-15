"""'Battery last changed' sensor per battery device, plus three summary sensors for dashboards."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .entity import BatteryLogEntity
from .manager import BatteryLogManager
from .logic import parse_iso, sorted_history

RECENT = 5


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    entry.runtime_data.register_platform("sensor", async_add_entities, BatteryLastChangedSensor)
    async_add_entities([BatterySummarySensor(entry.runtime_data, entry.entry_id, key) for key in SUMMARY_KEYS])


class BatteryLastChangedSensor(BatteryLogEntity, SensorEntity):
    """When the battery was last changed, with a few useful attributes."""

    KEY = "battery_last_changed"
    _attr_translation_key = "battery_last_changed"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({"recent_changes", "last_note"})

    @property
    def native_value(self) -> datetime | None:
        return parse_iso(self.manager.device_stats(self.device_id)["last_changed"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self.manager.device_stats(self.device_id)
        record = self.manager.store.get_device(self.device_id) or {}
        recent = list(reversed(sorted_history(record.get("history", []))))[:RECENT]
        return {
            "changes_count": stats["changes"],
            "average_lifetime_days": stats["avg_lifetime_days"],
            "battery_type": record.get("type"),
            "last_note": stats["last_note"],
            "replacement_suspected": bool(record.get("suspected")),
            "recent_changes": [{"at": e["at"], "note": e.get("note", "")} for e in recent],
        }


SUMMARY_KEYS = ("low", "offline", "to_confirm")


class BatterySummarySensor(SensorEntity):
    """How many tracked devices need a battery, are offline, or wait for a confirmation.

    The state is the count, so a card can be shown only above zero. The attributes list the
    device names (and, for the low sensor, how many batteries of each type to buy).
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({"devices", "buy"})

    def __init__(self, manager: BatteryLogManager, entry_id: str, key: str) -> None:
        self.manager = manager
        self._key = key
        self._attr_translation_key = f"summary_{key}"
        self._attr_unique_id = f"{entry_id}_summary_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)}, name="Battery Log", entry_type=DeviceEntryType.SERVICE
        )
        self._data: dict[str, Any] = {"count": 0, "devices": []}

    async def async_added_to_hass(self) -> None:
        self._refresh()
        self.async_on_remove(self.manager.async_add_listener(self._handle_update))

    def _refresh(self) -> None:
        self._data = self.manager.summary()[self._key]

    @callback
    def _handle_update(self) -> None:
        self._refresh()
        self.async_write_ha_state()

    @property
    def native_value(self) -> int:
        return self._data["count"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {"devices": self._data["devices"]}
        if "buy" in self._data:
            attrs["buy"] = self._data["buy"]
        return attrs
