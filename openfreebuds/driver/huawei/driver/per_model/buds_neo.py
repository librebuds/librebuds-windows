from openfreebuds.driver.huawei.driver.generic import OfbDriverHuaweiGeneric
from openfreebuds.driver.huawei.handler import *
from openfreebuds.driver.huawei.package import HuaweiSppPackage

# Neo equalizer ids named differently from the shared name table. The Neo lists 5 as its
# default and has also reported 1, outside its own list, as the active preset.
NEO_PRESET_NAMES = {1: "equalizer_preset_default", 5: "equalizer_preset_default"}


class NeoTripleTapHandler(OfbHuaweiActionTripleTapHandler):
    """
    Triple tap offering only next, previous and off. The Neo also reports codes
    4, 5 and 6, whose meaning is unconfirmed, so they are not offered. Unlike the
    shared known-only mode, writes still wait for the earbuds' acknowledgement.
    """
    def __init__(self):
        super().__init__(options_map={
            -1: "tap_action_off",
            2: "tap_action_next",
            7: "tap_action_prev",
        })

    async def on_package(self, package: HuaweiSppPackage):
        await super().on_package(package)
        if package.command_id != self.cmd_read or len(package.find_param(3)) == 0:
            return
        offered = [self._options[c] for c in self._raw_available_codes if c in self._options]
        await self.driver.put_property("action", f"{self.prop_prefix}_options",
                                       ",".join(dict.fromkeys(offered)))


class NeoEqualizerHandler(OfbHuaweiEqualizerBuiltInOnlyHandler):
    """
    Built-in presets from the device's own list, with names for the Neo's ids
    that the shared table lacks (5 is the Neo's default). An active id of 1 also
    shows as the default. The shared table is not modified, so other models keep
    their naming. Custom presets stay off.
    """
    async def on_package(self, package: HuaweiSppPackage):
        await super().on_package(package)
        self.preset_data = [(p_id, NEO_PRESET_NAMES.get(p_id, label) if data is None else label, data)
                            for p_id, label, data in self.preset_data]
        props = {"equalizer_preset_options": ",".join(label for _, label, _ in self.preset_data)}
        current = package.find_param(2)
        if len(current) == 1 and current[0] in NEO_PRESET_NAMES:
            props["equalizer_preset"] = NEO_PRESET_NAMES[current[0]]
        await self.driver.put_property("sound", None, props, extend_group=True)


class OfbDriverHuaweiNeo(OfbDriverHuaweiGeneric):
    """
    HUAWEI FreeBuds Neo (LibreBuds).

    Model code BTFT0029 (device info TLV 15). The hardware string varies between
    reads (HL1SAKM_Ver.A and HL1SAKM2_Ver.A on the same earbuds). Handlers follow
    the Neo's own replies, not another model's driver, and every write below was
    set and read back from a fresh connection on real earbuds (2026-12-14).

    Confirmed and enabled:
    - device info (01/07), battery (01/08)
    - noise control (2B/2A): normal, cancellation (comfort, normal, ultra,
      dynamic) and awareness (voice boost, normal)
    - double tap (01/20) with its in-call action, long press (2B/17) and the
      noise-control cycle (2B/19), swipe (2B/1F)
    - triple tap (01/26): next, previous and off only (NeoTripleTapHandler)
    - wear detection and auto pause (2B/11): the switch is stored and read
      back; pausing itself was not seen in the session, while media controls
      to the PC were down
    - equalizer (2B/4A): built-in presets from the device with Neo names,
      custom presets off (NeoEqualizerHandler)
    - multipoint (2B/2F, 2B/31): toggle, preferred device, connect and
      disconnect; unpair and auto-connect stay refused. Toggling it off and on
      is one suspect for media controls dropping until a reconnect
    - in-ear state from the earbuds' 2B/25 pushes; reads false until the first
      push after connecting

    Off:
    - in-call actions on long press: the shared handler reads only TLV 1 and 2
      and decodes in-call from the wrong TLV
    - low latency and sound quality: writes stick, but media controls stopped
      reaching the PC during the session that toggled them, until that is
      narrowed down
    - voice language: writes are accepted, the current language cannot be read
      back
    """
    def __init__(self, address):
        super().__init__(address)
        self._spp_service_port = 1
        self.handlers = [
            OfbHuaweiInfoHandler(),
            OfbHuaweiBatteryHandler(),
            OfbHuaweiAncHandler(w_cancel_lvl=True, w_cancel_dynamic=True, w_voice_boost=True),
            OfbHuaweiActionDoubleTapHandler(w_in_call=True),
            NeoTripleTapHandler(),
            OfbHuaweiActionLongTapSplitHandler(w_right=True),
            OfbHuaweiActionSwipeGestureHandler(),
            OfbHuaweiConfigAutoPauseHandler(),
            NeoEqualizerHandler(),
            OfbHuaweiDualConnectNoUnpairHandler(w_auto_connect=False),
            OfbHuaweiStateInEarHandler(),
        ]
