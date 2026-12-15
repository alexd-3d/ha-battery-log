"""Tests for the offline rules and the summary counts (pure logic)."""

import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "battery_log_logic_offline",
    Path(__file__).parent.parent / "custom_components" / "battery_log" / "logic.py",
)
logic = importlib.util.module_from_spec(_spec)
sys.modules["battery_log_logic_offline"] = logic
_spec.loader.exec_module(logic)

needs = logic.needs_battery


def test_online_device_follows_its_own_low_flag():
    assert needs(15, True, False, 15, 20) is True
    assert needs(74, True, False, 74, 20) is True  # the device itself reports low
    assert needs(90, False, False, 90, 20) is False
    assert needs(None, None, False, None, 20) is False


def test_offline_device_with_low_last_level_is_to_buy_at_once():
    assert needs(None, None, True, 12, 20) is True
    assert needs(None, None, True, 20, 20) is True  # at the threshold counts, like online


def test_offline_device_with_good_or_unknown_last_level_is_not_to_buy():
    assert needs(None, None, True, 78, 20) is False
    assert needs(None, None, True, None, 20) is False


def _dev(name, **kw):
    base = {"name": name, "ignored": False, "unavailable": False, "needs_battery": False, "suspected": None, "type": "AAA"}
    base.update(kw)
    return base


def test_summary_counts_tracked_devices_only():
    devices = [
        _dev("b low", needs_battery=True, type="CR2032"),
        _dev("A low", needs_battery=True, type="CR2032"),
        _dev("offline low", needs_battery=True, unavailable=True, type=None),
        _dev("offline ok", unavailable=True),
        _dev("ignored low", needs_battery=True, ignored=True),
        _dev("hint", suspected={"from": 20, "to": 100}),
    ]
    out = logic.summarize(devices)
    assert out["low"]["count"] == 3
    assert out["low"]["devices"] == ["A low", "b low", "offline low"]  # case-insensitive order
    assert out["low"]["buy"] == {"CR2032": 2, "unknown": 1}
    assert out["offline"]["count"] == 2
    assert out["to_confirm"] == {"count": 1, "devices": ["hint"]}


def test_summary_of_nothing_is_zero_counts():
    out = logic.summarize([])
    assert out["low"] == {"count": 0, "devices": [], "buy": {}}
    assert out["offline"]["count"] == 0
    assert out["to_confirm"]["count"] == 0
