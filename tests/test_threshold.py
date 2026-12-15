"""Tests for the per-device low level (pure logic)."""

import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "battery_log_logic_threshold",
    Path(__file__).parent.parent / "custom_components" / "battery_log" / "logic.py",
)
logic = importlib.util.module_from_spec(_spec)
sys.modules["battery_log_logic_threshold"] = logic
_spec.loader.exec_module(logic)


def test_valid_own_levels():
    assert logic.own_threshold(30) == 30
    assert logic.own_threshold(1) == 1
    assert logic.own_threshold(100) == 100
    assert logic.own_threshold(25.0) == 25


def test_invalid_own_levels_fall_back_to_the_general_level():
    for bad in (None, 0, -5, 101, 12.5, "30", True, False, [], {}):
        assert logic.own_threshold(bad) is None, bad


def test_own_level_changes_the_offline_decision():
    # general level 20, but this device is replaced at 40
    assert logic.needs_battery(None, None, True, 35, 40) is True
    assert logic.needs_battery(None, None, True, 35, 20) is False
