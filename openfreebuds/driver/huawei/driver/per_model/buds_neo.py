from openfreebuds.driver.huawei.driver.generic import OfbDriverHuaweiGeneric
from openfreebuds.driver.huawei.handler import *


class OfbDriverHuaweiNeo(OfbDriverHuaweiGeneric):
    """
    HUAWEI FreeBuds Neo (LibreBuds).

    Model code BTFT0029 (device info TLV 15), hardware HL1SAKM2 as on the
    FreeBuds Pro 3. Handlers follow the Neo's own replies from read-only
    probes on real earbuds (2026-12-14), not another model's driver.

    Read-confirmed and enabled:
    - device info (01/07), battery (01/08), noise control (2B/2A)
    - double tap (01/20), triple tap (01/26), long press (2B/17) and the
      noise-control cycle (2B/19), swipe (2B/1F)
    - wear detection and auto pause (2B/11)
    - equalizer (2B/4A): built-in presets from the device, custom presets off
    - multipoint toggle (2B/2F)

    Off until confirmed:
    - in-call actions on long press: the shared handler reads only TLV 1 and 2
      and decodes in-call from the wrong TLV
    - in-call action on double tap, low latency, sound quality, voice
      language, in-ear state
    """
    def __init__(self, address):
        super().__init__(address)
        self._spp_service_port = 1
        self.handlers = [
            OfbHuaweiInfoHandler(),
            OfbHuaweiBatteryHandler(),
            OfbHuaweiAncHandler(w_cancel_lvl=True, w_cancel_dynamic=True, w_voice_boost=True),
            OfbHuaweiActionDoubleTapHandler(w_in_call=False),
            OfbHuaweiActionTripleTapHandler(),
            OfbHuaweiActionLongTapSplitHandler(w_right=True),
            OfbHuaweiActionSwipeGestureHandler(),
            OfbHuaweiConfigAutoPauseHandler(),
            OfbHuaweiEqualizerBuiltInOnlyHandler(),
            OfbHuaweiDualConnectNoUnpairHandler(w_auto_connect=False),
        ]
