"""Tests for the HUAWEI FreeBuds Neo driver (LibreBuds).

Replies come from read-only probes of real Neo earbuds on 2026-12-14, rebuilt from their
decoded values with placeholder serials and addresses.
"""
import pytest

from openfreebuds.driver import DEVICE_TO_DRIVER_MAP, is_device_supported
from openfreebuds.driver.huawei.driver.debug import FbDriverHuaweiGenericFixture
from openfreebuds.driver.huawei.driver.per_model.buds_neo import (
    NeoEqualizerHandler,
    NeoTripleTapHandler,
    OfbDriverHuaweiNeo,
)
from openfreebuds.driver.huawei.handler.config_equalizer import KNOWN_BUILT_IN_PRESETS
from openfreebuds.driver.huawei.model_codes import driver_for_model_code
from openfreebuds.driver.huawei.package import HuaweiSppPackage

# Confirmed on real earbuds in the 2026-12-14 live write session.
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
    "tws_in_ear",
]

# Writes stick but stay off: low latency and sound quality are suspects for a media-control
# drop seen in the session, and the voice language cannot be read back.
UNCONFIRMED = {"low_latency", "voice_language", "config_sound_quality"}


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
    for h in d.handlers:
        for cmd in list(h.commands) + list(h.ignore_commands):
            assert cmd not in (b"\x2b\x6c", b"\x2b\xa2", b"\x2b\xa3", b"\x0c\x01", b"\x0c\x02")
    long_tap = next(h for h in d.handlers if h.handler_id == "gesture_long_split")
    assert long_tap.w_in_call is False
    assert long_tap.w_right is True
    assert 18 not in long_tap._options_lt and 19 not in long_tap._options_lt


# Neo replies, decoded from the 2026-12-14 capture. No serials or addresses.
DOUBLE_TAP_READ = HuaweiSppPackage.read_rq(b"\x01\x20", [1, 2]).to_bytes()
TRIPLE_TAP_READ = HuaweiSppPackage.read_rq(b"\x01\x26", [1, 2]).to_bytes()
EQ_READ = HuaweiSppPackage.read_rq(b"\x2b\x4a", [1, 2, 3, 4, 5, 6, 7, 8]).to_bytes()
ANC_READ = HuaweiSppPackage.read_rq(b"\x2b\x2a", [1, 2]).to_bytes()
INFO_READ = HuaweiSppPackage.read_rq(b"\x01\x07", list(range(32))).to_bytes()
BATTERY_READ = HuaweiSppPackage.read_rq(b"\x01\x08", [1, 2, 3]).to_bytes()


def _double_tap_reply():
    return HuaweiSppPackage(b"\x01\x20", [
        (1, b"\x01"),
        (2, b"\x01"),
        (3, bytes([1, 7, 2, 0, 0xFF])),
        (4, b"\x00"),
        (5, b"\x00"),
        (6, bytes([0, 0xFF])),
    ]).to_bytes()


def _triple_tap_reply(current=2):
    return HuaweiSppPackage(b"\x01\x26", [
        (1, bytes([current])),
        (2, b"\x02"),
        (3, bytes([2, 4, 5, 6, 7, 0xFF])),
    ]).to_bytes()


def _eq_reply(active=5, offered=(5, 2, 3, 9)):
    return HuaweiSppPackage(b"\x2b\x4a", [
        (1, b"\x01"),
        (2, bytes([active])),
        (3, bytes(offered)),
        (4, b"\x05"),
        (8, b""),
    ]).to_bytes()


def _fixture(handler, model):
    return FbDriverHuaweiGenericFixture(handlers=[handler], package_response_model=model)


@pytest.mark.asyncio
async def test_neo_double_tap_in_call():
    # The Neo sends the in-call action (TLV 4) and its options (TLV 6: answer, off) unasked.
    handler = next(h for h in _driver().handlers if h.handler_id == "gesture_double")
    driver = _fixture(handler, {DOUBLE_TAP_READ: [_double_tap_reply()]})
    await driver.start()
    assert await driver.get_property("action", "double_tap_left") == "tap_action_pause"
    assert await driver.get_property("action", "double_tap_in_call") == "tap_action_answer"
    assert await driver.get_property("action", "double_tap_in_call_options") == \
        "tap_action_off,tap_action_answer"


@pytest.mark.asyncio
async def test_neo_triple_tap_offers_known_codes_only():
    handler = NeoTripleTapHandler()
    driver = _fixture(handler, {TRIPLE_TAP_READ: [_triple_tap_reply()]})
    await driver.start()
    assert await driver.get_property("action", "triple_tap_options") == \
        "tap_action_next,tap_action_prev,tap_action_off"
    assert await driver.get_property("action", "triple_tap_left") == "tap_action_next"
    assert await driver.get_property("action", "triple_tap_right") == "tap_action_next"
    assert handler.w_known_only is False  # writes keep waiting for the ACK


