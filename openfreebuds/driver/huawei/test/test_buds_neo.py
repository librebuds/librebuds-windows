"""Tests for the HUAWEI FreeBuds Neo driver (LibreBuds).

Replies come from read-only probes of real Neo earbuds on 2026-12-14, rebuilt from their
decoded values with placeholder serials and addresses.
"""
import pytest

from openfreebuds.driver import DEVICE_TO_DRIVER_MAP, is_device_supported
from openfreebuds.driver.huawei.driver.per_model.buds_neo import OfbDriverHuaweiNeo
from openfreebuds.driver.huawei.model_codes import driver_for_model_code

# Read-confirmed baseline; the live write session decides the final list.
NEO_HANDLERS = [
    "device_info",
    "battery",
    "anc_global",
    "gesture_double",
    "gesture_triple",
    "gesture_long_split",
    "gesture_swipe",
    "tws_auto_pause",
    "config_eq",
    "dual_connect",
]

UNCONFIRMED = {"low_latency", "voice_language", "tws_in_ear", "config_sound_quality"}


def _driver():
    return OfbDriverHuaweiNeo("00:11:22:33:44:55")


def test_neo_driver_by_name():
    assert is_device_supported("HUAWEI FreeBuds Neo")
    assert DEVICE_TO_DRIVER_MAP["HUAWEI FreeBuds Neo"] is OfbDriverHuaweiNeo
    d = _driver()
    assert d._spp_service_port == 1
    assert [h.handler_id for h in d.handlers] == NEO_HANDLERS


@pytest.mark.parametrize("code", ["BTFT0029", "btft0029", " BTFT0029 "])
def test_neo_driver_by_model_code(code):
    # Renamed earbuds: the reported model code still picks the Neo driver.
    assert driver_for_model_code(code) is OfbDriverHuaweiNeo


def test_neo_has_no_unconfirmed_handlers():
    d = _driver()
    assert {h.handler_id for h in d.handlers}.isdisjoint(UNCONFIRMED)
    long_tap = next(h for h in d.handlers if h.handler_id == "gesture_long_split")
    assert long_tap.w_in_call is False
    assert long_tap.w_right is True
    assert 18 not in long_tap._options_lt and 19 not in long_tap._options_lt