@pytest.mark.asyncio
async def test_neo_triple_tap_unknown_current_code():
    driver = _fixture(NeoTripleTapHandler(), {TRIPLE_TAP_READ: [_triple_tap_reply(current=4)]})
    await driver.start()
    assert await driver.get_property("action", "triple_tap_left") == 4
    assert await driver.get_property("action", "triple_tap_options") == \
        "tap_action_next,tap_action_prev,tap_action_off"


@pytest.mark.asyncio
async def test_neo_equalizer_names():
    select = HuaweiSppPackage.change_rq(b"\x2b\x49", [(1, bytes([5]))]).to_bytes()
    driver = _fixture(NeoEqualizerHandler(), {
        EQ_READ: [_eq_reply()],
        select: [HuaweiSppPackage(b"\x2b\x49", [(2, b"\x00")]).to_bytes()],
    })
    await driver.start()
    assert await driver.get_property("sound", "equalizer_preset_options") == \
        "equalizer_preset_default,equalizer_preset_hardbass,equalizer_preset_treble,equalizer_preset_voices"
    assert await driver.get_property("sound", "equalizer_preset") == "equalizer_preset_default"
    await driver.set_property("sound", "equalizer_preset", "equalizer_preset_default")
    assert select in [data for kind, data in driver.package_log if kind == "send"]


@pytest.mark.asyncio
async def test_neo_equalizer_active_one_reads_as_default():
    # A later probe the same day reported active 1, outside the Neo's own list (5, 2, 3, 9).
    # Other models report 1 and 5 for their default preset too.
    driver = _fixture(NeoEqualizerHandler(), {EQ_READ: [_eq_reply(active=1)]})
    await driver.start()
    assert await driver.get_property("sound", "equalizer_preset") == "equalizer_preset_default"
    assert await driver.get_property("sound", "equalizer_preset_options") == \
        "equalizer_preset_default,equalizer_preset_hardbass,equalizer_preset_treble,equalizer_preset_voices"


@pytest.mark.asyncio
async def test_neo_equalizer_unknown_active_preset():
    driver = _fixture(NeoEqualizerHandler(), {EQ_READ: [_eq_reply(active=0x0B, offered=(5, 2, 3, 0x0B))]})
    await driver.start()
    assert await driver.get_property("sound", "equalizer_preset") == "preset_11"
    assert await driver.get_property("sound", "equalizer_preset_options") == \
        "equalizer_preset_default,equalizer_preset_hardbass,equalizer_preset_treble,preset_11"


@pytest.mark.asyncio
async def test_neo_equalizer_leaves_shared_names_alone():
    driver = _fixture(NeoEqualizerHandler(), {EQ_READ: [_eq_reply()]})
    await driver.start()
    assert 5 not in KNOWN_BUILT_IN_PRESETS


@pytest.mark.asyncio
async def test_neo_anc_reply_with_extra_tlv():
    reply = HuaweiSppPackage(b"\x2b\x2a", [(1, b"\x02\x02"), (2, b"\x05")]).to_bytes()
    driver = _fixture(_driver().handlers[2], {ANC_READ: [reply]})
    await driver.start()
    assert await driver.get_property("anc", "mode") == "awareness"
    assert await driver.get_property("anc", "level") == "normal"


@pytest.mark.asyncio
async def test_neo_device_info_and_battery():
    info = HuaweiSppPackage(b"\x01\x07", [
        (3, b"HL1SAKM2_Ver.A"),
        (7, b"HarmonyOS 6.1.0.196(F003H003C90)"),
        (9, b"TESTSERIAL000001"),
        (10, b"BTFT0029-000175"),
        (15, b"BTFT0029"),
        (24, b"TESTBUDSERIAL001"),
    ]).to_bytes()
    battery = HuaweiSppPackage(b"\x01\x08", [
        (1, b"\x64"), (2, b"\x64\x64\x48"), (3, b"\x00\x00\x00"),
    ]).to_bytes()
    d = _driver()
    driver = FbDriverHuaweiGenericFixture(handlers=d.handlers[:2],
                                          package_response_model={INFO_READ: [info], BATTERY_READ: [battery]})
    await driver.start()
    assert await driver.get_property("info", "device_model") == "BTFT0029"
    assert await driver.get_property("battery", None) == {
        "global": 100, "left": 100, "right": 100, "case": 72, "is_charging": "false",
    }


@pytest.mark.asyncio
async def test_neo_in_ear_from_bud_pushes():
    # The Neo pushes 2B/25 with one byte per bud when a bud comes out or goes back in.
    handler = next(h for h in _driver().handlers if h.handler_id == "tws_in_ear")
    driver = _fixture(handler, {})
    await driver.start()
    assert await driver.get_property("state", "in_ear") == "false"  # until the first push
    for left, right, expected in [(1, 1, "true"), (1, 0, "false"), (1, 1, "true")]:
        push = HuaweiSppPackage(b"\x2b\x25", [(1, left), (2, right), (3, 0), (4, 0)]).to_bytes()
        await driver._handle_raw_pkg(push)
        assert await driver.get_property("state", "in_ear") == expected
